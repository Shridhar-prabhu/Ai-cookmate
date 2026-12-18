"""Finds a photo that really shows the dish. "Beetroot Halwa" gets a beetroot halwa photo or none, never just any halwa.
A missing photo is better than a wrong one, so every food and every kind of dish in the name must fit the photo."""
import json
import re
from functools import lru_cache
from pathlib import Path

from recipe import GROUND_SPICES, stem

KINDS = json.loads(Path(__file__).with_name("photos.json").read_text("utf-8"))

# The same thing under another name.
SAME = {other: name for name, others in {
    "potato": "aloo alu batata urulai urulaikizhangu potatoe", "cauliflower": "gobi gobhi phool", "pea": "matar mattar mutter", "spinach": "palak keerai",
    "eggplant": "baingan brinjal vankaya kathirikai aubergine badanekai", "okra": "bhindi vendakkai bendakaya", "chicken": "murgh kozhi",
    "mutton": "gosht lamb maas", "fish": "machli meen maach macher", "shrimp": "jhinga prawn chemmeen", "egg": "anda mutta", "chickpea": "chole chana channa kabuli garbanzo",
    "carrot": "gajar", "pumpkin": "kaddu bhopla parangikai", "tomato": "thakkali tamatar tomatoe", "yogurt": "dahi curd thayir yoghurt", "sabzi": "sabji subzi bhaji sabzee",
    "ladoo": "laddu laddoo", "halwa": "halva sheera", "pulao": "pilaf pulav pilau pulaav", "kebab": "kabab kabob", "kheer": "payasam payesh",
    "banana": "kela", "mango": "aam mangai", "coconut": "thengai narkel nariyal", "onion": "pyaz pyaaz kanda vengaya", "rice": "chawal sadam bhaat bhat",
    "fenugreek": "methi", "omelette": "omelet", "puri": "poori", "roti": "chapati phulka", "paratha": "parantha parathe", "beetroot": "beet", "idli": "idly",
    "poriyal": "thoran palya", "vada": "vadai wada", "dosa": "dosai", "burger": "hamburger", "lasagna": "lasagne", "toor": "arhar tur", "radish": "mooli mulangi",
    "kachori": "kachauri", "chutney": "thogayal thuvaiyal pachdi", "semolina": "rava rawa sooji suji", "capsicum": "shimla", "noodle": "noodles", "barfi": "burfi",
    "jam": "preserve marmalade", "doughnut": "donut", "bottlegourd": "lauki dudhi sorakaya", "rajma": "rajmah", "flattened": "poha pohe aval avalakki"}.items()
    for other in others.split()}
BRINGS_NOTHING = set("""and of the on a la de con alla e i n s or masala butter sweet sour hot red green black white brown golden french greek thai mexican spanish chinese
italian indian irish swedish kerala garlic ginger ghee jeera club kashmiri malabar southern german rose leg with bake baked veg veggie vegan christma leave leaf vanilla
cinnamon sugar honey cream glazed sheet basil dry pot leftover frozen aglio olio da di ki ka ke san pan
food angel buddha buffalo chop coriander delight dessert snack dinner dog double down energy forest general kidney malai mississippi neapolitan overnight oven pepper pad pe
pot pound pressed protein set shahi shepherd split string sum three tom trail twice yum cotta cr drink dish breakfast appetizer homestyle cob crumb lo mac leaves skillet garden key house home style dry wet special old fashioned instant yeast wheat mug party tossed""".split())

# Foods you would see on the plate, in English and as they appear in Indian dish names.
FOODS = """
almond amaranth anchovy apple apricot artichoke arugula asparagus avocado bacon bamboo banana barley basil bean beef beet beetroot blackberry
blueberry broccoli brussel buckwheat bulgur butternut butterscotch cabbage capsicum caramel carrot cashew catfish cauliflower celery chard cheddar
cheese cherry chestnut chicken chickpea chocolate chorizo clam cocoa coconut cod coffee colocasia corn couscous crab cranberry cucumber currant custard
date duck edamame egg eggplant fennel feta fig fish flounder fruit goat grape grapefruit haddock halibut ham hazelnut hominy jackfruit jalapeno kale
keema kiwi lamb lasagna leek lentil lettuce lime liver lobster macadamia macaroni mango marshmallow meat melon millet mozzarella mushroom mussel
mutton noodle nut oat oatmeal okra olive onion orange oreo oyster pancetta papaya parsnip pasta pea peach peanut pear pecan penne pepperoni pineapple
pistachio plantain plum pomegranate pork potato prawn prosciutto prune pumpkin quinoa radish ragi raisin raspberry rhubarb rice ricotta rye salami
salmon sausage scallop seafood semolina shrimp snapper soya soybean spaghetti spinach sprout squash squid steak strawberry tapioca tilapia tofu tomato
trout tuna turkey turnip turkey veal vegetable venison vermicelli walnut watermelon yam yogurt zucchini bacon mackerel sardine pomfret hilsa rohu quail rabbit
rib brisket sirloin tenderloin wing drumstick breast thigh matcha nutella peppermint mint pesto truffle toffee butterbean tortellini rotini orzo ziti
rigatoni fusilli linguine fettuccine tortilla sourdough cracker cereal granola popcorn gelatin jello rum wine beer whiskey bourbon kahlua champagne
aam aloo alu amla anda anjeer arbi arhar avarekai badam baingan bajra banga batata beans besan bhindi bhutta chana chane channa chole chukandar corn dahi dal
dalia elaneer gajar gatte gobi gobhi gosht gatta hariyali jhinga jowar kabuli kaddu kaju kala karela kathal keerai kela khajur kozhi kuttu lauki lobia machli
maas makai makki makhana masoor matar matki methi meen mooli moong mulangi murgh murungakkai mushroom nariyal nendran palak paneer pyaz pyaaz raagi rajgira
rajma rava rawa sabudana sarson seviyan sev shakarkandi singhara sooji suji suran tinda tindora toor turai tur urad urulai vankaya vazhakkai varagu samai
thinai kambu cholam muttai nethili nandu kanda keerai beetroot capsicum shimla mirchi mangai thakkali thengai vendakkai kathirikai poondu kappa dudhi
dill mullangi bhopla kohlrabi lotus amaranth bathua foxtail barnyard chia flax seed sesame til gond sattu dry gulkand rose lychee litchi guava jamun chikoo sapota
""".split()
# What turns it into another dish, or makes it look different.
FORMS = """
bake ball bar bhaat bhat biryani biscuit bite boat bowl bread brownie bun burger burrito cake calzone candy casserole chaat cheesecake cheela chilla chip chowder
chutney cobbler cocktail cookie cooler cream crepe crisp croquette crostini crumble cup cupcake curry cutlet dessert dip dosa dough doughnut dressing drink dumpling
enchilada fajita flatbread float fondue fries frittata fritter frosting fudge glaze gravy halwa hash hummus icing idli jam jelly juice kebab kabob kabab khichdi kheer
kofta korma ladoo laddu lassi loaf lollipop loaves marmalade martini medley milkshake mousse muffin naan nachos nugget omelette omelet pakora pancake paratha parfait
parcel patty pattie payasam pie pilaf pizza pocket pongal popsicle porridge preserve pudding puff pulao punch puree puri quesadilla quiche raita ravioli relish ring risotto
roll roti salad salsa samosa sandwich sauce scone sherbet shake skewer slider slaw slush smoothie sorbet souffle soup spread square stew stick stir strudel stuffing sundae
sushi taco tart tartlet toast topping tostada torte trifle truffle turnover upma vada vadai waffle wellington wrap wonton snack sabzi sabji subzi thoran poriyal kootu
rasam sambar kuzhambu kulambu saaru gojju pachadi thogayal pickle achar chaas sharbat sherbat panna kanji kadhi rotti bhakri thepla tikki tikka poha uttapam appam puttu
modak barfi burfi katli peda sandesh rabri basundi phirni kulfi shrikhand jalebi chikki murukku chakli chivda namkeen mixture bonda bajji bhaji bhajji bhujia bhurji
saag bharta makhani manchurian roast barbecue marinade rub seasoning mix syrup butter powder masalapowder podi paste crust filling casserole lasagna fry fried grilled
stuffed tandoori crispy sun sundried frozen pickled candied smoked creamed leftover vegan chili meatball meatloaf macaroon cannoli eclair bagel croissant
pretzel tamagoyaki omurice brittle bark cordial liqueur compote conserve coleslaw kulcha
""".split()
VISIBLE = {SAME.get(stem(w), stem(w)) for w in FOODS + FORMS} - {stem(w) for w in GROUND_SPICES}
# Other words that name the same thing: "Pancakes (hot cakes)", "Focaccia Bread".
ALSO = {"pancake": "cake", "focaccia": "bread", "naan": "bread flatbread", "roti": "bread flatbread", "paratha": "bread flatbread", "pita": "bread flatbread",
        "puri": "bread", "lasagna": "pasta", "biscotti": "cookie", "shortbread": "cookie", "gingerbread": "cake", "dosa": "crepe pancake", "uttapam": "pancake",
        "crêpe": "pancake", "pesarattu": "pancake dosa", "thalipeeth": "pancake flatbread", "carbonara": "spaghetti pasta", "fettuccine alfredo": "pasta",
        "spaghetti aglio e olio": "pasta", "cornbread": "corn bread", "meatloaf": "meat beef", "hamburger": "beef", "bagel": "bread", "scone": "biscuit",
        "shepherd's pie": "lamb mutton beef potato", "dal": "lentil toor", "rajma": "bean", "dhokla": "besan cake", "kheer": "pudding rice", "papadum": "cracker",
        "flattened rice": "potato onion pea", "bhelpuri": "chaat puffed rice", "panipuri": "chaat", "sevpuri": "chaat", "kachori": "chaat", "dahi vada": "chaat",
        "gulab jamun": "ladoo", "chana masala": "curry", "vada pav": "burger potato", "pav bhaji": "vegetable sabzi", "macaroni and cheese": "pasta bake",
        "guacamole": "avocado dip", "hummus": "dip chickpea", "salsa": "tomato dip", "tzatziki": "cucumber yogurt dip", "baba ghanoush": "eggplant dip",
        "omelette": "egg", "tiramisu": "cake", "palak paneer": "curry cheese cottage", "paneer tikka": "cottage cheese kebab skewer grilled", "idli": "rice cake lentil", "matar paneer": "curry cheese",
        "paneer butter masala": "curry cheese cottage", "kadai paneer": "curry cheese cottage capsicum", "gajar ka halwa": "pudding", "aloo gobi": "curry sabzi", "thai curry": "chicken shrimp fish vegetable coconut", "cheesecake": "cake cheese", "chili con carne": "beef bean", "sushi": "roll rice", "bruschetta": "tomato bread toast"}
# Where an added ingredient cannot be seen: inside a paratha, in a biscuit dough, in a sambar. Anything that gives it another colour
# (chocolate, pumpkin, beetroot, spinach, ragi) is left out on purpose.
_NUTTY = """almond walnut pecan nut pistachio cashew raisin date oat oatmeal quinoa seed sesame flax chia til yogurt buttermilk applesauce lemon lime orange cheese
cheddar parmesan feta onion olive tomato wheat jowar bajra millet rye corn besan sourdough currant apricot fig prune semolina zucchini beer rum bran"""
_FILLING = """chicken potato paneer vegetable mushroom corn cheese pea cauliflower cabbage onion spinach mutton keema egg beef pork shrimp fish bean tofu tomato broccoli carrot radish
fenugreek sausage turkey crab seafood ricotta feta zucchini eggplant dal moong chana chickpea semolina oat coconut capsicum papaya soya lentil kala sprout"""
_GRAINS = """vegetable oat semolina millet jowar samai thinai varagu kambu foxtail barnyard quinoa dalia rice dal moong toor urad besan onion coconut tomato pea corn bean yogurt bajra
wheat cashew fenugreek"""
_VEGETABLES = """vegetable onion tomato drumstick potato pumpkin eggplant okra radish yam bean pea carrot dal toor moong capsicum cabbage cauliflower bottlegourd turai gourd coconut
kala chickpea murungakkai mango lemon"""
ROOM = {kind: {SAME.get(stem(w), stem(w)) for w in words.split()} for kinds, words in {
    "biscuit scone bread muffin pancake waffle cornbread biscotti shortbread doughnut,bread roll,sugar cookie,chocolate chip cookie,banana bread,zucchini bread,pumpkin bread,"
    "pumpkin muffin,banana muffin,blueberry muffin,bagel croissant pretzel,oatmeal raisin cookie,peanut butter cookie,carrot cake,pound cake,apple cake,banana cake,chocolate cake,"
    "chocolate brownie,naan roti,raisin cookie,almond cookie,lemon cookie,cheese scone,banana pancake,gingerbread,cheesecake": _NUTTY,
    "paratha samosa kachori enchilada burrito momo jiaozi quesadilla ravioli calzone lasagna modak,spring roll,chicken pot pie,meat pie,croquette,dosa,chicken roll,puri": _FILLING,
    "upma khichdi idli dosa uttapam paniyaram appam puttu pongal porridge,vermicelli upma,idiyappam,vada": _GRAINS,
    "sambar rasam kootu kadhi kuzhambu,bisi bele bath": _VEGETABLES, "dal,lentil soup": "moong toor masoor chana chickpea urad onion tomato lentil pea vegetable arhar",
    "laddu barfi,coconut barfi": "besan semolina nut almond cashew date oat wheat moong coconut", "kheer,rice pudding": "almond cashew rice nut coconut raisin date vermicelli milk",
    "granola,granola bar": _NUTTY + " fruit cranberry peanut coconut cherry", "trail mix": _NUTTY + " cereal pretzel peanut",
    "chili con carne": "beef bean pork tomato onion corn", "omelette,frittata,quiche": "onion tomato cheese mushroom potato vegetable spinach zucchini capsicum",
    "fish curry,egg curry,kadai chicken,rogan josh,beef curry,paneer butter masala,matar paneer,kadai paneer,chana masala,chingri malai curry,rajma": "tomato onion coconut yogurt lemon capsicum milk pea",
    "vegetable curry": "tomato onion coconut potato carrot pea bean cauliflower", "poha,flattened rice": "tomato onion potato pea vegetable lemon corn peanut",
    "coleslaw": "cabbage carrot apple onion", "meatloaf": "beef pork cheese onion", "meatball": "beef pork cheese turkey chicken mutton", "hamburger": "beef cheese onion turkey mutton",
    "taco": "beef chicken fish pork bean shrimp", "fried chicken": "buttermilk breast wing", "roast chicken": "lemon onion potato"}.items()
    for group in kinds.split(",") for kind in ([group] if f",{group}," in f",{kinds}," and " " in group and group in {k["names"][0] for k in KINDS} else group.split())}
# The photo shows one plain version, so "Salad with chicken" or a pulao cooked with mutton must not get it.
PLAIN = {"pound cake", "pilaf", "vegetable curry", "spaghetti aglio e olio", "pasta salad", "penne alla vodka", "salad", "minestrone", "vegetable soup", "stir fry", "buddha's delight", "casserole",
                 "hakka noodles", "fried rice", "neapolitan pizza", "dal", "gratin", "potato wedges", "risotto", "khichdi", "couscous", "mashed potato", "baked potato", "manchurian", "gnocchi", "lentil soup", "pea soup", "leek soup"}


def _words(text):
    words = (stem(w) for w in re.findall(r"[a-z0-9éèû]+", text.lower().replace("bottle gourd", "lauki").replace("bell pepper", "capsicum")))
    return [SAME.get(w, w) for w in words]


_NAMES = [(frozenset(_words(name)), kind) for kind in KINDS for name in kind["names"]]
VISIBLE = (VISIBLE | {w for name, _ in _NAMES for w in name if not w.isdigit()}) - BRINGS_NOTHING
_SHOWN = {kind["names"][0]: {w for name in (*kind["names"], ALSO.get(kind["names"][0], "")) for w in _words(name)} for kind in KINDS}


@lru_cache(maxsize=20_000)
def photo(title, diet, pick=0):
    """The photo for this recipe name, or None. pick (the recipe id) decides between several photos of one dish."""
    title = re.sub(r"\b(eggless|sugarless|(without|no) \w+|\w+[- ]free|non[- ]veg\w*)\b", " ", title.lower())
    served = re.sub(r"\bwith\b[^()/|–]*?(?= - |$|[()/|–])", " ", title)     # what comes with the dish hardly changes it
    everything, main = set(_words(title)) & VISIBLE, set(_words(served)) & VISIBLE
    best = None
    # Names are often given twice: "Nimmakaya Pulihora - Andhra Style Lemon Rice".
    for order, part in enumerate(re.split(r"\(|\)| - |/|\||–", served)):
        words = _words(part)
        for name, kind in _NAMES:
            first = kind["names"][0]
            if not name <= set(words) or (everything if first in PLAIN else main) - _SHOWN[first] - ROOM.get(first, set()):
                continue
            if kind["shows"] == "meat" and diet != "Non-vegetarian" or kind["shows"] == "egg" and diet == "Vegetarian":
                continue
            if diet == "Non-vegetarian" and not kind["shows"] and kind["names"][0] in PLAIN:
                continue
            # The most specific name, then the first of the names given, then the last word: an apple cake is a cake.
            fit = (len(name), -order, max(words.index(w) for w in name))
            if best is None or fit > best[0]:
                best = (fit, kind)
    if not best:
        return None
    kind = best[1]
    return {**kind["photos"][pick % len(kind["photos"])], "kind": kind["names"][0]}
