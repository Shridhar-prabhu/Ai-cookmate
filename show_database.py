"""Prints every table of both CookMate databases. Only reads, never changes anything."""
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROWS = 10  # rows shown per table


def open_db(name):
    return sqlite3.connect(f"{(HERE / name).as_uri()}?mode=ro", uri=True)


def show(title, columns, rows, width=22):
    rows = [[" ".join(str(v).split()) for v in row] for row in rows]
    rows = [[v if len(v) <= width else v[:width - 3] + "..." for v in row] for row in rows]
    sizes = [max(map(len, column)) for column in zip(columns, *rows)]
    line = "+" + "+".join("-" * (s + 2) for s in sizes) + "+"
    print(f"\n{title}\n{line}")
    for row in [columns, *rows]:
        print("|" + "|".join(f" {v:<{s}} " for v, s in zip(row, sizes)) + "|")
        if row is columns:
            print(line)
    print(line if rows else "  (empty)")


def show_tables(name):
    db = open_db(name)
    print(f"\n{'=' * 70}\nDATABASE: {name}\n{'=' * 70}")
    for table, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        count = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        found = db.execute(f"SELECT * FROM {table} ORDER BY rowid LIMIT {ROWS}")
        shown = f", first {ROWS} shown" if count > ROWS else ""
        show(f"TABLE: {table}  ({count:,} rows{shown})", [c[0] for c in found.description], found.fetchall())
    return db


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    recipes = show_tables("model/recipes.db")
    kitchen = show_tables("kitchen.db")
    plan = kitchen.execute("SELECT data FROM plan").fetchone()
    if plan:
        def dish(recipe_id):
            found = recipes.execute("SELECT title FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
            return found[0] if found else "-"
        meals = ["breakfast", "lunch", "dinner"]
        show("The weekly plan with the names of the dishes (plan + recipes)", ["day", *meals],
             [[d["day"], *(dish(d["meals"].get(m)) for m in meals)] for d in json.loads(plan[0])["days"]], width=27)
