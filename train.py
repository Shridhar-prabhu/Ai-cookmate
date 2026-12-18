"""Step 2: clean every recipe in data/ and train the chef model into model/."""
import json
import math
import re
import sqlite3
from glob import glob

import numpy as np
import polars as pl
import torch
import torch.nn.functional as F
from sklearn.feature_extraction.text import CountVectorizer

from chef import MODEL, tokens

# Part of the source data lost its fraction slashes ("1/2 cup" became "12 cup"). A wrong amount ruins
# a dish and cannot be repaired with certainty, so recipes that look damaged are left out.
N = r"(?:12|13|14|15|16|18|23|34|38|58|78)"
DAMAGED = (
    rf"(?i)\b\d+ {N} (?:cup|teaspoon|tablespoon|tsp|tbsp|lb|pound|pint|quart|ounce|hour|inch)s?\b"
    rf"|\b{N} (?:cup|teaspoon|tablespoon|tsp|tbsp|lb|pound|pint|quart|ounce)\b[^.]"
    rf"|- {N} (?:(?:small|medium|large|red|green|sweet) )*(?:onion|lemon|lime|pepper|cucumber|apple|orange|avocado)\b"
)


def world_recipes():
    for path in sorted(glob("data/world/data/*.parquet")):
        good = pl.read_parquet(path).filter(~pl.col("input").str.contains(DAMAGED))["input"]
        for text in good:
            title, rest = text.split("\n\nIngredients:\n- ", 1)
            ingredients, steps = rest.rsplit("\n\nDirections:\n- ", 1)
            yield title.strip(), ingredients.split("\n- "), steps.split("\n- "), {}


def indian_recipes():
    data = pl.read_csv("data/indian/IndianFoodDatasetCSV.csv").drop_nulls("TranslatedIngredients")
    for r in data.iter_rows(named=True):
        title, text = r["TranslatedRecipeName"], r["TranslatedInstructions"]
        if re.search(r"[ऀ-ॿ]", title + text + r["TranslatedIngredients"]):
            continue  # never translated to English
        steps = re.split(r"\n+|(?<=[a-z)][.!])\s*(?=[A-Z])", text.replace("\xa0", " "))
        info = {"cuisine": r["Cuisine"], "course": r["Course"], "diet": r["Diet"].replace("Vegeterian", "Vegetarian"),
                "minutes": r["TotalTimeInMins"], "servings": r["Servings"], "url": r["URL"]}
        yield (re.sub(r"\s*Recipe\b", "", title).strip(), re.split(r",(?=\s*\d)|,(?=[A-Z])", r["TranslatedIngredients"]),
               steps, info)


def save_recipes(con):
    con.execute("CREATE TABLE recipes (id INTEGER PRIMARY KEY, title TEXT, ingredients TEXT, steps TEXT, info TEXT)")
    seen, count = set(), 0
    for source in (indian_recipes(), world_recipes()):
        for title, ingredients, steps, info in source:
            ingredients = [i.strip() for i in ingredients if i.strip()]
            steps = [s.strip() for s in steps if len(s.strip()) > 3]
            key = hash((title.lower(), " ".join(steps).lower()))
            if len(ingredients) < 2 or len(steps) < 2 or not tokens(title) or key in seen:
                continue
            seen.add(key)
            con.execute("INSERT INTO recipes VALUES (?,?,?,?,?)",
                        (count, title, "\n".join(ingredients), "\n".join(steps), json.dumps(info)))
            count += 1
    con.execute("CREATE INDEX by_title ON recipes (title COLLATE NOCASE)")
    con.commit()
    return count


def save_postings(name, matrix):
    by_word = matrix.tocsc()
    by_word.sort_indices()
    np.save(MODEL / f"{name}_ptr.npy", by_word.indptr)
    np.save(MODEL / f"{name}_idx.npy", by_word.indices.astype(np.int32))


class RecipeTower(torch.nn.Module):
    """The ingredients and steps of a recipe become one point: a word table for each, then two hidden layers."""
    def __init__(self, words, size, hidden):
        super().__init__()
        self.ingredients = torch.nn.EmbeddingBag(words, size, mode="sum")
        self.steps = torch.nn.EmbeddingBag(words, size, mode="sum")
        self.layers = torch.nn.ModuleList(torch.nn.Sequential(
            torch.nn.LayerNorm(size), torch.nn.Linear(size, hidden), torch.nn.ReLU(), torch.nn.Linear(hidden, size)) for _ in range(2))
        for layer in self.layers:  # each hidden layer starts by changing nothing
            torch.nn.init.zeros_(layer[3].weight)
            torch.nn.init.zeros_(layer[3].bias)

    def forward(self, ingredients, steps, count):
        point = (self.ingredients(*ingredients) + self.steps(*steps)) / count.sqrt()[:, None]
        for layer in self.layers:
            point = point + layer(point)
        return F.normalize(point)


def words_of(matrix, rows, drop=0.0):
    """The word numbers of these recipes, where each recipe starts, and how many words it has. `drop` leaves out words at random."""
    part = matrix[rows]
    words, starts = part.indices.astype(np.int64), part.indptr.astype(np.int64)
    if drop:
        keep = np.random.random(len(words)) >= drop
        words, starts = words[keep], np.concatenate([[0], np.cumsum(keep)])[starts]
    return (torch.from_numpy(words), torch.from_numpy(starts[:-1])), torch.from_numpy(np.diff(starts).astype(np.float32))


def train_network(T, I, S, epochs=5, size=256, hidden=1024, batch=4096, held_out=10_000):
    """Two-tower neural network: a dish name must land next to the ingredients and steps that make it."""
    torch.manual_seed(0)
    np.random.seed(0)
    order = torch.randperm(T.shape[0]).numpy()
    test, check, train = order[:held_out], order[held_out:2 * held_out], order[2 * held_out:]
    name_tower = torch.nn.EmbeddingBag(T.shape[1], size, mode="sum")
    food_tower = RecipeTower(T.shape[1], size, hidden)
    for table in (name_tower, food_tower.ingredients, food_tower.steps):
        torch.nn.init.normal_(table.weight, std=0.02)
    scale = torch.nn.Parameter(torch.tensor(3.0))

    def encode_names(rows):
        return F.normalize(name_tower(*words_of(T, rows)[0]))

    def encode_recipes(rows, drop=0.0):
        (ingredients, a), (steps, b) = words_of(I, rows, drop), words_of(S, rows, drop)
        return food_tower(ingredients, steps, (a + b).clamp(min=1))

    def recall(rows):
        with torch.no_grad():
            similar = encode_names(rows) @ encode_recipes(rows).T
            rank = (similar > similar.diagonal()[:, None]).sum(1)
        return {f"top {k}": f"{(rank < k).float().mean().item():.1%}" for k in (1, 10, 100)}

    print(f"before training, right recipe out of {held_out:,} unseen ones:", recall(test), flush=True)
    # Two recipes with the same name are not wrong answers for each other, so every name gets a number to compare.
    same_name = torch.from_numpy(T @ np.random.random(T.shape[1]))
    optimizer = torch.optim.Adam([*name_tower.parameters(), *food_tower.parameters(), scale], lr=3e-3)
    steps = len(train) // batch
    # The learning rate rises for 200 steps, then falls to 0 along a cosine curve.
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda step: min(1, (step + 1) / 200) * (1 + math.cos(math.pi * step / (epochs * steps))) / 2)
    for epoch in range(epochs):
        np.random.shuffle(train)
        total = 0.0
        for i in range(steps):
            rows = train[i * batch:(i + 1) * batch]
            logits = encode_names(rows) @ encode_recipes(rows, drop=0.15).T * scale.exp().clamp(max=100)
            name = same_name[rows]
            logits = logits.masked_fill((name[:, None] == name[None]).fill_diagonal_(False), -1e4)
            target = torch.arange(batch)
            loss = (F.cross_entropy(logits, target) + F.cross_entropy(logits.T, target)) / 2
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            schedule.step()
            total += loss.item()
        print(f"epoch {epoch + 1}: loss {total / steps:.3f}", recall(check), flush=True)
    print("final test:", recall(test), flush=True)

    names = name_tower.weight.detach().numpy().copy()
    names[T.getnnz(axis=0) == 0] = 0  # never seen in a dish name, so never trained
    np.save(MODEL / "name_vectors.npy", names)
    with torch.no_grad():
        food = [(encode_recipes(slice(i, i + 20_000)).numpy() * 127).round().astype(np.int8)
                for i in range(0, T.shape[0], 20_000)]
    np.save(MODEL / "food_vectors.npy", np.vstack(food))


def main():
    MODEL.mkdir(exist_ok=True)
    db = MODEL / "recipes.db"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    n = save_recipes(con)
    print(f"{n:,} clean recipes saved", flush=True)

    vectorizer = CountVectorizer(analyzer=tokens, binary=True, dtype=np.float32)
    X = vectorizer.fit_transform(f"{t} {i}" for t, i in con.execute("SELECT title, ingredients FROM recipes ORDER BY id"))
    words = vectorizer.get_feature_names_out()
    # The Indian dataset is hand-edited, so its dish names are real words however rare they are.
    trusted = {w for t, in con.execute("SELECT title FROM recipes WHERE info != '{}'") for w in tokens(t)}
    keep = np.flatnonzero((X.getnnz(axis=0) >= 3) | np.isin(words, list(trusted)))
    X, words = X[:, keep], words[keep]
    vocab = {w: i for i, w in enumerate(words)}
    (MODEL / "vocab.json").write_text(json.dumps(vocab))
    (MODEL / "trusted.json").write_text(json.dumps(sorted(trusted)))
    titles = CountVectorizer(analyzer=tokens, binary=True, vocabulary=vocab, dtype=np.float32)
    T = titles.transform(t for t, in con.execute("SELECT title FROM recipes ORDER BY id"))
    print(f"{len(words):,} words learned", flush=True)

    df = np.bincount(X.indices, minlength=len(words))
    idf = np.log((1 + n) / (1 + df)) + 1
    np.save(MODEL / "df.npy", df)
    np.save(MODEL / "idf.npy", idf.astype(np.float32))
    np.save(MODEL / "title_norm.npy", np.maximum(np.sqrt(T @ (idf ** 2)), 1).astype(np.float32))
    save_postings("title", T)
    save_postings("all", X)
    del X
    content = CountVectorizer(analyzer=tokens, binary=True, vocabulary=vocab, dtype=np.int8)
    I, S = (content.transform(text for text, in con.execute(f"SELECT {part} FROM recipes ORDER BY id")) for part in ("ingredients", "steps"))
    con.close()
    train_network(T, I, S)
    import similar  # needs the finished model
    similar.build()
    print(f"Model ready in {MODEL}")


if __name__ == "__main__":
    if input("This deletes the recipe database and trains again, about 45 minutes. Type YES to continue: ") != "YES":
        raise SystemExit("Stopped. Nothing was changed.")
    main()
