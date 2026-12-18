"""Run after training: python test_chef.py"""
import io
import json
import os
import tempfile
import urllib.error
from pathlib import Path

import app as site
import assistant
import gemini
from kitchen import Kitchen
from chef import DIET_FILTERS, diet_of, ruled_out
from photos import KINDS, photo
from planner import DIETS
from recipe import _parse as parse
from recipe import cooking_minutes, core, durations, equipment, in_pantry, serve, tokens
from similar import EATEN_AS, _meat_shown, any_photo
from steps import guide, plain, prepare

chef = site.chef
folder = tempfile.TemporaryDirectory()
site.kitchen = Kitchen(Path(folder.name) / "test.db")  # never touch the real pantry


def titles(query):
    return [r["title"].lower() for r in chef.search(query)["recipes"]]


# The named dish comes first, across cuisines, and every recipe is complete.
for dish in ["chicken biryani", "masala dosa", "pizza", "sushi", "pad thai", "gulab jamun", "puran poli", "pani puri",
             "beef wellington", "vada pav", "omelette", "chole", "momos", "chakli", "undhiyu"]:
    top = chef.search(dish)["recipes"][0]
    assert set(tokens(dish)) <= set(tokens(top["title"])), (dish, top["title"])
    assert len(top["ingredients"]) >= 2 and len(top["steps"]) >= 2, top

assert len(titles("chocolate cake")) == 8  # many recipes share this exact name
assert "65" in titles("chicken 65")[0]

# Typos are fixed, real but rare dish names are not touched.
assert chef.search("chiken curry")["corrections"] == {"chiken": "chicken"}
assert chef.search("panner butter masala")["corrections"] == {"panner": "paneer"}
assert chef.search("chiken without eggs")["corrections"] == {"chiken": "chicken"}
assert chef.search("puran poli")["corrections"] == {}

# Ruled-out food appears nowhere in the recipe, not even in the steps.
for query, banned in [("chocolate cake without eggs", {"egg"}), ("curry without onion and garlic", {"onion", "garlic"}),
                      ("cookies without nuts", {"nut", "almond", "peanut", "walnut", "pecan"}),
                      ("nut-free brownies", {"nut", "walnut", "pecan"}), ("veg biryani", {"chicken", "mutton", "shrimp", "egg"}),
                      ("vegan soup", {"chicken", "milk", "butter", "egg"})]:
    found = chef.search(query)["recipes"]
    assert found, query
    for r in found:
        text = " ".join([r["title"], *(i["text"] for i in r["ingredients"]), *r["steps"]])
        assert banned.isdisjoint(tokens(text)), (query, r["title"])
for query in ["gluten free bread", "pizza without gluten"]:
    found = chef.search(query)["recipes"]
    assert found and all("gluten" in tokens(" ".join([r["title"], *(i["text"] for i in r["ingredients"])])) for r in found), query
assert any("chicken" in t for t in titles("non veg biryani"))

# The website answers, and bad input does not crash it.
web = site.app.test_client()
for page in ["/", "/cook", "/pantry", "/planner"]:
    assert b"CookMate" in web.get(page).data, page
assert web.get("/api/search?q=pasta").json["recipes"]
assert web.get("/api/search?q=").status_code == 400
for junk in ["xyzzyq", "!!!", "without", "' OR 1=1 --", "without eggs", "बिरयानी"]:
    assert web.get("/api/search", query_string={"q": junk}).status_code == 200, junk
assert web.get("/api/search?q=xyzzyq").json["recipes"] == []

# Ingredient lines become structured data.
assert parse("1 1/2 cups all-purpose flour, sifted") == ("1 1/2", "cups", "all-purpose flour")
assert parse("2 cloves garlic, minced") == ("2", "cloves", "garlic")
assert parse("3 large eggs") == ("3", "", "eggs")
assert parse("Salt - to taste") == ("", "", "salt")

# The pantry matches the same food under another name, but not a different food with a similar name.
for have, line in [("brinjal", "1 large eggplant, cubed"), ("chicken", "1 1/2 lbs boneless chicken breasts"),
                   ("oil", "2 tbsp olive oil"), ("cumin", "1 tsp cumin powder"), ("garlic", "2 cloves garlic"),
                   ("butter", "2 tbsp butter or oil"), ("capsicum", "1 green bell pepper"), ("curd", "1 cup yogurt")]:
    assert in_pantry(line, [core(have)]), (have, line)
for have, line in [("chicken", "2 cups chicken broth"), ("milk", "1 can coconut milk"), ("butter", "1/2 cup peanut butter"),
                   ("garlic", "1 tsp garlic powder"), ("rice", "1 cup rice flour"), ("potato", "2 sweet potatoes"),
                   ("cloves", "2 cloves garlic"), ("butter", "butter and flour for the pan"), ("egg", "1 eggplant")]:
    assert not in_pantry(line, [core(have)]), (have, line)
assert equipment(["Preheat oven to 350.", "Blend in a blender."]) == ["oven", "blender or mixer grinder"]
assert equipment(["Cook at 375 degrees for 30 minutes."]) == ["oven"]
assert equipment(["Put it in a Dutch oven."]) == [] and equipment(["Microwave for 2 minutes."]) == ["microwave"]

# Method 1: ingredients in, dishes out, and the pantry is remembered.
assert web.get("/api/recommend").status_code == 400
web.post("/api/pantry", json={"items": "eggs, bread, milk, butter and sugar"})
assert Kitchen(site.kitchen.path).pantry() == ["bread", "butter", "eggs", "milk", "sugar"]
dishes = web.get("/api/recommend").json["recipes"]
assert dishes[0]["have_count"] == dishes[0]["need_count"] and any("french toast" in d["title"].lower() for d in dishes)
assert any("palak" in r["title"].lower() for r in chef.recommend(["paneer", "palak"]))
assert chef.recommend(["xyzzyq"]) == []

# Equipment they do not have is avoided in both methods.
web.post("/api/equipment", json={"name": "oven", "have": False})
assert not any("oven" in d["equipment"] for d in web.get("/api/recommend").json["recipes"][:5])
assert web.get("/api/search?q=roast chicken").json["recipes"]
assert web.post("/api/equipment", json={"name": "spaceship", "have": True}).status_code == 400

assert "oven" not in web.get("/api/search?q=chocolate cake").json["recipes"][0]["equipment"]

# Diet and time filters hold in both methods, also in the steps.
for address in ["/api/search?q=curry", "/api/recommend?"]:
    for diet in DIET_FILTERS:
        found = web.get(f"{address}&diet={diet}&minutes=45").json["recipes"]
        assert found or (diet == "nonveg" and "recommend" in address), (address, diet)
        for d in found:
            text = {w for t in (d["title"], *(i["text"] for i in d["ingredients"]), *d["steps"]) for w in tokens(t)}
            assert d["minutes"] <= 45 and text.isdisjoint(ruled_out(DIET_FILTERS[diet])), (diet, d["title"])
            assert diet != "nonveg" or d["diet"] == "Non-vegetarian", d["title"]
for bad in ["diet=fruit", "minutes=-5", "minutes=abc", "minutes=999999"]:
    assert web.get(f"/api/search?q=curry&{bad}").status_code == 400, bad

# Times and servings are read from the text.
assert durations("Bake 30 to 35 minutes, rest half an hour.") == [(1800, 2100), (1800, 1800)]
assert durations("Simmer for 1 1/2 hours") == [(5400, 5400)] and durations("Bake at 350 degrees.") == []
assert cooking_minutes({"info": {}, "steps": ["Boil 20 minutes.", "Serve."]}) == 25
assert cooking_minutes({"info": {"minutes": 40}, "steps": []}) == 40
for text, quantity, doubled in [("1 1/2 cups rice", "1 1/2", "3 cups rice"), ("2-3 onions", "2-3", "4-6 onions"),
                                ("1-1/2 tsp salt", "1-1/2", "3 tsp salt"), ("Salt to taste", "", "Salt to taste"), ("1/0 cup x", "1/0", "1/0 cup x")]:
    served = serve({"info": {"servings": 2}, "ingredients": [{"text": text, "quantity": quantity}]}, 4)
    assert served["ingredients"][0]["text"] == doubled, (served, doubled)
four = web.get("/api/recipe/0?servings=12").json
assert four["info"]["servings"] == 12 and four["ingredients"][0]["text"].startswith("12 Karela")
assert len(four["guide"]) == len(four["steps"]) and web.get("/api/recipe/0?servings=0").status_code == 400

# Steps become short and plain, and lose no number, temperature or condition.
for step, easy in [
    ("To begin making the Palak Paneer Recipe, we will first saute the onions until soft.", ["Gently fry the onions until soft."]),
    ("Preheat oven to 400°F. Line a tray; set aside.", ["Heat the oven to 400°F (205°C).", "Line a tray.", "Keep aside."]),
    ("Bake at 350 degrees for 25 min. Remove from oven.", ["Bake at 350°F (175°C) for 25 minutes.", "Remove from oven."]),
    ("Bring the water to a boil, add the rice and simmer for 10 mins.", ["Heat the water until it boils.", "Add the rice and simmer for 10 minutes."]),
    ("If the sauce is thin, then add 1 tbsp. flour.", ["If the sauce is thin, then add 1 tablespoon flour."]),
    ("Heat the oven to 200 degrees.", ["Heat the oven to 200 degrees."]),  # could be either scale, so nothing is claimed
    ("Dice potatoes, and place in a bowl.", ["Cut potatoes into small cubes.", "Place in a bowl."])]:
    assert plain(step) == easy, plain(step)
easy = guide({"steps": ["Melt butter in a pan.", "Add the onion and butter and simmer.", "Simmer more."],
              "ingredients": [{"quantity": "2", "unit": "tablespoons", "name": "butter"}, {"quantity": "1", "unit": "", "name": "onion"}]})
assert [s["uses"] for s in easy] == [["2 tablespoons butter"], ["1 onion"], []]  # each amount once, where it is first needed
assert easy[1]["tips"] and not easy[2]["tips"]
# Beginner help: what to prepare, how to do it, and never a wrong list of ingredients.
beginner = {"info": {}, "ingredients": [{"text": "2 onions, finely chopped", "quantity": "2", "unit": "", "name": "onions"},
                                        {"text": "1 cup flour", "quantity": "1", "unit": "cup", "name": "flour"}, {"text": "1 cup tomato puree", "quantity": "1", "unit": "cup", "name": "tomato puree"}],
            "steps": ["Grind all the ingredients to be ground.", "Heat oil in a pan and add the onions.", "Mix all the ingredients.", "Bake until golden.", "Serve with steamed rice."]}
ready, help = prepare(beginner), guide(beginner)
assert [j["name"] for j in ready["jobs"]] == ["onions"] and "grain of rice" in ready["jobs"][0]["how"]
assert {"knife and cutting board", "wide pan", "oven and a baking tray or tin"} <= set(ready["tools"])
assert help[0]["uses"] == [] and help[1]["uses"] == ["2 onions"] and help[2]["uses"] == ["1 cup flour", "1 cup tomato puree"]
assert "bubbles" in help[1]["tips"][0] and "does not say how hot" in help[3]["tips"][0] and help[4]["tips"] == []
assert "sink, it blocks" in guide({**beginner, "steps": ["Drain off the fat."]})[0]["tips"][0]
for i in (0, 700, 3000, 5000, 100_000, 900_000):
    r = web.get(f"/api/recipe/{i}").json
    assert len(r["guide"]) == len(r["steps"]) and all(s["lines"] for s in r["guide"]), r["title"]

# Photos show the dish itself. Another main food, another kind of dish or the wrong diet means no photo.
for title, diet, kind in [
    ("Easy Palak Paneer Recipe", "Vegetarian", "palak paneer"), ("Chicken Biryani", "Non-vegetarian", "biryani"), ("Chicken Biryani With Raita", "Non-vegetarian", "biryani"),
    ("Chicken 65", "Non-vegetarian", "chicken 65"), ("Chicken Supreme", "Non-vegetarian", None), ("Pan Fried Banana", "Vegetarian", None),
    ("White Pumpkin Curry", "Vegetarian", None), ("Buttermilk Pie", "Vegetarian", "buttermilk pie"), ("Pineapple Chutney", "Vegetarian", None), ("Corn Stuffed Paratha", "Vegetarian", "paratha"), ("Beetroot Halwa", "Vegetarian", None), ("Chicken Noodle Casserole", "Non-vegetarian", None),
    ("Beetroot Sponge Dosa", "Vegetarian", None), ("Aloo Biryani", "Non-vegetarian", None), ("Zzqx", "Vegetarian", None)]:
    found = photo(title, diet)
    assert (found and found["kind"]) == kind, (title, found and found["kind"])
assert all(p["image"].startswith("https://") and p["credit"] for k in json.loads(Path("photos.json").read_text("utf-8")) for p in k["photos"])

# Every recipe has a photo now. A similar one says so, and never shows meat the recipe does not contain.
shows = {k["names"][0]: (k["shows"], _meat_shown(k)) for k in KINDS}
for i in (*range(0, 6022, 23), *range(7000, 1_700_000, 9001)):
    row = chef.get(i)
    found, diet = any_photo(row), diet_of(row)
    seen, meat = shows[found["kind"]]
    assert seen in {"Vegetarian": ("",), "Contains egg": ("", "egg")}.get(diet, ("", "egg", "meat")), (row["title"], found["kind"])
    if found.get("similar"):
        words = set(tokens(" ".join([row["title"], *row["ingredients"]])))
        assert all(words & set(EATEN_AS[m].split()) for m in meat), (row["title"], found["kind"])
    else:
        assert found == photo(row["title"], diet, i)

# Weekly planner: seven full days, nothing twice, the diet is kept, and the plan is remembered.
servings = {"breakfast": 1, "lunch": 2, "dinner": 5}
assert web.get("/api/plan").json["plan"] is None
for diet in DIETS:
    made = web.post("/api/plan", json={"diet": diet, "servings": servings}).json["plan"]
    meals = [d["meals"][m] for d in made["days"] for m in servings]
    assert len(made["days"]) == 7 and all(meals) and len({m["id"] for m in meals}) == 21, diet
    if diet in DIET_FILTERS and diet != "nonveg":
        assert all(web.get(f"/api/recipe/{m['id']}").json["diet"] in ("Vegetarian", "Contains egg")[:1 + (diet == "egg")] for m in meals), diet
    assert not any("oven" in web.get(f"/api/recipe/{m['id']}").json["equipment"] for m in meals)  # unticked above
assert web.get("/api/plan").json["plan"]["days"] == made["days"] and made["servings"] == servings
for bad in [{}, {"diet": "x", "servings": servings}, {"diet": "", "servings": {"lunch": 2}}, {"diet": "", "servings": {**servings, "lunch": 0}},
            {"diet": [], "servings": servings}, {"diet": "", "servings": {**servings, "lunch": True}}]:
    assert web.post("/api/plan", json=bad).status_code == 400, bad
today = web.get("/api/home").json
assert len(today["today"]) == 8 and today["pantry"] and today["today"] == web.get("/api/home").json["today"]

# Shopping list: no duplicates, and bought food lands in the pantry.
for _ in range(2):
    state = web.post("/api/shopping", json={"items": [{"name": "Vanilla", "amount": "1 tsp"}], "dish": "Cake"}).json
assert len(state["shopping"]) == 1
state = web.post(f"/api/shopping/{state['shopping'][0]['id']}/bought", json={}).json
assert state["shopping"] == [] and "vanilla" in state["pantry"]

# Steps are remembered until the dish is finished.
dish = dishes[0]["id"]
web.post(f"/api/progress/{dish}", json={"step": 2})
assert web.get(f"/api/recipe/{dish}").json["step"] == 2
assert web.get("/api/kitchen").json["cooking"][0]["recipe_id"] == dish
assert web.post(f"/api/progress/{dish}", json={"step": len(dishes[0]["steps"])}).json["cooking"] == []
assert web.get(f"/api/recipe/{dish}").json["schema_org"]["@type"] == "Recipe"

# Bad requests are refused.
assert web.get("/api/recipe/999999999").status_code == 404
for path, data in [("pantry", {"items": 5}), ("pantry", []), ("shopping", {"items": "x"}), (f"progress/{dish}", {"step": "2"}),
                   ("chat", {"message": ""}), ("chat", {"message": "hi", "recipe_id": "1"})]:
    assert web.post(f"/api/{path}", json=data).status_code == 400, (path, data)
assert web.post("/api/pantry", data="items=x").status_code == 415  # what another website could send

# Chatbot, with a stand-in for Google.
sent = []


def fake_google(request, timeout):
    sent.append(request)
    if isinstance(google_says, int):
        raise urllib.error.HTTPError(request.full_url, google_says, "", {}, io.BytesIO(b"{}"))
    return io.BytesIO(json.dumps({"steps": [{"type": "thought"}, {"type": "model_output", "content": [
        {"type": "text", "text": google_says}]}]}).encode())


real_urlopen = gemini.urllib.request.urlopen
gemini.urllib.request.urlopen = fake_google
gemini.load_dotenv = site.load_dotenv = lambda path: None
assistant._model = lambda: None  # no language model: the answers must be right without one
for asked in ["How do I know if an egg is fresh?", "is my egg still good"]:
    assert "lies flat at the bottom" in assistant.facts_for(asked)[0][1], asked
os.environ.pop("GEMINI_API_KEY", None)
question = {"message": "No cream?", "recipe_id": dish, "step": 1, "history": [{"who": "Person", "text": "Hello"}]}
reply = web.post("/api/chat", json=question)
assert reply.status_code == 200 and "Instead of cream" in reply.json["reply"] and not sent  # no key: CookMate answers itself
os.environ["GEMINI_API_KEY"] = "test-key"
google_says = json.dumps({"reply": "Use milk.", "dish": "Lassi", "shopping": ["milk"]})
assert web.post("/api/chat", json=question).json == {"reply": "Use milk.", "dishes": ["Lassi"], "shopping": ["milk"]}
body = json.loads(sent[0].data)
assert body["store"] is False and "test-key" not in sent[0].full_url
assert all(part in body["input"] for part in ("vanilla", "oven", dishes[0]["title"], "Hello", "No cream?"))
for google_says in (429, 500, "not json", "[]"):
    assert "Instead of cream" in web.post("/api/chat", json=question).json["reply"], google_says  # Gemini failed: CookMate answers
os.environ.pop("GEMINI_API_KEY")


# The chatbot without any key. Facts about safety come word for word, and the model cannot change them.
def chat(message, recipe_id=None, step=0):
    return web.post("/api/chat", json={"message": message, "recipe_id": recipe_id, "step": step}).json


for question, part in [("how do I know when chicken is done", "74°C"), ("can i eat raw rajma", "make you ill"), ("my curry is too salty", "Too salty"),
                       ("I have no oven, how do I bake a cake?", "without an oven"), ("how many grams is a cup of flour", "125 g"), ("I burned my hand", "20 minutes"),
                       ("who won the world cup", "do not know")]:
    assert part in chat(question)["reply"], (question, chat(question))
    if part in ("74°C", "make you ill", "20 minutes"):
        assistant._say = lambda *_: "Something wrong."
        assert part in chat(question)["reply"], question
        assistant._say = lambda *_: None
assert chat("what can I cook with paneer and spinach")["dishes"] and "Masala Dosa" in chat("how to make masala dosa")["dishes"][0]
assert chat("what is the next step?", 0, 2)["reply"].startswith("Step 4 of 15") and "karela" in chat("what do I need to buy", 0)["shopping"]
assert "last step" in chat("what is the next step?", 0, 99)["reply"]
# Ingredients come word for word from the recipe, never from the model.
assistant._say = lambda *_: "Use cherries."
for question in ["what are the ingredients for masala dosa", "ingredients of masala dosa", "what do I need to make masala dosa"]:
    said = chat(question)
    assert said["reply"].startswith("Ingredients for ") and "cherries" not in said["reply"] and "Masala Dosa" in said["dishes"][0], (question, said)
said = chat("how to make masala dosa")["reply"]
assert said.startswith("You need:\n- ") and said.endswith("Use cherries."), said
karela = site.chef.get(0)
assert chat("what ingredients do I need", 0)["reply"] == f"Ingredients for {karela['title']}:\n- " + "\n- ".join(karela["ingredients"])
assert chat("what ingredients do I need")["reply"].startswith("Tell me the dish")
assistant._say = lambda *_: None
folder.cleanup()
print("all checks passed")
