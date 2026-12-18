"""The chef model: turns "spicy chicken biryani without onion" into real recipes."""
import json
import re
import sqlite3
from collections import Counter, defaultdict
from difflib import get_close_matches
from functools import cached_property, lru_cache, reduce
from pathlib import Path

import numpy as np

from recipe import SAME, cooking_minutes, core, equipment, is_staple, stem, structure, tokens

MODEL = Path(__file__).parent / "model"

# "without nuts" must also rule out almonds, so broad groups are spelled out.
SEAFOOD = "seafood fish salmon tuna cod tilapia anchovy halibut trout sardine mackerel haddock catfish snapper "\
          "flounder grouper swordfish mahi eel caviar octopus surimi pomfret rohu hilsa kingfish surmai bhetki herring"
SHELLFISH = "shellfish shrimp prawn crab lobster clam mussel oyster scallop squid crawfish crayfish"
GROUPS = {
    "nut": "nut peanut almond cashew walnut pecan pistachio hazelnut macadamia praline marzipan nutella",
    "dairy": "dairy milk buttermilk butter cheese cream creme curd dahi yogurt yoghurt ghee paneer khoya malai mozzarella "
             "parmesan cheddar ricotta feta brie gouda provolone gruyere mascarpone velveeta custard whey halloumi queso kefir mawa chenna",
    "egg": "egg omelette omelet mayonnaise mayo meringue aioli eggnog",
    "seafood": f"{SEAFOOD} {SHELLFISH}",
    "fish": SEAFOOD,
    "shellfish": SHELLFISH,
    "meat": "meat chicken beef pork lamb mutton goat turkey duck bacon ham sausage veal keema mince steak pepperoni "
            f"salami prosciutto chorizo pancetta gelatin jello marshmallow lard suet hamburger frankfurter wiener kielbasa bratwurst "
            f"pastrami bologna liver oxtail venison rabbit quail hen brisket sparerib gosht murgh kheema {SEAFOOD} {SHELLFISH}",
}
# In India "veg" also means no egg, unlike "vegetarian" elsewhere.
DIETS = {"vegetarian": ["meat"], "veg": ["meat", "egg"], "vegan": ["meat", "dairy", "egg", "honey"], "eggless": ["egg"]}
# What the diet filter on the page rules out. Non-vegetarian instead asks for meat or fish.
DIET_FILTERS = {"veg": DIETS["veg"], "egg": DIETS["vegetarian"], "vegan": DIETS["vegan"], "nonveg": []}
MEATS = set(GROUPS["meat"].split()) - {"gelatin", "jello", "marshmallow", "lard", "suet"}


def ruled_out(groups):
    return {word for group in groups for word in (group, *GROUPS.get(group, "").split())}


def diet_of(row):
    """Judged by the words in the recipe, so it can be wrong about an unusual ingredient."""
    words = {w for text in (row["title"], *row["ingredients"], *row["steps"]) for w in tokens(text)}
    if words & ruled_out(["meat"]):
        return "Non-vegetarian"
    return "Contains egg" if words & ruled_out(["egg"]) else "Vegetarian"


def suits(row, diet):
    """For rows that do not come from a filtered search."""
    if diet == "nonveg":
        return diet_of(row) == "Non-vegetarian"
    words = {w for text in (row["title"], *row["ingredients"], *row["steps"]) for w in tokens(text)}
    return words.isdisjoint(ruled_out(DIET_FILTERS.get(diet, [])))


def clear_steps(steps):
    """How many steps are real instructions; some source recipes are cut into scraps like "flour,"."""
    return sum(len(s.split()) >= 4 for s in steps)


class Chef:
    def __init__(self, folder=MODEL):
        self.db_path = folder / "recipes.db"
        self.vocab = json.loads((folder / "vocab.json").read_text())
        self.trusted = set(json.loads((folder / "trusted.json").read_text()))
        load = lambda name: np.load(folder / f"{name}.npy", mmap_mode="r")
        self.idf, self.df, self.title_norm = load("idf"), load("df"), load("title_norm")
        self.name_vectors, self.food_vectors = load("name_vectors"), load("food_vectors")
        self.postings = {part: (load(f"{part}_ptr"), load(f"{part}_idx")) for part in ("title", "all")}
        self.word_count = np.bincount(self.postings["all"][1], minlength=len(self.title_norm)).astype(np.float32)

    def _recipes_with(self, word, part="all"):
        ptr, idx = self.postings[part]
        i = self.vocab[word]
        return idx[ptr[i]:ptr[i + 1]]

    @lru_cache(maxsize=2000)
    def _fix_typo(self, word):
        """Return the word, or the common word it is probably a misspelling of, or None."""
        df = self.df[self.vocab[word]] if word in self.vocab else 0
        common = [w for w, i in self.vocab.items() if w[0] == word[0] and self.df[i] > max(100, 30 * df)]
        close = get_close_matches(word, common, n=1, cutoff=0.8) if df < 100 and word not in self.trusted else []
        return close[0] if close else (word if df else None)

    def _is_dish(self, words):
        """True if some recipe name contains all these (two or more) words, so none of them is a typo."""
        if len(words) < 2 or any(w not in self.vocab for w in words):
            return False
        return len(reduce(np.intersect1d, (self._recipes_with(w, "title") for w in words))) > 0

    def _named_exactly(self, name):
        con = sqlite3.connect(self.db_path)
        try:
            rows = con.execute("SELECT id FROM recipes WHERE title COLLATE NOCASE IN (?, ?)", (name, name + " recipe"))
            return [i for i, in rows]
        finally:
            con.close()

    def _meaning_score(self, words):
        """How close each recipe is to the wanted dish according to the neural network."""
        dish = sum(self.name_vectors[self.vocab[w]] for w in words)
        dish = dish / max(float(np.linalg.norm(dish)), 1e-6) / 127
        food = self.food_vectors
        return np.concatenate([food[i:i + 50_000].astype(np.float32) @ dish for i in range(0, len(food), 50_000)])

    def search(self, query, pantry=(), lacking=(), limit=8, diet="", minutes=None):
        text = re.sub(r"\bnon[ -]?veg(etarian)?\b", " ", query.lower())
        free_from = re.findall(r"\b(\w+)[ -]free\b", text)
        wanted_text, *rest = re.split(r"\bwithout\b", re.sub(r"\b\w+[ -]free\b", " ", text))
        diets = [g for w in tokens(wanted_text) for g in DIETS.get(w, [])]
        banned = ruled_out(DIET_FILTERS.get(diet, []))
        for part in rest:
            unwanted, *more = re.split(r"\b(?:but|with|using)\b", part, maxsplit=1)
            wanted_text += " " + " ".join(more)
            free_from += [w if w in GROUPS else self._fix_typo(w) or w for w in tokens(unwanted)]
        # Gluten hides in mixes and sauces, so only trust recipes that mention being gluten free.
        gluten_free = "gluten" in free_from
        if gluten_free:
            free_from = [w for w in free_from if w != "gluten"] + ["wheat", "vital", "seitan"]
        banned |= ruled_out(diets + [stem(w) for w in free_from])

        words, corrections, unknown = [], {}, []
        typed = list(dict.fromkeys(tokens(wanted_text)))
        for word in typed:
            known = word if self._is_dish(typed) else self._fix_typo(word)
            if known is None:
                unknown.append(word)
                continue
            if known != word:
                corrections[word] = known
            words.append(known)
        result = {"recipes": [], "corrections": corrections, "unknown": unknown, "excluded": sorted(banned - ruled_out(DIET_FILTERS.get(diet, [])))}
        if not words:
            return result

        weights = {w: float(self.idf[self.vocab[w]]) for w in dict.fromkeys(words)}
        query_norm = sum(v * v for v in weights.values()) ** 0.5
        title = np.zeros(len(self.title_norm), np.float32)
        cover = np.zeros_like(title)
        for word, weight in weights.items():
            title[self._recipes_with(word, "title")] += weight * weight / query_norm
            cover[self._recipes_with(word)] += weight / sum(weights.values())
        score = title / self.title_norm + cover + self._meaning_score(words)
        score[self._named_exactly(wanted_text.strip())] += 1  # keeps names like "Chicken 65", whose number is not a word
        if gluten_free:
            labelled = self._recipes_with("gluten")
            score[np.setdiff1d(np.arange(len(score)), labelled, assume_unique=True)] = 0
        self._apply_diet(score, banned, diet)

        top = np.argpartition(-score, 5000)[:5000]
        top = [int(i) for i in top[np.argsort(-score[top])] if score[i] > 0]
        result["recipes"] = self._pick(top, score, limit, banned, set(words), set(lacking), minutes)
        result["recipes"] = [structure(r, pantry, lacking) for r in result["recipes"]]
        return result

    @cached_property
    def _meatless(self):
        meatless = np.ones(len(self.word_count), bool)
        for word in MEATS & self.vocab.keys():
            meatless[self._recipes_with(word)] = False
        return meatless

    def _apply_diet(self, score, banned, diet):
        for word in banned & self.vocab.keys():
            score[self._recipes_with(word)] = 0
        if diet == "nonveg":
            score[self._meatless] = 0

    def recommend(self, pantry, lacking=(), limit=12, diet="", minutes=None):
        """Dishes that can be cooked from the pantry (a list of ingredient names), fewest missing ingredients first."""
        items = self.understand(pantry)
        words = np.zeros(len(self.word_count), np.float32)
        items_used = np.zeros_like(words)
        for item in set(items):
            found = self._recipes_using(item)
            words[found] += len(item)
            items_used[found] += 1 / len(set(items))
        score = words / (self.word_count + 2) + 0.5 * items_used
        banned = ruled_out(DIET_FILTERS.get(diet, []))
        self._apply_diet(score, banned, diet)
        size = 4000 if minutes else 1000  # a time limit throws many of them away again
        ids = [int(i) for i in np.argpartition(-score, size)[:size] if score[i] > 0]

        dishes = {}
        for row in self._rows(ids):
            if (minutes and cooking_minutes(row) > minutes) or not banned.isdisjoint(tokens(" ".join(row["steps"]))):
                continue
            recipe = structure(row, items, lacking)
            needed = [i for i in recipe["ingredients"] if not i["optional"] and not is_staple(i["text"])]
            have = sum(i["have"] for i in needed)
            if not have or len(needed) < 2 or clear_steps(row["steps"]) < 3:
                continue
            recipe["have_count"], recipe["need_count"] = have, len(needed)
            # Few missing ingredients is good, and so is using much of the pantry. The +1 favours real meals over trivial ones.
            rank = have / (len(needed) + 1) + 0.5 * items_used[row["id"]] - bool(recipe["missing_equipment"])
            name = self._dish_name(row["title"])
            if name not in dishes or rank > dishes[name][0]:
                dishes[name] = (rank, recipe)
        return [recipe for _, recipe in sorted(dishes.values(), key=lambda d: -d[0])[:limit]]

    def understand(self, pantry):
        """Pantry names as sets of identifying words, with typos fixed."""
        fixed = (" ".join(w if w in SAME else self._fix_typo(w) or w for w in tokens(name)) for name in pantry)
        return [item for item in map(core, fixed) if item]

    def _recipes_using(self, item):
        def containing(words):
            found = [self._recipes_with(w) for w in words if w in self.vocab]
            return reduce(np.union1d, found) if found else np.empty(0, np.int32)

        regional = [w for w, name in SAME.items() if set(name.split()) == item]
        spelled = reduce(np.intersect1d, (containing([w, *(s for s, name in SAME.items() if name == w)]) for w in item))
        return np.union1d(spelled, containing(regional)).astype(np.int64)

    def get(self, recipe_id):
        rows = self._rows([recipe_id])
        return rows[0] if rows else None

    @staticmethod
    def _dish_name(title):
        return frozenset(map(stem, re.findall(r"[a-z0-9]+", title.lower()))) - {"recipe", "a", "the", "and"}

    def _pick(self, ids, score, limit, banned, words, lacking, minutes=None):
        """One recipe per dish name: the most typical, fully explained version of it."""
        same_name = defaultdict(list)
        for i, title in self._titles(ids):
            same_name[self._dish_name(title)].append(i)
        # Hundreds of recipes can share one name, so compare only the best 40 of each of the best 40 names.
        shortlist = [i for versions in list(same_name.values())[:40] for i in versions[:40]]
        dishes = defaultdict(list)
        for r in self._rows(shortlist):
            if minutes and cooking_minutes(r) > minutes:
                continue
            if banned.isdisjoint(tokens(" ".join(r["steps"]))):  # steps can use things the ingredient list forgot
                dishes[self._dish_name(r["title"])].append(r)
        picked = []
        for name, versions in dishes.items():
            bags = [set(tokens(" ".join(r["ingredients"]))) for r in versions]
            common = Counter(w for bag in bags for w in bag)
            typical = [sum(common[w] for w in bag) / (len(bag) or 1) ** 0.5 * min(clear_steps(r["steps"]), 6)
                       * (clear_steps(r["steps"]) / len(r["steps"])) ** 2
                       for bag, r in zip(bags, versions)]
            impossible = [not lacking.isdisjoint(equipment(r["steps"])) for r in versions] if lacking else [False] * len(versions)
            choice = int(np.argmax([t * (0.001 if no else 1) for t, no in zip(typical, impossible)]))
            best = versions[choice]
            best["versions"] = len(same_name[name])
            picked.append((impossible[choice], -max(float(score[r["id"]]) for r in versions)
                           - 0.03 * np.log(best["versions"]) - 0.2 * (name == words), best))
        picked.sort(key=lambda p: p[:2])
        return [r for *_, r in picked[:limit]]

    def _titles(self, ids):
        """(id, title) pairs in the order of ids."""
        con = sqlite3.connect(self.db_path)
        try:
            found = dict(con.execute(f"SELECT id, title FROM recipes WHERE id IN ({','.join('?' * len(ids))})", ids))
            return [(i, found[i]) for i in ids]
        finally:
            con.close()

    def _rows(self, ids):
        con = sqlite3.connect(self.db_path)
        try:
            marks = ",".join("?" * len(ids))
            rows = con.execute(f"SELECT id, title, ingredients, steps, info FROM recipes WHERE id IN ({marks})", ids)
            return [{"id": i, "title": re.sub(r"\s*\(\s*in hindi\s*\)", "", t, flags=re.I), "ingredients": ing.split("\n"), "steps": s.split("\n"), "info": json.loads(info)}
                    for i, t, ing, s, info in rows]
        finally:
            con.close()
