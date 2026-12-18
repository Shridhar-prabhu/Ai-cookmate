"""Picks meals for a week from the recipes that say which meal they are for and how many people they serve."""
import random
import re
import sqlite3
from contextlib import closing

from chef import clear_steps, diet_of, suits
from photos import _words, photo
from recipe import cooking_minutes, equipment

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MEALS = {"breakfast": ("Breakfast", "Brunch"), "lunch": ("Lunch", "Main Course", "One Pot Dish"),
         "dinner": ("Dinner", "Main Course", "One Pot Dish")}
DIETS = {"": "Everything", "veg": "Vegetarian (no egg)", "egg": "Vegetarian with egg", "vegan": "Vegan", "nonveg": "Non-vegetarian",
         "diabetic": "Diabetic friendly", "protein": "High protein"}
LABELS = {"diabetic": "Diabetic Friendly", "protein": "High Protein"}  # these follow the label in the dataset

# Filed under lunch or dinner in the data, but not a meal by themselves.
SIDES = set("naan roti puri bread bun focaccia pita bagel kulcha chutney raita pickle papadum papad hummus tzatziki salsa guacamole dip sauce gravy pesto dressing "
            "vinaigrette jam lassi juice smoothie lemonade coffee tea chai shake powder podi".split())


def is_side(title):
    return bool(SIDES & set(_words(re.split(r"\(| with | - |\|", title.lower())[0])[-2:]))


def dish_photo(row):
    return photo(row["title"], diet_of(row), row["id"])


class Planner:
    def __init__(self, chef):
        with closing(sqlite3.connect(chef.db_path)) as con:
            ids = [i for i, in con.execute("SELECT id FROM recipes WHERE info LIKE '%\"servings\"%'")]
        self.rows = [r for r in chef._rows(ids) if 1 <= (r["info"].get("servings") or 0) <= 12 and clear_steps(r["steps"]) >= 3
                     and cooking_minutes(r) <= 120]
        self.tools = {r["id"]: set(equipment(r["steps"])) for r in self.rows}

    def choices(self, meal, diet="", lacking=()):
        if diet == "nonveg" and meal == "breakfast":
            diet = "egg"  # hardly any breakfast recipe has meat
        label = LABELS.get(diet)
        return [r for r in self.rows if any(course in r["info"].get("course", "") for course in MEALS[meal])
                and (meal == "breakfast" or not is_side(r["title"]))
                and (label in r["info"].get("diet", "") if label else suits(r, diet)) and self.tools[r["id"]].isdisjoint(lacking)]

    def pick(self, meal, count, diet="", lacking=(), seed=None, used=None):
        """Recipes in random order. Dishes with a photo come first, and different kinds, so that no two days look the same."""
        rows = self.choices(meal, diet, lacking)
        random.Random(seed).shuffle(rows)
        used = set() if used is None else used  # recipe ids and kinds of dishes
        picked = []
        for with_photo, new_kind in ((True, True), (False, True), (False, False)):
            for r in rows:
                shown = dish_photo(r)
                kind = shown["kind"] if shown else r["title"]
                if len(picked) < count and r["id"] not in used and (shown or not with_photo) and not (new_kind and kind in used):
                    used |= {r["id"], kind}
                    picked.append(r)
        return picked

    def week(self, diet, lacking=()):
        used = set()
        meals = {meal: self.pick(meal, 7, diet, lacking, used=used) for meal in MEALS}
        return [{"day": day, "meals": {meal: rows[i]["id"] if i < len(rows) else None for meal, rows in meals.items()}}
                for i, day in enumerate(DAYS)]
