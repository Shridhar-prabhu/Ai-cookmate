"""Structured recipes: splits ingredient lines into amount and name, finds the equipment, and matches a pantry."""
import re
import unicodedata
from fractions import Fraction
from functools import lru_cache

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

# Words that say nothing about which dish is wanted.
IGNORE = ENGLISH_STOP_WORDS | set(
    "recipe recipes cup teaspoon tablespoon tsp tbsp tbs ounce pound lbs pkg package gram kilogram can jar box "
    "chopped sliced diced minced grated peeled taste optional needed large small medium inch piece "
    "want make cook cooking eat prepare give show tell something dish food please how like love using got lets "
    "need know hungry craving tonight today".split()
)


@lru_cache(maxsize=200_000)
def stem(word):
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + ("ie" if word in ("brownies", "cookies", "smoothies", "pies") else "y")
    if re.search(r"(oes|ches|shes|sses|xes)$", word):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us")) and len(word) > 3:
        return word[:-1]
    return word


def tokens(text):
    text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return [stem(w) for w in re.findall(r"[a-z]{3,}", text) if w not in IGNORE and stem(w) not in IGNORE]


# ---- ingredients ----

NUMBER = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,-]\d+)?(?:/\d+)?\s*[½¼¾⅓⅔⅛]?|[½¼¾⅓⅔⅛])"
UNIT = (r"cups?|c|teaspoons?|tsps?|tablespoons?|tbsps?|tbs|t|ounces?|oz|pounds?|lbs?|grams?|gms?|g|kilograms?|kgs?|kg|ml|"
        r"millilit(?:er|re)s?|lit(?:er|re)s?|l|quarts?|qt|pints?|pt|gallons?|gal|pinch(?:es)?|dash(?:es)?|cans?|tins?|jars?|"
        r"packages?|pkgs?|packets?|box(?:es)?|cartons?|sticks?|sprigs?|bunch(?:es)?|handfuls?|slices?|inch(?:es)?|cloves?|stalks?")
AMOUNT = re.compile(rf"^[\s*-]*(?:about\s+)?(?P<quantity>{NUMBER}(?:\s*(?:-|to)\s*{NUMBER})?)?\s*(?:\([^)]*\)\s*)?"
                    rf"(?:(?:small|medium|large|heaping|heaped|level)\s+)*"
                    rf"(?:(?P<unit>{UNIT})\b\.?(?=\s+\S))?\s*(?:of\s+)?(?P<name>.*)$", re.I)
# Describes how an ingredient is cut or sold, not what it is.
PREPARED = set(map(stem, (
    "chopped sliced diced minced grated peeled fresh freshly finely coarsely roughly thinly thickly boneless skinless lean ground crushed shredded cubed melted softened "
    "cooked uncooked raw dried dry frozen thawed canned drained rinsed washed cut halved quartered beaten toasted roasted "
    "packed unsalted salted kosher sea plain pure good quality ripe whole bunch handful pinch dash stick sprig slice "
    "bite sized size long room temperature cold warm hot leaf leave fillet deseeded seeded pitted trimmed torn ball "
    "extra additional garnish greasing serving required desired purpose unbleached sifted little".split())))
WORTH_BUYING_BY = set("leaf leave dried whole ground extra purpose frozen canned unsalted".split())  # kept in the shopping name
SAME = {  # regional names for the same thing
    "brinjal": "eggplant", "aubergine": "eggplant", "baingan": "eggplant", "curd": "yogurt", "dahi": "yogurt",
    "yoghurt": "yogurt", "cilantro": "coriander", "dhania": "coriander", "prawn": "shrimp", "jeera": "cumin",
    "haldi": "turmeric", "chile": "chilli", "chili": "chilli", "mirch": "chilli", "besan": "gram flour",
    "capsicum": "bell pepper", "maida": "flour", "aloo": "potato", "adrak": "ginger", "bhindi": "okra", "palak": "spinach",
    "atta": "wheat flour", "scallion": "green onion", "garbanzo": "chickpea", "chole": "chickpea", "chana": "chickpea",
    "rajma": "kidney bean", "methi": "fenugreek", "sooji": "semolina", "suji": "semolina", "rava": "semolina",
}
# An extra one of these makes it a different ingredient: coconut milk is not milk, chicken broth is not chicken.
CHANGES = set(
    "broth stock bouillon flour paste sauce vinegar syrup extract soup oil milk butter cream cheese noodle crumb cracker chip "
    "mix dressing coconut almond peanut cashew soy condensed evaporated sour ice sweet bell gram rice corn potato tomato wine "
    "jam jelly pie cake liver bread spring starch sprout garlic onion salt chestnut cocoa baking curry soda chicken beef "
    "pork fish egg lemon lime bean gelatin pudding".split())
GROUND_SPICES = set("turmeric cumin cinnamon cardamom clove nutmeg masala garam mustard paprika cayenne fenugreek asafoetida".split())
COOKING_OILS = set("olive vegetable sunflower canola corn groundnut refined virgin".split())
STAPLES = (frozenset({"water"}), frozenset({"salt"}))


@lru_cache(maxsize=100_000)
def core(text):
    """The words that identify an ingredient, with regional names unified."""
    words = {part for w in tokens(text) if w not in PREPARED for part in SAME.get(w, w).split()}
    return frozenset(words - COOKING_OILS if "oil" in words else words)


def same_food(a, b):
    if not a or not (a <= b or b <= a):
        return False
    extra = a ^ b
    return not extra & CHANGES and ("powder" not in extra or bool(a & b & GROUND_SPICES))


@lru_cache(maxsize=100_000)
def _choices(line):
    """'butter or oil, and salt' -> every part is needed, any choice within a part will do."""
    line = line.lower()
    inside = " or ".join(re.findall(r"\(([^)]*)\)", line))
    line = re.split(r",| - ", re.sub(r"\([^)]*\)", " ", line))[0]
    parts = [[c for c in map(core, re.split(r"\bor\b", part)) if c] for part in re.split(r"\band\b|&", line)]
    parts = [p for p in parts if p]
    if len(parts) == 1:
        parts[0] += [c for c in map(core, re.split(r"\bor\b|/", inside)) if c]
    return parts


def in_pantry(line, pantry):
    """pantry is a list of core() sets."""
    return all(any(same_food(choice, item) for choice in part for item in (*pantry, *STAPLES)) for part in _choices(line))


@lru_cache(maxsize=100_000)
def _parse(line):
    match = AMOUNT.match(line)
    name = re.split(r",| - ", re.sub(r"\([^)]*\)", " ", match["name"]))[0]
    name = re.sub(r"\b(to taste|as required|as needed|optional)\b", " ", name, flags=re.I)
    name = " ".join(w for w in name.split() if stem(re.sub(r"\W", "", w.lower())) not in PREPARED - WORTH_BUYING_BY) or match["name"]
    return (match["quantity"] or "").strip(), match["unit"] or "", " ".join(name.split()).strip(" .*:").lower()


def is_staple(line):
    return in_pantry(line, [])


# ---- equipment ----

EQUIPMENT = {
    "stovetop": r"\b(saut[eé]\w*|fry|fried|simmer\w*|boil\w*|skillet|saucepan|frying pan|kadh?ai|tawa|wok|stove|burner|"
                r"(low|medium|high) (heat|flame))\b",
    "oven": r"\b(ovens?|bake[ds]?|broil\w*|baking(?! (powder|soda|dish|pan|sheet|tray)))\b",
    "microwave": r"\bmicrowav\w*",
    "blender or mixer grinder": r"\b(blenders?|food processor|mixer[- ]grinder|grinder|grind|pur[eé]e)\b",
    "electric mixer": r"\b(electric mixer|hand mixer|stand mixer|mixer on|with (a |an )?mixer|electric beaters?)\b",
    "pressure cooker": r"\b(pressure[- ]cook\w*|whistles?|instant pot)\b",
    "slow cooker": r"\b(slow[- ]cooker|crock[- ]?pot)\b",
    "air fryer": r"\bair[- ]?fr(y|ier|yer)\w*",
    "grill or tandoor": r"\b(grill\w*|barbecue|charcoal|tandoor)\b",
    "steamer": r"\b(steamer|idli (stand|plate|mou?ld)s?)\b",
}
_EQUIPMENT = {name: re.compile(pattern) for name, pattern in EQUIPMENT.items()}
_NOT_OVENS = re.compile(r"\b(dutch oven|microwave oven|oven[- ]?proof)\b")


def equipment(steps):
    text = " ".join(steps).lower()
    text = _NOT_OVENS.sub(lambda m: "microwave" if "micro" in m[0] else "pot", text)
    text = re.sub(r"\bair[- ]?fr(y|ied)\b", "air fryer", text)
    # "375 degrees for 30 minutes" means an oven, unless it is the temperature of frying oil or sugar.
    if re.search(r"\b[2-5]\d\d\s?(°|º|degrees|f\b)", text) and not re.search(r"\b(fry|fryer|thermometer|syrup)\b", text):
        text += " oven"
    return [name for name, pattern in _EQUIPMENT.items() if pattern.search(text)]


# ---- time ----

_TIME = r"(\d+\s+1/2|\d+(?:\.\d+)?|half an|an|one|two|three|five|ten)"
DURATION = re.compile(rf"\b{_TIME}(?:\s*(?:-|–|to|or)\s*{_TIME})?\s*-?\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?)\b", re.I)
_SPOKEN = {"half an": .5, "an": 1, "one": 1, "two": 2, "three": 3, "five": 5, "ten": 10}


def durations(step):
    """Every cooking time in a step as (shortest, longest) seconds: "bake 30 to 35 minutes" -> [(1800, 2100)]."""
    def value(text):
        text = text.lower()
        return _SPOKEN.get(text) or sum(map(float, map(Fraction, text.split())))

    found = []
    for low, high, unit in DURATION.findall(step):
        size = {"s": 1, "m": 60, "h": 3600}[unit[0].lower()]
        found.append((round(value(low) * size), round(value(high or low) * size)))
    return [f for f in found if 0 < f[0] <= 24 * 3600]


def cooking_minutes(row):
    """The stated time, or an estimate: the times in the steps, and 3 minutes for every step without one."""
    if row["info"].get("minutes"):
        return row["info"]["minutes"]
    seconds = sum(max((high for _, high in durations(s)), default=180) for s in row["steps"])
    return max(5, round(seconds / 300) * 5)


# ---- servings ----

def _scale(quantity, factor):
    """"1 1/2" times 2 -> "3", "2-3" times 2 -> "4-6"."""
    def scaled(part):
        for sign, plain in zip("½¼¾⅓⅔⅛", ("1/2", "1/4", "3/4", "1/3", "2/3", "1/8")):
            part = part.replace(sign, " " + plain)
        amount = sum(map(Fraction, part.split())) * factor
        if amount >= 10:
            return str(round(amount))
        # Measuring cups and spoons come in quarters and thirds.
        amount = min((Fraction(round(amount * n), n) for n in (1, 2, 3, 4, 8)), key=lambda f: (abs(f - amount) > amount / 20, f.denominator))
        whole, rest = divmod(amount, 1)
        return " ".join(str(n) for n in (whole, rest) if n) or "1/8"

    quantity = re.sub(r"(\d)-(\d+/\d+)", r"\1 \2", quantity)  # "1-1/2" means one and a half
    return "-".join(scaled(part) for part in re.split(r"\s*-\s*|\s*\bto\b\s*", quantity))


def serve(recipe, servings):
    """The structured recipe with its amounts changed for this many people, when the recipe says how many it serves."""
    base = recipe["info"].get("servings")
    if not base or servings == base:
        return recipe
    ingredients = []
    for i in recipe["ingredients"]:
        try:
            quantity = _scale(i["quantity"], Fraction(servings, base)) if i["quantity"] else ""
        except (ValueError, ZeroDivisionError):  # an amount like "1/0" stays as it was written
            quantity = i["quantity"]
        ingredients.append({**i, "quantity": quantity, "text": i["text"].replace(i["quantity"], quantity, 1)})
    return {**recipe, "ingredients": ingredients, "info": {**recipe["info"], "servings": servings}}


# ---- the whole recipe ----

def structure(row, pantry=(), lacking=()):
    """A database row as structured data, marked with what this kitchen has."""
    ingredients = []
    for line in row["ingredients"]:
        quantity, unit, name = _parse(line)
        ingredients.append({"text": line, "quantity": quantity, "unit": unit, "name": name,
                            "optional": "optional" in line.lower() or line.endswith(":"), "have": in_pantry(line, pantry)})
    tools = equipment(row["steps"])
    return {**row, "ingredients": ingredients, "minutes": cooking_minutes(row), "equipment": tools, "missing_equipment": [t for t in tools if t in lacking]}


def to_schema_org(recipe):
    """The public standard for recipe data, https://schema.org/Recipe."""
    info = recipe["info"]
    data = {"@context": "https://schema.org", "@type": "Recipe", "name": recipe["title"],
            "recipeIngredient": [i["text"] for i in recipe["ingredients"]],
            "recipeInstructions": [{"@type": "HowToStep", "position": n, "text": s} for n, s in enumerate(recipe["steps"], 1)],
            "tool": recipe["equipment"], "recipeCuisine": info.get("cuisine"), "recipeCategory": info.get("course"),
            "recipeYield": str(info["servings"]) if info.get("servings") else None,
            "totalTime": f"PT{recipe['minutes']}M", "image": (recipe.get("photo") or {}).get("image"), "url": info.get("url")}
    return {k: v for k, v in data.items() if v}
