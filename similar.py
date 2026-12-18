"""For a dish without a photo of its own: the photo of the most similar dish, marked as "similar".
The trained network puts every recipe at a point in space, near recipes with the same ingredients and steps. Each kind of dish
in photos.json gets the average point of its own recipes, and a new recipe takes the photo of the nearest kind."""
import json
import re
import sqlite3
from functools import lru_cache

import numpy as np

from chef import MODEL, diet_of
from photos import FOODS, FORMS, KINDS, SAME, VISIBLE, _words, photo
from recipe import stem, tokens

FILE = MODEL / "kind_vectors.npz"
TYPES = {SAME.get(stem(w), stem(w)) for w in FORMS} | set("dal soup rice cake pie roll bread salad pasta noodle omelette stew dumpling momo idli dosa".split())
TYPES -= set("butter powder mix fry fried grilled stuffed crispy vegan frozen leftover creamed sun dry topping square cup bowl".split())
DRINKS = set("""tea chai coffee juice smoothie shake milkshake lassi drink punch cocktail lemonade soda water cider latte mojito margarita martini sherbet sharbat panna thandai eggnog
chocolate_drink cooler slush sangria mocktail spritzer toddy kahwa buttermilk cappuccino tonic""".split())
FOOD_WORDS = {SAME.get(stem(w), stem(w)) for w in FOODS}
# Meat that a photo shows. Nobody should see beef, pork or fish on a recipe that does not contain it.
MEAT = {
    "beef": "beef steak hamburger meatloaf meatball chili goulash stroganoff wellington bolognese pot_roast taco tamale mac",
    "pork": "pork ham sausage bacon pepperoni carbonara ramen benedict jambalaya gumbo cordon dim sum jiaozi panini calzone hot_dog dog club rice_and_beans casserole",
    "mutton": "mutton lamb josh keema nihari haleem seekh shami shepherd moussaka dolma shawarma vindaloo",
    "fish": "fish salmon tuna sushi ceviche matthi", "shrimp": "shrimp crab scallop clam chowder paella grit yum lobster",
    "chicken": "chicken 65 wing tikka tandoori kung tso teriyaki enchilada burrito fajita satay", "turkey": "turkey"}
EATEN_AS = {"beef": "beef steak veal", "pork": "pork ham bacon sausage pepperoni prosciutto chorizo", "mutton": "mutton lamb goat keema",
            "fish": "fish salmon tuna cod tilapia trout sardine mackerel halibut catfish anchovy", "shrimp": "shrimp prawn crab scallop clam lobster mussel squid oyster",
            "chicken": "chicken hen", "turkey": "turkey"}


def _meat_shown(kind):
    words = {w for name in kind["names"][:2] for w in _words(name)}
    return {meat for meat, signs in MEAT.items() if words & {SAME.get(stem(s), stem(s)) for s in signs.split()}} if kind["shows"] == "meat" else set()


def build(step=8):
    """Averages the points of the recipes whose name fits a photo exactly. Run after train.py or after changing photos.json."""
    food, vocab = np.load(MODEL / "food_vectors.npy", mmap_mode="r"), json.loads((MODEL / "vocab.json").read_text())
    names = np.load(MODEL / "name_vectors.npy", mmap_mode="r")
    total, found = np.zeros((len(KINDS), food.shape[1]), np.float32), np.zeros(len(KINDS), int)
    place = {k["names"][0]: i for i, k in enumerate(KINDS)}
    con = sqlite3.connect(MODEL / "recipes.db")
    for i, title, ingredients in con.execute("SELECT id, title, ingredients FROM recipes WHERE id < 6022 OR id % ? = 0", (step,)):
        shown = photo(title, diet_of({"title": title, "ingredients": ingredients.split("\n"), "steps": []}), i)
        if shown:
            total[place[shown["kind"]]] += food[i] / 127
            found[place[shown["kind"]]] += 1
    con.close()
    for i, kind in enumerate(KINDS):  # the name itself counts like ten recipes, and is all there is for a rare dish
        words = [vocab[w] for w in tokens(kind["names"][0]) if w in vocab]
        if words:
            point = names[words].sum(0)
            total[i] += 10 * point / max(float(np.linalg.norm(point)), 1e-6)
    total /= np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-6)
    np.savez(FILE, points=total, names=np.array(list(place)))
    print(f"{len(KINDS)} kinds of dishes placed, {int((found == 0).sum())} of them by name only")


@lru_cache(maxsize=1)
def _load():
    saved = np.load(FILE)
    place = {str(n): i for i, n in enumerate(saved["names"])}
    kinds = [k for k in KINDS if k["names"][0] in place]  # photos added later wait for the next build
    words = [({w for name in k["names"] for w in _words(name)}, {_type(name) for name in k["names"]} - {None},
              set(_words(k["names"][0])) & FOOD_WORDS, bool(set(_words(k["names"][0])) & DRINKS or k["names"][0] == "hot chocolate")) for k in kinds]
    return (kinds, saved["points"][[place[k["names"][0]] for k in kinds]], np.load(MODEL / "food_vectors.npy", mmap_mode="r"),
            words, [_meat_shown(k) for k in kinds])


def _type(title):
    """What kind of thing it is: "Beetroot Halwa Recipe" is a halwa."""
    first = re.split(r"\(|\bwith\b|\bin\b| - |/|\||–|,", title.lower())[0]
    found = [w for w in _words(first) if w in TYPES] or [w for w in _words(title) if w in TYPES]
    return found[-1] if found else None


@lru_cache(maxsize=20_000)
def _nearest(recipe_id, title, diet, inside, contains, side):
    kinds, points, food, words, meats = _load()
    score = points @ (np.asarray(food[recipe_id], np.float32) / 127)
    kind_of_dish, visible = _type(title) or side, set(_words(title)) & VISIBLE
    drink = bool(set(_words(title)) & DRINKS)
    for i, kind in enumerate(kinds):
        named, types, foods, is_drink = words[i]
        if kind["shows"] == "meat" and (diet != "Non-vegetarian" or not meats[i] <= set(inside)) or kind["shows"] == "egg" and diet == "Vegetarian":
            score[i] = -9
            continue
        # The same type of dish looks most alike. A photo whose main food is not in the recipe would mislead.
        score[i] += 0.5 * (kind_of_dish in types) + 0.12 * len(visible & named) - 0.2 * len(foods - contains)
        score[i] += 0.35 * bool(inside and meats[i]) - 0.6 * (is_drink != drink)
    return int(np.argmax(score))


def any_photo(row):
    """The photo of this dish, or else of the most similar one."""
    diet = diet_of(row)
    exact = photo(row["title"], diet, row["id"])
    if exact or not FILE.exists():
        return exact
    lines = [line for line in row["ingredients"] if not re.search(r"\b(broth|stock|bouillon|soup|cube)", line.lower())]
    words = {w for text in (row["title"], *lines) for w in tokens(text)}
    inside = tuple(meat for meat, names in EATEN_AS.items() if words & set(names.split()))
    kind = _load()[0][_nearest(row["id"], row["title"], diet, inside, frozenset(_words(" ".join((row["title"], *row["ingredients"])))),
                              "sabzi" if row.get("info", {}).get("course") == "Side Dish" else None)]
    return {**kind["photos"][row["id"] % len(kind["photos"])], "kind": kind["names"][0], "similar": True}


if __name__ == "__main__":
    build()
