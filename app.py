"""Step 3: run the website at http://127.0.0.1:5000"""
import datetime
import os
import re
import threading
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request

import assistant
import gemini
from chef import DIET_FILTERS, MODEL, Chef, diet_of
from kitchen import Kitchen
from planner import DIETS, MEALS, Planner
from recipe import EQUIPMENT, cooking_minutes, serve, structure, to_schema_org
from similar import any_photo
from steps import guide, prepare

app = Flask(__name__)
app.config.update(TRUSTED_HOSTS=["localhost", "127.0.0.1"], MAX_CONTENT_LENGTH=100_000)
if not (MODEL / "food_vectors.npy").exists():
    raise SystemExit("The model/ folder is missing. First run: python get_model.py")
chef = Chef()
kitchen = Kitchen()
planner = Planner(chef)


def clean(text, limit=60):
    if not isinstance(text, str):
        abort(400)
    return " ".join(text.split())[:limit]


def body():
    data = request.get_json()
    return data if isinstance(data, dict) else abort(400)


def find_recipe(recipe_id):
    return chef.get(recipe_id) or abort(404)


def whole_number(name, highest):
    """An optional number from the address, or None."""
    text = request.args.get(name, "")
    if not text:
        return None
    if not re.fullmatch(r"[0-9]{1,5}", text) or not 1 <= int(text) <= highest:
        abort(400)
    return int(text)


def filters():
    diet = request.args.get("diet", "")
    if diet and diet not in DIET_FILTERS:
        abort(400)
    return {"diet": diet, "minutes": whole_number("minutes", 1440)}


def plain(recipe):
    """The line of a recipe as it is in the database, for functions that do not need the structure."""
    return {**recipe, "ingredients": [i["text"] for i in recipe["ingredients"]]}


def present(recipe):
    return {**recipe, "diet": diet_of(plain(recipe)), "photo": any_photo(plain(recipe)), "estimated": not recipe["info"].get("minutes")}


def card(row):
    return {"id": row["id"], "title": row["title"], "minutes": cooking_minutes(row), "estimated": not row["info"].get("minutes"),
            "diet": diet_of(row), "photo": any_photo(row)}


@app.get("/")
def home():
    return render_template("home.html")


@app.get("/cook")
def cook():
    return render_template("cook.html")


@app.get("/pantry")
def pantry():
    return render_template("pantry.html")


@app.get("/planner")
def plan_page():
    return render_template("planner.html", diets=DIETS)


# Home page: what the pantry allows, and something for the next meal that changes every day.
@app.get("/api/home")
def suggestions():
    now, saved = datetime.datetime.now(), kitchen.plan() or {}
    meal = "breakfast" if 4 <= now.hour < 11 else "lunch" if 11 <= now.hour < 16 else "dinner"
    diet = saved.get("diet", "")
    items, lacking = kitchen.pantry(), kitchen.lacking()
    mine = chef.recommend(items, lacking, diet=diet if diet in DIET_FILTERS else "") if items else []
    mine = sorted(map(present, mine), key=lambda r: "similar" in (r["photo"] or {}))[:4]  # dishes with their own photo first
    today = planner.pick(meal, 8, diet, lacking, seed=f"{now.date()} {meal}")
    return jsonify(meal=meal, pantry=mine, today=[card(r) for r in today])


# Method 1: from ingredients to dishes
@app.get("/api/recommend")
def recommend():
    items = kitchen.pantry()
    if not items:
        return jsonify(error="Add some ingredients first."), 400
    return jsonify(recipes=[present(r) for r in chef.recommend(items, kitchen.lacking(), **filters())])


# Method 2: from a dish name to the steps
@app.get("/api/search")
def search():
    query = request.args.get("q", "").strip()[:200]
    if not query:
        return jsonify(error="Type the name of a dish first."), 400
    found = chef.search(query, chef.understand(kitchen.pantry()), kitchen.lacking(), **filters())
    return jsonify({**found, "recipes": [present(r) for r in found["recipes"]]})


@app.get("/api/recipe/<int:recipe_id>")
def recipe(recipe_id):
    servings = whole_number("servings", 100)
    found = present(structure(find_recipe(recipe_id), chef.understand(kitchen.pantry()), kitchen.lacking()))
    if servings:
        found = serve(found, servings)
    step = next((p["step"] for p in kitchen.progress() if p["recipe_id"] == recipe_id), 0)
    return jsonify({**found, "step": step, "prepare": prepare(found), "guide": guide(found), "schema_org": to_schema_org(found)})


def show_plan(plan):
    if not plan:
        return None
    days = [{**day, "meals": {meal: card(row) if recipe_id is not None and (row := chef.get(recipe_id)) else None
                              for meal, recipe_id in day["meals"].items()}} for day in plan["days"]]
    return {**plan, "days": days}


@app.get("/api/plan")
def plan():
    return jsonify(plan=show_plan(kitchen.plan()))


@app.post("/api/plan")
def make_plan():
    diet, servings = body().get("diet"), body().get("servings")
    if not isinstance(diet, str) or diet not in DIETS or not isinstance(servings, dict) or set(servings) != set(MEALS) \
            or not all(type(n) is int and 1 <= n <= 20 for n in servings.values()):
        abort(400)
    kitchen.save_plan({"diet": diet, "servings": servings, "days": planner.week(diet, kitchen.lacking())})
    return plan()


# The saved kitchen. Every change answers with the whole new state.
@app.get("/api/kitchen")
def state():
    return jsonify(kitchen.everything())


@app.post("/api/pantry")
def add_pantry():
    names = [clean(n).lower() for n in re.split(r"[,;\n]|\band\b", clean(body().get("items"), 2000))]
    kitchen.add_pantry([n for n in names if n])
    return state()


@app.delete("/api/pantry")
def remove_pantry():
    kitchen.remove_pantry(clean(body().get("name")))
    return state()


@app.post("/api/shopping")
def add_shopping():
    data = body()
    items = data.get("items")
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        abort(400)
    items = [(clean(i.get("name")).lower(), clean(i.get("amount", ""))) for i in items[:100]]
    kitchen.add_shopping([i for i in items if i[0]], clean(data.get("dish", ""), 200))
    return state()


@app.delete("/api/shopping/<int:item_id>")
def remove_shopping(item_id):
    kitchen.remove_shopping(item_id)
    return state()


@app.post("/api/shopping/<int:item_id>/bought")
def bought(item_id):
    body()  # requiring JSON keeps other websites from posting here
    kitchen.bought(item_id)
    return state()


@app.post("/api/equipment")
def set_equipment():
    data = body()
    if data.get("name") not in EQUIPMENT or not isinstance(data.get("have"), bool):
        abort(400)
    kitchen.set_equipment(data["name"], data["have"])
    return state()


@app.post("/api/progress/<int:recipe_id>")
def save_step(recipe_id):
    step = body().get("step")
    if type(step) is not int:
        abort(400)
    found = find_recipe(recipe_id)
    kitchen.save_step(recipe_id, found["title"], step, len(found["steps"]))
    return state()


@app.post("/api/chat")
def chat():
    data = body()
    message = clean(data.get("message"), 1000)
    history = data.get("history", [])
    if not message or not isinstance(history, list):
        abort(400)
    history = [{"who": "Chef" if t.get("who") == "Chef" else "Person", "text": clean(t.get("text"), 2000)}
               for t in history[-10:] if isinstance(t, dict)]
    recipe_id, step = data.get("recipe_id"), data.get("step", 0)
    if type(step) is not int or type(recipe_id) not in (int, type(None)):
        abort(400)
    open_recipe = chef.get(recipe_id) if recipe_id is not None else None
    load_dotenv(Path(__file__).parent / ".env")
    if os.environ.get("GEMINI_API_KEY", "").strip():
        try:
            return jsonify(gemini.ask(message, history, kitchen.everything(), open_recipe, step))
        except gemini.GeminiError as error:
            app.logger.warning("Gemini did not answer, CookMate does: %s", error)
    return jsonify(assistant.ask(message, history, kitchen.everything(), chef, open_recipe, max(0, step)))


@app.post("/api/chat/wake")
def wake():
    body()  # requiring JSON keeps other websites from posting here
    threading.Thread(target=assistant.wake, daemon=True).start()
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run()
