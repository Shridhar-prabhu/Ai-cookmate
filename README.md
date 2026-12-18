# CookMate

| Page | What it does |
|---|---|
| **Home** | The pot scene, dishes that fit your pantry, and eight dishes for the next meal that change every day, all with photos |
| **Cook** | *Cook from ingredients* and *Cook from dish name* on one page, with a diet filter and a cooking time filter |
| **My pantry** | Everything you have. The shopping list has a "View pantry" button that leads here |
| **Meal planner** | Breakfast, lunch and dinner for seven days, by diet and by servings per meal |

| Feature | How it works | File |
|---|---|---|
| Diet filter | Rules out every recipe that names meat, fish, egg or dairy, in the ingredients or the steps | `chef.py` |
| Cooking time | Uses the stated time. Without one, adds up the times in the steps and 3 minutes for each other step ("about") | `recipe.py` |
| Dish photos | Every food and kind of dish in the recipe name must fit the photo. Otherwise the trained network finds the most similar dish, and the photo is marked "Similar dish". Meat is shown only if the recipe contains it. `make_photos.py` built the list from Wikimedia Commons | `photos.py`, `similar.py`, `photos.json` |
| Steps for beginners | "Before you start" lists the tools and what to cut. Each step has short sentences, its amounts, how to do it and how to see that it is done. The original wording is one click away | `steps.py` |
| Read aloud | The browser reads the current step, with a voice on your computer if there is one | `static/app.js` |
| Step timers | Each step offers the times it mentions, or one you type. Timers keep running on every page | `static/app.js` |
| Weekly planner | Picks from 5,000 recipes that say which meal they are for and how many they serve, so amounts can be scaled | `planner.py` |
| Shopping list | Adds what a recipe is missing. "Bought" moves it into the pantry | `kitchen.py` |
| Chatbot without a key | Answers from checked facts, the open recipe, your pantry and the recipe search. See below | `assistant.py`, `facts.txt` |
| Pantry persistence | Saved in `kitchen.db` (SQLite), so it survives restarts | `kitchen.py` |
| Equipment awareness | Finds the tools in the steps and moves dishes you cannot make down | `recipe.py` |
| Step tracking | Saves the current step, "Continue cooking" reopens it | `kitchen.py` |
| Structured data | Ingredients split into quantity, unit and name, recipes published as schema.org JSON-LD | `recipe.py` |

## Run it

Needs Python 3.11 or newer (tested with 3.11 and 3.14) and about 5 GB of free disk space.

```
pip install -r requirements.txt
python get_model.py       # downloads the trained model into model/ (about 2 GB, once)
python app.py             # open http://127.0.0.1:5000
python test_chef.py       # optional checks
python export_recipes.py  # optional: every dish name and the Indian recipes as text files
```

To build the model yourself instead of downloading it:

```
python download_data.py   # about 830 MB
python train.py           # builds model/ (about 2.1 GB, about 45 minutes; stop app.py first, then answer YES)
```

## The chatbot

It needs no key and sends nothing to the internet.

1. `facts.txt` holds about 100 checked facts: replacements, rescue tips, cooking times, storage, first aid. Add a line to teach it more.
2. For "how do I make ..." and "what can I cook ..." it uses CookMate's own trained recipe search.
3. If [Ollama](https://ollama.com) is installed with any chat model (tested with `qwen2.5:3b`), that model puts the answer into words.
   Without Ollama the facts are shown as they are.
4. Facts about safety (marked `!`) and recipe steps are always shown word for word, because a small model sometimes gets them wrong.

It is not Gemini: Google does not let anyone copy or train that model. To use the real one, copy `.env.example` to `.env` and put a key from
https://aistudio.google.com/apikey in it. Then your question, pantry, equipment and open recipe are sent to Google. Never share `.env`.

Your browser loads the two fonts from Google Fonts and the dish photos from Wikimedia Commons. Without internet the pages still work,
with other fonts and an empty plate instead of photos.

## The home page scene

Scrolling lifts the lid and moves the camera over the pot, and the pantry is what floats in it. `static/home.js` picks one of
48 pictures for each scroll position. `scene/render.html` drew them with a small path tracer; to change the scene, see `scene/render.py`
(it also needs `pip install pillow`).

## How it works

![Architecture of CookMate](CookMate-Architecture.png)

1. **Data**: [corbt/all-recipes](https://huggingface.co/datasets/corbt/all-recipes) (2.1M recipes) and
   [nf-analyst/indian_recipe](https://huggingface.co/datasets/nf-analyst/indian_recipe) (6.9k Indian recipes).
   `train.py` drops duplicates, untranslated and incomplete recipes, and those whose fractions were damaged
   in the source ("1/2 cup" stored as "12 cup").
2. **Model**: a two-tower neural network trained from scratch. One tower reads the dish name, the other the ingredients
   and steps and has two hidden layers, and contrastive learning puts matching pairs close together. Its score is added to word matching (TF-IDF).
3. **Answer**: the chef groups the best matches by dish and shows the most typical version of each. Recipes are real ones
   from the data. The model finds them; it does not invent new ones.

`CookMate-Dataset.pdf` is the technical documentation: architecture, ER diagram and every dataset file with its fields. `CookMate-Dataset-Details.pdf` has the
charts and 200 sample recipes. `CookMate-Model-Training.pdf` explains the layers, the training, the test results and the code.

After changing `photos.json`, run `python similar.py` (about a minute).

Neither dataset states a licence, so check the terms before using this for anything beyond coursework.
