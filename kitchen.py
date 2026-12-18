"""What the chef remembers between visits: pantry, shopping list, equipment and how far each dish is."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from recipe import EQUIPMENT

# shortcut: one kitchen for everybody who opens the site, add a user column if it ever gets accounts.
# shortcut: progress and plan point at recipe ids, which can shift if train.py is run on different data.
SCHEMA = """
CREATE TABLE IF NOT EXISTS pantry (name TEXT PRIMARY KEY COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS shopping (id INTEGER PRIMARY KEY, name TEXT COLLATE NOCASE, amount TEXT, dish TEXT,
                                     UNIQUE (name, amount, dish));
CREATE TABLE IF NOT EXISTS lacking (equipment TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS progress (recipe_id INTEGER PRIMARY KEY, title TEXT, step INTEGER, total INTEGER,
                                     updated TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS plan (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT);
"""


class Kitchen:
    def __init__(self, path=Path(__file__).parent / "kitchen.db"):
        self.path = path
        with closing(sqlite3.connect(path)) as con:
            con.executescript(SCHEMA)

    def _run(self, sql, rows):
        with closing(sqlite3.connect(self.path)) as con, con:
            con.executemany(sql, rows)

    def _read(self, sql):
        with closing(sqlite3.connect(self.path)) as con:
            con.row_factory = sqlite3.Row
            return [dict(row) for row in con.execute(sql)]

    def pantry(self):
        return [row["name"] for row in self._read("SELECT name FROM pantry ORDER BY name")]

    def lacking(self):
        return [row["equipment"] for row in self._read("SELECT equipment FROM lacking")]

    def progress(self):
        return self._read("SELECT recipe_id, title, step, total FROM progress ORDER BY updated DESC")

    def everything(self):
        lacking = self.lacking()
        return {"pantry": self.pantry(), "shopping": self._read("SELECT * FROM shopping ORDER BY id"),
                "equipment": [{"name": name, "have": name not in lacking} for name in EQUIPMENT], "cooking": self.progress()}

    def add_pantry(self, names):
        self._run("INSERT OR IGNORE INTO pantry VALUES (?)", [(n,) for n in names])

    def remove_pantry(self, name):
        self._run("DELETE FROM pantry WHERE name = ?", [(name,)])

    def add_shopping(self, items, dish):
        self._run("INSERT OR IGNORE INTO shopping (name, amount, dish) VALUES (?,?,?)", [(n, a, dish) for n, a in items])

    def remove_shopping(self, item_id):
        self._run("DELETE FROM shopping WHERE id = ?", [(item_id,)])

    def bought(self, item_id):
        """Bought food moves from the shopping list into the pantry."""
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("INSERT OR IGNORE INTO pantry SELECT name FROM shopping WHERE id = ?", (item_id,))
            con.execute("DELETE FROM shopping WHERE id = ?", (item_id,))

    def set_equipment(self, name, have):
        self._run("DELETE FROM lacking WHERE equipment = ?" if have else "INSERT OR IGNORE INTO lacking VALUES (?)", [(name,)])

    def save_step(self, recipe_id, title, step, total):
        if 0 < step < total:
            self._run("INSERT OR REPLACE INTO progress (recipe_id, title, step, total) VALUES (?,?,?,?)",
                      [(recipe_id, title, step, total)])
        else:  # not started, or finished
            self._run("DELETE FROM progress WHERE recipe_id = ?", [(recipe_id,)])

    def plan(self):
        rows = self._read("SELECT data FROM plan")
        return json.loads(rows[0]["data"]) if rows else None

    def save_plan(self, plan):
        self._run("INSERT OR REPLACE INTO plan VALUES (1, ?)", [(json.dumps(plan),)])
