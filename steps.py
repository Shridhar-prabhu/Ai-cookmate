"""Cooking steps for people who have never cooked: what to prepare, short sentences, the amounts next to each step,
and how to do it and how to see that it is done."""
import re

from recipe import core, durations, stem, tokens

# Openings that say nothing: "To begin making the Palak Paneer Recipe, we will first ..."
OPENING = re.compile(r"^(?:to (?:begin|start|get started|prepare|make)\b[^.]{0,140}\brecipe\b(?! for)[ ,-]*|to (?:begin|start)(?: (?:making|preparing|with|cooking)\b[^,.]{0,120})?,\s*)"
                     r"(?:first(?:ly)?,?\s*)?(?=\S)", re.I)
WE = re.compile(r"(^|[.,;]\s+|\band )(?:(?:then|next|now|first),? )?(?:we|you|i)(?:'ll| will| need to| have to| must)(?: also)?(?: (?:now|first|then|next|just))*"
                r"(?: (?:proceed|start|begin) to)? (?=[a-z])(?!be |have |see |notice |find |get |know |need |want |hear |not )", re.I)
# "Serve the Palak Paneer Recipe along with phulka" says only what goes well with it.
SERVE = re.compile(r"^serve (?:the |this |your )?.{0,110}?\b(?:recipe )?(?:along with|along side|alongside|with) ", re.I)

# Kitchen words that have an everyday word with the same meaning.
PLAIN = [(re.compile(rf"\b(?:{old})(?!\w)", re.I), new) for old, new in [
    (r"bring ((?:[\w-]+ ){1,6}?)to (?:a|the) (?:rolling |full |gentle |brisk )?boil", r"heat \1until it boils"),
    (r"bring to (?:a|the) (?:rolling |full |gentle |brisk )?boil", "heat until it boils"),
    (r"(?:allow|let) (?:it|them|this) (?:to )?come to a boil", "heat it until it boils"),
    (r"saut[eé\ufffd](?=\W|$)", "gently fry"), (r"saut[eé]?ing", "gently frying"), (r"saut[eé]+d", "gently fried"),
    (r"pre-?heat (?:the |your |an )?oven", "heat the oven"), (r"pre-?heated oven", "hot oven"), (r"pre-?heat", "heat"),
    (r"combine", "mix"), (r"combining", "mixing"), (r"(?:well |just )?combined", "mixed"), (r"incorporated", "mixed in"), (r"incorporate", "mix in"),
    (r"fold in", "gently mix in"), (r"gently fold", "gently mix"), (r"set aside", "keep aside"), (r"reserve", "keep"), (r"discard", "throw away"),
    (r"transfer", "move"), (r"immediately", "right away"), (r"occasionally", "now and then"), (r"frequently", "often"), (r"constantly", "all the time"),
    (r"continuously", "all the time"), (r"thoroughly", "well"), (r"approximately", "about"), (r"additional", "more"), (r"remaining", "rest of the"),
    (r"the rest of the", "the rest of the"), (r"desired consistency", "thickness you like"), (r"consistency", "thickness"), (r"resembles", "looks like"),
    (r"translucent", "soft and see-through"), (r"al dente", "cooked but still a little firm"), (r"bite[- ]sized", "small"), (r"utensils?", "tools"),
    (r"reduce (?:the )?(?:heat|flame)", "lower the heat"), (r"garnish", "top"), (r"garnished", "topped"), (r"medium flame", "medium heat"), (r"low flame", "low heat"),
    (r"high flame", "high heat"), (r"sim the (?:flame|gas|stove)", "lower the heat"), (r"switch off (?:the )?(?:flame|gas|stove|heat)", "turn off the heat"),
    (r"(?:finely )?mince ((?:the |all )?[a-z]+)(?=[,.]| and|$)", r"chop \1 very small"), (r"(?:finely )?dice ((?:the |all )?[a-z]+)(?=[,.]| and|$)", r"cut \1 into small cubes"),
    (r"julienne ((?:the |all )?[a-z]+)(?=[,.]| and|$)", r"cut \1 into thin sticks"),
    (r"kadh?ai(?: ?\(wok\))?(?: ?/ ?(?:stir fry |frying )?pan| ?/ ?wok)?", "deep pan"), (r"heavy[- ]bottomed", "heavy"), (r"tawa", "flat pan"), (r"skillet", "frying pan"),
    (r"vessel", "pot"), (r"refrigerate ((?:the |this |it|them)(?:[a-z]+ ){0,3}?)(for|until|till|overnight)", r"put \1 in the fridge \2"), (r"refrigerate", "put in the fridge"), (r"refrigerator", "fridge"), (r"accompan(?:y|ied) (?:it )?(?:by|with)", "served with"),
    (r"w/o", "without"), (r"gently fry well", "fry well"),
]] + [(re.compile(rf"\b(?:{short})(?:\.(?=\s*[a-z(,])|(?!\w))"), word) for short, word in [  # a full stop stays when a new sentence follows
    ("[Tt]bsps?|[Tt]bs", "tablespoons"), ("[Tt]sps?", "teaspoons"), ("[Mm]ins?", "minutes"), ("[Hh]rs?", "hours"), ("lbs?", "pounds"), ("oz", "ounces"),
    ("[Aa]pprox", "about"), ("temp", "temperature")]]
ONE = re.compile(r"(?<![\d.-])(?<!\d )\b(1|a|an|one|half a|another) (tablespoon|teaspoon|minute|hour|pound|ounce)s\b", re.I)
# What a person who has never cooked needs to know. Each is shown once, in the first step that needs it, most important first.
GLOSSARY = [(re.compile(rf"\b(?:{words})\b", re.I), meaning) for words, meaning in [
    ("deep[- ]?fry(?:ing)?|deep[- ]fried|(?:oil|fat) for (?:deep[- ])?frying|hot oil", "Hot oil: never leave it alone and never put water on it. Dry the food first, and slide it in gently from the side, away from you."),
    ("(?:release|let out|open)[^.]{0,25}(?:pressure|cooker|lid)|pressure[^.]{0,25}releas", "Letting the pressure out: turn the heat off and wait about 10 minutes. If the recipe says at once, lift the weight a little with a long spoon, with your face and hands away from the steam. Open the lid only when no more steam comes out and it turns easily."),
    ("pressure cook(?:er|ed|ing)?|whistles?", "Pressure cooker: fill it at most two thirds. Close the lid and put the weight on. One whistle is one burst of steam. Open the lid only when all the pressure is gone."),
    ("(?:hot|heat the) oven|bak(?:e|ed|ing) (?!powder|soda|dish|sheet|pan|tray)", "Oven: switch it on 10 to 15 minutes before you need it. Use thick gloves, the tray and the door are very hot."),
    ("(?:add|put|place|fry|cook|brown|mix|cut|coat|marinate)[^.]{0,40}\\b(?:chicken|mutton|lamb|beef|pork|fish|prawns?|shrimps?|meat)(?! (?:stock|broth|powder|masala|soup|cubes?))",
     "Raw meat or fish: wash your hands, the knife and the board with soap after touching it. It is cooked when the thickest piece is no longer pink or glassy inside."),
    ("(?:heat|warm|pour|add) [^.]{0,30}\\b(?:oil|ghee)\\b|oil (?:is|gets|becomes) hot", "Is the oil hot? Drop in one cumin seed or a tiny piece of onion. If small bubbles form around it at once, it is ready. If it smokes, turn the heat off."),
    ("medium(?:[- ](?:high|low))? heat", "Medium heat: turn the knob about halfway. The food should sizzle softly."), ("low heat|lower the heat", "Low heat: the smallest flame that stays on."),
    ("(?<!medium[- ])high heat", "High heat: a big flame. Stay at the stove and keep stirring, it burns quickly."),
    ("(?:onions?|shallots?)[^.]{0,60}(?:soft|see-through|golden|brown|pink)", "Onions: soft and see-through takes about 5 minutes on medium heat, golden brown about 8 to 10. Stir every minute."),
    ("golden(?: brown)?", "Golden brown: the colour of honey or toast. If it turns dark brown, lower the heat at once."),
    ("salt[^.]{0,30}to taste|salt (?:as required|as needed)|season|check (?:for )?(?:the )?(?:salt|seasoning)", "Salt to taste: start with a small pinch, stir, and taste a little from a clean spoon. You can add more, but you cannot take it out."),
    ("splutter(?:ing)?|crackle|pop", "Crackle: the seeds jump and make a popping sound. It takes a few seconds. Stand back a little."),
    ("oil (?:separates|leaves|starts to separate|floats)|leaves? the sides?", "Done when: small drops of oil show at the edge of the pan. Then the spices are cooked."),
    ("simmer(?:ing|ed|s)?", "Simmer: cook on low heat, with only small bubbles."), ("boils?|boiling", "Boiling: big bubbles come up all the time. Keep your face and arms away from the steam."),
    ("gently fry|stir[- ]fry|fry", "Fry: keep the food moving with a flat spoon so that it does not stick or burn."),
    ("raw smell", "Raw smell: spices and garlic smell sharp at first. After 1 to 2 minutes of frying the smell becomes mild and pleasant."),
    ("temper(?:ing|ed)?|tadka|seasoning pan", "Tempering (tadka): fry whole spices in hot oil for a few seconds, then pour it over the dish."),
    ("drain[^.]{0,25}(?:fat|grease)", "Draining fat: let it cool a little, then spoon it into an old jar. Never pour it into the sink, it blocks the pipe."),
    ("(?:drain(?:ed)?|strain(?:ed)?)(?![^.]{0,30}(?:fat|grease|oil|towel|paper))", "Drain: put a sieve in the sink and pour slowly, away from you. The steam is hot."),
    ("blend(?:er)?|grind(?:er)?|pur[eé]e(?:d)?|food processor", "Blending: let hot food cool first, because it can burst out of a closed blender. Hold the lid down."),
    ("marinat(?:e|ed|ing)|marinade", "Marinate: cover the food with the spice mix and leave it so that it takes in the taste. Keep meat and fish in the fridge meanwhile."),
    ("soak(?:ed|ing)?", "Soak: cover it with plenty of water and leave it. It swells, so use a big bowl."),
    ("(?:wash|rinse)[^.]{0,30}(?:rice|dal|lentils?)", "Washing rice or dal: cover with water, stir with your hand, pour the cloudy water off. Do it 3 times."),
    ("knead(?:ing|ed)?", "Knead: press and fold the dough with your hands for 5 to 10 minutes until it is smooth. If it sticks, add a little flour. If it cracks, add a little water."),
    ("roll out|roll [^.]{0,40}(?:dough|circles?|discs?|thin|rotis?|puris?|parathas?)", "Rolling: put a little flour on the table and the pin. Roll from the middle to the edge, and turn the dough often."),
    ("greased?", "Grease: rub a little butter or oil all over the inside so that nothing sticks."),
    ("beat(?:en|ing)?|whisk(?:ing|ed)?", "Beat or whisk: stir fast in circles with a whisk or a fork until it is smooth."),
    ("tender|cooked through", "Tender: a fork goes in easily."), ("thickens?|thickened|(?:until|till|becomes?|gets?|turns?)[^.]{0,20} thick(?:er)?", "Thick enough: the sauce stays on the back of a spoon instead of running off like water."),
    ("toothpick|tooth pick|(?:knife|skewer)[^.]{0,40}clean", "Is the cake done? Push a toothpick into the middle. If it comes out clean, it is done. If wet batter sticks to it, bake 5 minutes more."),
    ("gently mix in", "Gently mix in: turn the mixture over slowly with a big spoon. Do not beat it, or the air goes out."),
    ("top(?:ped)? with|sprinkle", "Sprinkle: take a little between your fingers and let it fall evenly from above."),
    ("blanch(?:ed|ing)?", "Blanch: put in boiling water for a minute or two, then in cold water."), ("roux", "Roux: flour cooked in butter, used to make a sauce thick."),
    ("deglaze", "Deglaze: pour a little liquid into the hot pan and scrape up the brown bits."), ("broil(?:ed|ing)?", "Broil: cook under the top heat of the oven (the grill)."),
    ("poach(?:ed|ing)?", "Poach: cook gently in liquid that is hot but not boiling."), ("drizzle", "Drizzle: pour slowly in a thin line."), ("baste", "Baste: spoon the hot juices over the food."),
    ("steamer|steam (?:the|it|them|for|in|until)|steaming (?!hot)", "Steam: cook over boiling water, without the food touching the water. Lift the lid away from your face."),
    ("cream (?:the )?(?:butter|margarine|shortening)|cream together", "Cream: beat soft butter and sugar until light and fluffy, 3 to 5 minutes."),
    ("stiff peaks?", "Stiff peaks: the foam stands up when you lift the whisk."), ("soft peaks?", "Soft peaks: the tip bends over when you lift the whisk."),
    ("double boiler", "Double boiler: a bowl set over a pot of hot water, so the food heats gently."), ("dice", "Dice: cut into small cubes."), ("mince", "Mince: chop very small."),
    ("julienne", "Julienne: cut into thin sticks like matches."), ("zest", "Zest: only the coloured outside of the peel, finely grated."), ("parboil(?:ed)?", "Parboil: boil only until half cooked."),
]]
TOOLS = [(re.compile(rf"\b(?:{words})", re.I), tool) for words, tool in [
    ("pressure cook|whistle", "pressure cooker"), ("oven|bake\\b|baking (?:sheet|tray|dish|pan|tin)|broil", "oven and a baking tray or tin"), ("microwave", "microwave"),
    ("deep pan|wok|frying pan|skillet|kadh?ai|fry|sear\\b|pan\\b", "wide pan"), ("boil|simmer|pot\\b|saucepan|soup", "pot with a lid"), ("flat pan|tawa|griddle", "flat pan (tawa)"),
    ("blend|grind|mixer|pur[eé]e|food processor", "blender or mixer"), ("bowl|marinat|batter|dough|whisk|mix\\b", "big bowl"), ("whisk|beat\\b", "whisk or fork"),
    ("roll out|roll [^.]{0,40}(?:dough|circles?|discs?|thin|rotis?|puris?|parathas?)", "rolling pin"), ("drain|strain|sieve|colander|sift", "sieve"), ("grate|zest", "grater"), ("steamer|steam (?:the|it|them|for|in)", "steamer"),
    ("grill|barbecue|skewer", "grill or grill pan"), ("idli", "idli stand")]]
CUTS = [(re.compile(words, re.I), how) for words, how in [
    (r"fine(?:ly)? (?:chop|mince|dice)|minced|chopped fine", "cut into tiny pieces, about as big as a grain of rice"), (r"rough(?:ly)? chop|coarse(?:ly)? chop", "cut into big pieces, the shape does not matter"),
    (r"thin(?:ly)? slice|sliced thin|julienne", "cut into thin strips"), (r"slice", "cut into flat pieces, about 5 mm thick"), (r"cubed?\b|diced|bite[- ]size", "cut into small cubes, about 2 cm"),
    (r"chop", "cut into small pieces, about 1 cm"), (r"grate|shred", "rub on the grater"), (r"crush", "press flat with the side of the knife or in a mortar"), (r"slit", "cut open along the length, but not all the way through"),
    (r"peel", "take the skin off"), (r"pur[eé]e", "blend until smooth"), (r"beaten", "break into a cup and stir with a fork"), (r"soften|room temperature", "take out of the fridge 30 minutes before"),
    (r"melted", "warm gently in a small pan until liquid"), (r"soak", "put in plenty of water"), (r"rinse", "pour into a sieve and rinse with water"), (r"drain", "pour into a sieve so that the liquid runs off"), (r"boiled|cooked", "cook this before you start"),
    (r"quarter", "cut into four pieces"), (r"hal(?:f|ved?)\b", "cut into two halves"), (r"toasted|roasted", "stir in a dry pan on low heat for 2 to 3 minutes until it smells good"),
    (r"sifted", "shake through a fine sieve"), (r"deseeded|seeded|cored", "take the seeds out")]]
DRY = re.compile(r"\b(flour|sugar|powder|soda|salt|cocoa|cinnamon|nutmeg|spice|oats?|cornmeal|starch)\b", re.I)
SENTENCE = re.compile(r"(?<=[a-z0-9)°CF])[.!](?:\s+|(?=[A-Z][a-z])|$)|;\s+")
ACTION = "add|stir|pour|cover|cook|remove|turn|mix|bake|drain|place|put|heat|fry|boil|lower|sprinkle|serve|let|keep|grind|blend|roll|cut|top|whisk|simmer|bring"
NEXT_ACTION = re.compile(rf",?\s+(?:and )?then\s+(?=(?:{ACTION})\b)|,\s+(?:and )?(?=(?:{ACTION}) (?:the|in|it|them|a|on|for|all|until|well|over|some|\d)\b)", re.I)
DEPENDS = re.compile(r"^(?:if|when|once|while|after|as|until|before|to|in|at|using|with|for|by|on|meanwhile|do not|don't|either)\b", re.I)  # cutting these would lose the condition


def _temperature(text):
    """Ovens show either scale, so give both."""
    text = re.sub(r"(\d{2,3})\s*(?:°|º|degrees?|deg\.?)\s*(?:centigrade|celsius|c\b)", r"\1°C", text, flags=re.I)
    text = re.sub(r"\b(1\d0|2[0-4]0|1\d5) ?C\b", r"\1°C", text)
    text = re.sub(r"(\d{3})\s*(?:°|º|degrees?|deg\.?)?\s*(?:fahrenheit\b|f\b)(?:\.(?=\s+(?-i:[a-z])))?", r"\1°F", text, flags=re.I)
    # A bare "350 degrees" can only be Fahrenheit. "200 degrees" can be either, so it stays as it is.
    if re.search(r"\b(oven|bake|heat)\b", text, re.I):  # no oven dish bakes at 180°F, so this is Celsius
        text = re.sub(r"\b(1[6-9]\d)\s*(?:°(?![CF])|º|degrees?\b)", r"\1°C", text)
    text = re.sub(r"\b([3-5]\d[05])\s*(?:°(?![CF])|º|degrees?\b)", r"\1°F", text)
    if "°C" not in text:
        text = re.sub(r"(\d{3})°F", lambda m: f"{m[0]} ({round((int(m[1]) - 32) / 1.8 / 5) * 5}°C)", text)
    elif "°F" not in text:
        text = re.sub(r"(\d{2,3})°C", lambda m: f"{m[0]} ({round((int(m[1]) * 1.8 + 32) / 5) * 5}°F)" if int(m[1]) >= 100 else m[0], text)
    return text


def plain(step):
    """The step as short sentences in everyday words."""
    text = re.sub(r"\s+", " ", step.replace("saut\ufffd", "sauté")).strip()
    text = re.sub(r"\s+\.(?!\d)|\.{2,}", ".", text)
    text = re.sub(r"\bmedium\s*-\s*(high|low)\b", r"medium-\1", text, flags=re.I)
    text = re.sub(r"\s*\((?:see )?(?:page|pp?\.?) ?\d+\)", "", text)  # pages of a book nobody has
    text = OPENING.sub("", text)
    text = SERVE.sub("Serve with ", text) if re.search(r"\brecipe\b", text, re.I) else text
    text = WE.sub(lambda m: m[1], text)
    text = _temperature(text)
    for pattern, word in PLAIN:
        text = pattern.sub(word, text)
    text = ONE.sub(r"\1 \2", text)
    text = text.replace("the rest of the rest of the", "the rest of the").replace("the the ", "the ")
    if "high heat" in text:
        text = text.replace("gently fry", "fry")
    lines = [line for part in SENTENCE.split(text) for line in ([part] if DEPENDS.match(part.strip()) else NEXT_ACTION.split(part))]
    lines = [re.sub(r"\s+([,.])", r"\1", line).strip(" ,;.") for line in lines]
    lines = [line[0].upper() + line[1:] + ("" if line[-1] in "!?:" else ".") for line in lines if re.search(r"[a-zA-Z0-9]", line) and not re.fullmatch(r"(?:next|lastly|finally|now|then|first(?:ly)?)", line, re.I)]
    return lines or [step]


def _needed(step, ingredients):
    """Which ingredients this step uses, with their amounts."""
    words = {w for part in re.split(r"[,.;]", step) for w in core(part)} | set(tokens(step))
    names = [core(i["name"]) - ({"clove"} if "garlic" in i["name"] else set()) for i in ingredients]
    lasts = [stem(i["name"].split()[-1]) if i["name"].split() else "" for i in ingredients]
    found = []
    for i, name, last in zip(ingredients, names, lasts):
        if i["quantity"] and name and (name <= words or last in words and len(last) > 2 and lasts.count(last) == 1):
            found.append(" ".join(filter(None, (i["quantity"], i["unit"], i["name"]))))
    return list(dict.fromkeys(found))


def prepare(recipe):
    """What a beginner does before the first step: the tools to take out and the food to cut."""
    text = " ".join(" ".join(plain(s)) for s in recipe["steps"])
    tools = [tool for pattern, tool in TOOLS if pattern.search(text)]
    jobs = []
    for i in recipe["ingredients"]:
        ways = [how for pattern, how in CUTS if pattern.search(i["text"])]
        # "finely chopped" also contains "chopped": the first, most exact way counts
        if ways and i["name"] and not re.search(r"\b(ground|canned|powder|frozen|paste|sauce|puree|stock|broth)\b", i["text"], re.I):
            jobs.append({"name": i["name"], "how": ways[0]})
    measures = any(re.match(r"(cup|c|tea|table|tsp|tbsp|tbs)", i["unit"], re.I) for i in recipe["ingredients"] if i["unit"])
    if jobs:
        tools = ["knife and cutting board", *tools]
    if measures:
        tools.append("measuring cups and spoons (1 cup = 240 ml, 1 tablespoon = 15 ml, 1 teaspoon = 5 ml)")
    return {"tools": [*tools, "big spoon"], "jobs": jobs[:20]}


def _oven_help(recipe):
    """Many recipes forget the temperature or the time. A beginner needs at least a starting point."""
    text = " ".join(recipe["steps"])
    if not re.search(r"\b(bake|oven)\b", text, re.I):
        return None
    help = []
    if not re.search(r"\d{2,3}\s*(?:°|º|degrees?|deg\b|[FC]\b)|\b(?:3[0-9][05]|4[0-5]0)\b", text):
        help.append("This recipe does not say how hot. 180°C (350°F) suits most cakes and oven dishes.")
    if not durations(text):
        help.append("It does not say how long either. Look after 20 minutes, then every 5 minutes, until it is golden and firm.")
    return " ".join(help) or None


def guide(recipe):
    """One entry for each step of the recipe, in the same order, so a saved step number stays right."""
    explained, shown, steps, oven = set(), set(), [], _oven_help(recipe)
    everything = {" ".join(filter(None, (i["quantity"], i["unit"], i["name"]))): i["name"] for i in recipe["ingredients"] if i["quantity"] and i["name"]}
    for step in recipe["steps"]:
        lines = plain(step)
        text = " ".join(lines)
        tips = [] if text.startswith("Serve") else [meaning for pattern, meaning in GLOSSARY if pattern.search(text) and meaning not in explained][:3]
        explained.update(tips)
        if oven and re.search(r"\b(bake|oven)\b", text, re.I):
            tips, oven = [oven, *tips], None
        # The amount is written where the ingredient is first used, not every time it is mentioned.
        uses = [] if lines[0].startswith("Serve") else [u for u in _needed(text, recipe["ingredients"]) if u not in shown]
        if re.search(r"\b(?:all|rest of) (?:of )?(?:the )?(?:other )?ingredients\b(?! ?(?:-|:|\(|to |for |of |listed|mentioned|under|except|in the |that|which|ready|you|needed))", text, re.I):
            uses = [u for u in everything if u not in shown]
        elif re.search(r"\bdry ingredients\b", text, re.I):
            uses += [u for u, name in everything.items() if DRY.search(name) and u not in shown and u not in uses]
        shown.update(uses)
        steps.append({"lines": lines, "uses": uses, "tips": tips, "original": step,
                      "timers": list(dict.fromkeys(low for low, _ in durations(step)))[:3]})
    return steps
