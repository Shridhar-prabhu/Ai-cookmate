"""See the recipes in model/recipes.db.

python export_recipes.py                 -> dish_names.txt (all 1.7 million dish names) and indian_recipes.txt (the 6,022 Indian recipes in full)
python export_recipes.py paneer tikka    -> the full recipe of the first 3 dishes whose name contains "paneer tikka"
"""
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
con = sqlite3.connect(f"file:{HERE / 'model' / 'recipes.db'}?mode=ro", uri=True)  # read only, so nothing can change


def full(recipe_id, title, ingredients, steps):
    return f"=== {recipe_id}. {title}\n\nINGREDIENTS:\n{ingredients}\n\nSTEPS:\n{steps}\n\n"


if len(sys.argv) > 1:
    name = " ".join(sys.argv[1:])
    found = con.execute("SELECT id, title, ingredients, steps FROM recipes WHERE title LIKE ? LIMIT 3", (f"%{name}%",)).fetchall()
    print("".join(full(*row) for row in found) or f"No dish name contains '{name}'.")
else:
    with open(HERE / "dish_names.txt", "w", encoding="utf-8") as out:
        out.writelines(f"{i}  {' '.join(t.split())}\n" for i, t in con.execute("SELECT id, title FROM recipes ORDER BY id"))
    with open(HERE / "indian_recipes.txt", "w", encoding="utf-8") as out:
        # ids below 6022 are the Indian recipes, see train.py
        out.writelines(full(*row) for row in con.execute("SELECT id, title, ingredients, steps FROM recipes WHERE id < 6022 ORDER BY id"))
    print("Done. Open dish_names.txt and indian_recipes.txt")
