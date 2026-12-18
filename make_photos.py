"""Builds photos.json: a free-licence Wikipedia photo, with its credit, for each kind of dish below.
Only needed to add dishes. Lines are "Wikipedia article | other names", or "File:... | names" where
the article's own photo does not show the cooked dish. "!" marks photos that show meat or fish, "~" egg."""
import json
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DISHES = """
Biryani! | chicken biryani; mutton biryani
Buddha's delight | stir fry; vegetable stir fry
Pilaf | biryani; vegetable biryani; mushroom biryani; paneer biryani; pulao; pilau; pulav; fried rice vegetable; jeera rice; ghee rice
Curd rice | thayir sadam; yogurt rice
Lemon rice | chitranna
Bisi bele bath | bisi bele; sambar rice
Khichdi | khichri
Pongal (dish) | pongal; ven pongal
Puliyogare | tamarind rice; puliyodharai
Congee! | ganji; kanji; rice porridge
Risotto
Paella!
Jollof rice!
Spanish rice
Fried rice! | chicken fried rice; shrimp fried rice
Sushi!
Rice and beans! | beans and rice
File:Dal Tadka-Delhi.jpg | dal; dal tadka; dhal; daal; toor dal; paruppu; masoor dal
Dal makhani | kali dal; urad dal
Dal bati churma | dal bati; baati
Sambar (dish) | sambar; sambhar; huli
Rasam (dish) | rasam; saaru; charu
Rajma | kidney bean curry
Chana masala | chole; chickpea curry
Chole bhature
Kadhi | kadhi pakora
Palak paneer | spinach paneer; saag paneer
Paneer butter masala | paneer makhani; paneer masala; paneer curry
Shahi paneer
Matar paneer | mutter paneer; peas paneer
Paneer tikka | tandoori paneer; achari paneer
Kadai paneer
Malai kofta | kofta; kofta curry; kofte
Aloo gobi | cauliflower curry
File:Aloo Rassa.jpg | potato curry; aloo curry; aloo sabzi
Aloo matar
Dum aloo | aloo dum
Vegetable curry | curry
Baingan bharta | bharta
File:Bhindi Masala.jpg | bhindi masala; bhindi; bhindi fry
Sarson da saag | saag
Undhiyu
Avial | aviyal
Poriyal | palya; thoran
Kootu | koottu
Olan (dish) | olan
Pav bhaji
Misal pav | misal; usal
Vada pav | batata vada
Dabeli
Pakora | pakoda; bhajiya; bhajji; pakodi
Samosa
Kachori
Papdi chaat | chaat; papri chaat; dahi papdi
Bhelpuri | bhel; jhalmuri
Sevpuri | sev puri
Panipuri | golgappa; puchka; pani puri
Aloo tikki | tikki
Croquette | cutlet; cutlets
Dahi vada | dahi bhalla; thayir vada
Vada (food) | vada; masala vada; dal vada; paruppu vada; vadai; medu vada; wada
Dhokla | khaman
Handvo
Thepla | methi thepla
Dosa (food) | dosa; dosai
Masala dosa
Uttapam | oothappam; uthappam
Idli | idly; rava idli
Paniyaram | paddu; appe; kuzhi paniyaram
Upma | uppittu; rava upma; uppuma
File:Poha and Chai.jpg | poha; aval; pohe; pressed rice
Sabudana vada
Thalipeeth
Appam | palappam
Puttu
Idiyappam | string hopper; sevai
Pesarattu | moong dal chilla; cheela; chilla
Parotta | kerala parotta
Paratha | stuffed paratha
Roti | chapati; phulka; bhakri; rotla
Naan | kulcha
Puri (food) | puri; poori
Makki di roti | makki roti; corn roti
Puran poli
Litti chokha | litti
Raita
Chutney | thogayal; thuvaiyal
Coconut chutney | thengai chutney
Mango pickle | achar; pickle; achaar
Papadum | papad
Butter chicken! | murgh makhani; chicken makhani
Chicken tikka masala!
Chicken tikka! | murgh malai tikka
Tandoori chicken!
Malabar matthi curry! | fish kuzhambu
Chicken 65!
Kadai chicken! | chicken karahi; chicken curry; chicken masala; chicken gravy
Rogan josh! | mutton curry
File:Keema and Rice.jpg! | keema; kheema
Nihari!
Haleem!
Seekh kebab! | kebab; kabab; kabob
Shami kebab!
Vindaloo!
Fish curry! | fish masala; macher jhol; meen kuzhambu
Fish fry! | fried fish
Scrambled eggs~
Momo (food)! | momo; momos
Manchurian (dish) | gobi manchurian; manchurian; vegetable manchurian
File:Char Kway Teow in Hong Kong.jpg | hakka noodles; noodles; noodle; vegetable noodles
Chow mein! | lo mein
Spring roll | egg roll; lumpia; spring rolls
Pad thai!
Thai curry! | thai green curry; thai red curry
Tom yum!
Pho!
Ramen!
Satay!
Dim sum!
Jiaozi! | dumpling; gyoza; potsticker; wonton; dumplings
Mapo tofu!
File:Agedashi dofu by fabichan.jpg | tofu stir fry
Sweet and sour pork! | sweet and sour chicken
General Tso's chicken!
Kung Pao chicken! | chicken stir fry
Teriyaki! | teriyaki chicken
Gulab jamun
Rasgulla | rosogolla
Ras malai | rasmalai
Jalebi
Laddu | ladoo; laddoo; besan ladoo
Barfi | burfi; katli; kaju katli; burfee
File:Sooji Halwa.JPG | halwa; kesari; sheera; rava kesari; sooji halwa
Gajar ka halwa | gajar halwa; carrot halwa; gajrela
Kheer | payasam; payesh
Phirni | firni
Rabri | basundi; rabdi
Shrikhand
Kulfi
Modak | kozhukattai
Sandesh (confectionery) | sandesh
Mysore pak
Brittle (food) | chikki; peanut brittle; brittle
Murukku | chakli; chakkuli
Chivda | namkeen
Lassi
Masala chai | chai
Aam panna
Sherbet (frozen dessert) | sherbet
Lemonade
Smoothie
Hot chocolate | cocoa
Eggnog
Punch (drink) | punch
Falafel
Hummus
Baba ghanoush
Tabbouleh | tabouli
Shawarma!
Koshary | koshari
Moussaka!
Spanakopita | spinach pie
Dolma! | stuffed grape leaves
Stuffed peppers! | stuffed pepper; stuffed bell pepper; stuffed capsicum
Tzatziki
Couscous
Shakshouka~
Pita
Neapolitan pizza | pizza; margherita
Pepperoni pizza! | pizza; meat pizza
Calzone!
Spaghetti aglio e olio | spaghetti; pasta; linguine
Penne alla vodka | penne; penne pasta
Pasta salad
Spaghetti alla puttanesca! | puttanesca
Carbonara!
Bolognese sauce! | spaghetti bolognese; spaghetti and meat; spaghetti meat sauce
Spaghetti with meatballs! | spaghetti meatball
Fettuccine Alfredo | alfredo; fettuccine
Pesto | pasta pesto
Lasagna! | lasagne
Ravioli
Gnocchi
Macaroni and cheese | mac and cheese; macaroni cheese; macaroni
Minestrone
File:Barcelos L1180574 (25215108585).jpg | vegetable soup
Bruschetta | crostini
Focaccia
Garlic bread | garlic toast
Caprese salad
Tiramisu
Panna cotta
Chicken parmesan! | chicken parmigiana; parmesan chicken
Parmigiana | eggplant parmesan
Taco! | tacos; taco salad
Burrito! | burritos
Quesadilla | quesadillas
Enchilada! | enchiladas
Nachos!
Tamale!
Fajita! | fajitas
Guacamole
Salsa (food) | salsa; pico de gallo
Chili con carne!
Tortilla soup!
Tomato soup | tomato bisque
Pumpkin soup | butternut squash soup
File:Cream Mushroom soup 2.jpg | mushroom soup; cream of mushroom soup
Cream of broccoli soup | broccoli soup; broccoli cheese soup
Lentil soup | dal soup; moong dal; dal fry
Leek soup | potato soup; potato leek soup
French onion soup | onion soup
Chicken soup! | noodle soup
Clam chowder!
Pea soup | split pea soup
Gazpacho
Borscht
Goulash!
Beef stew!
Beef Wellington!
Beef stroganoff! | stroganoff
Steak! | flank steak
Roast beef!
Pot roast!
Meatloaf! | meat loaf
Meatball! | meatballs; swedish meatballs
Hamburger! | burger; hamburgers
Veggie burger | vegetable burger; bean burger
Hot dog!
Barbecue chicken! | grilled chicken; bbq chicken
Roast chicken!
Fried chicken! | crispy chicken; oven fried chicken
Buffalo wing! | chicken wing; wings
Chicken salad!
Chicken pot pie! | pot pie; chicken pie
Chicken cordon bleu! | cordon bleu
Pulled pork! | barbecue pork; bbq pork
Pork chop! | pork chops
Pork ribs! | ribs; spareribs; spare ribs
Ham! | baked ham
File:Liat Portal for Foodie Disorder - Grilled salmon with sweet potatoes.jpg! | salmon; baked salmon; grilled salmon
Tuna salad!
Tuna casserole!
Fish and chips!
Crab cake!
Shrimp and grits!
File:Seared Scallops (14620330273).jpg! | scallop
Ceviche!
Gumbo!
Jambalaya!
Shepherd's pie! | cottage pie
Casserole | casserole
Gratin | scalloped potatoes
Mashed potato | mashed potatoes
Potato wedges | roast potatoes; roasted potato
Baked potato | stuffed potato; twice baked potato
French fries
Hash browns | hash brown; hashbrowns
Potato pancake | latke; latkes; potato cake
Potato salad
Sweet potato pie
Ratatouille
Coleslaw | slaw
Cabbage roll! | cabbage rolls; stuffed cabbage
Sauerkraut
Caesar salad!
Greek salad
Cobb salad!
Waldorf salad | apple salad
Fruit salad
Spinach salad!
Bean salad | three bean salad
Israeli salad | kachumber; kachumber salad
Salad | green salad; garden salad; lettuce salad; tossed salad
Egg salad~
Baked beans
Corn on the cob
Cauliflower cheese | roasted cauliflower; roast cauliflower
Stuffed mushrooms | stuffed mushroom
Deviled egg~ | deviled eggs; boiled egg
Omelette~ | omelet
Frittata~
Quiche~
Eggs Benedict!
French toast~ | eggy bread
Toast (food) | toast
Pancake | pancakes; hotcake
Crêpe | crepe; crepes
Waffle | waffles
Porridge | oatmeal; oats porridge; overnight oats
Granola | muesli
Sandwich! | sandwiches
Grilled cheese | cheese toast; grilled sandwich
Panini (sandwich)! | panini
Bagel
Bread | yeast bread; wheat bread; white bread; sourdough
Banana bread | banana nut bread; banana loaf
Zucchini bread
Pumpkin bread | pumpkin loaf
Cornbread | corn bread
Biscuit (bread) | biscuits; buttermilk biscuit
Scone | scones
Bread roll | dinner roll; pav bread
Cinnamon roll | cinnamon rolls
Croissant
Muffin | muffins; bran muffin
Blueberry muffin | blueberry muffins
Doughnut | donut; doughnuts
Chocolate cake | chocolate sheet cake
Carrot cake
Cheesecake | cheese cake
Pound cake | butter cake; cake; vanilla cake; sponge cake; bundt cake
Streuselkuchen | coffee cake; crumb cake
Red velvet cake
Angel food cake | angel cake
Pineapple upside-down cake | pineapple cake
Fruitcake | christmas cake
Strawberry cake | strawberry shortcake; shortcake
Black Forest cake
Cupcake | cupcakes
Chocolate brownie | brownie; brownies
Fudge | chocolate fudge
Chocolate truffle | truffle; truffles
Chocolate chip cookie | chocolate chip cookies
Oatmeal raisin cookie | oatmeal cookie; oat cookie
Peanut butter cookie | peanut cookie
Sugar cookie | butter cookie; christmas cookie; cookie
Shortbread | nankhatai
Gingerbread | ginger cookie; molasses cookie; ginger bread
Macaroon | coconut macaroon
Biscotti
Energy bar | protein bar
Lemon bar | lemon square
Apple pie
Pumpkin pie
Pecan pie
Cherry pie
Key lime pie
Lemon meringue pie | lemon pie
Mississippi mud pie
Banana cream pie
Blueberry pie
Rhubarb pie
Apple crisp
Cobbler (food) | cobbler; peach cobbler
Fruit tart
Banana pudding
Bread pudding
Rice pudding
Chocolate pudding
Custard
Crème brûlée | creme brulee
Trifle
Gelatin dessert | jello; jelly; jello salad
Ice cream | gelato
Banana split
File:Popcorn in a bowl.jpg | popcorn
Baklava
Pavlova (dessert) | meringue; pavlova
Trail mix | party mix; snack mix
Fruit preserves | jam; preserve
Applesauce | apple sauce
Cranberry sauce
Barbecue sauce | bbq sauce
Tomato sauce | marinara; marinara sauce
File:Jackfruit curry 2023.jpg | jackfruit curry
File:Achappam.jpg | achappam; rose cookies
File:Almendrados de Allariz (Ourense, España).jpg | almond cookie
File:Aloo Methi Bhaji.jpg | aloo methi; aloo methi sabzi
File:Aloo Palak (Spinach with Potatoes).JPG | aloo palak; aloo palak sabzi
File:Aaloo Parathas for hunger.jpg | aloo paratha; stuffed aloo paratha
File:Apple juicy cake (2).jpg | apple cake
File:Apple and Blackcurrant crumble.JPG | apple crumble
File:Apple fritters in cider batter.jpg | apple fritter
File:Apfeltarte mit Marzipan (5479529034).jpg | apple tart
File:Artichoke dip.jpg | artichoke dip; spinach artichoke dip
File:Avocado toast at Voyager Espresso (33134505776).jpg | avocado toast
File:-2019-02-07 Breakfast Bake, Cromer.JPG~ | baked eggs
File:Baking Sweet Potato Slices.jpg | baked sweet potato; roasted sweet potato
File:Baalushahi1.jpg | balushahi
File:Banana and chocolate cake.jpg | banana cake
File:Chips de bananes de São Tomé-et-Príncipe.jpg | banana chips
File:Banana Fritters and tea.jpg | banana fritter; pazham pori; ethakka appam
File:Banana Muffins (2512107493).jpg | banana muffin
File:American Pancakes with banana and blueberries - Jonny's Goring Bar & Kitchen 2026-01-29.jpg | banana pancake
File:7 Layer Bean Dip.jpg | bean dip
File:Fasolada.JPG | bean soup
File:Bebinca, a delicacy and sweet from Goa.jpg | bebinca
File:202404241627 IMG 2902.jpg! | beef curry
File:-2022-02-17 Roasting a fore rib sirloin on the bone, Trimingham, Norfolk.JPG! | beef ribs; beef rib
File:Autumn root salad (42275236745).jpg | beet salad; beetroot salad
File:Bhatoora.jpg | bhatura; bhature
File:01361jfCuisine of Bulacan Tilapiafvf 07.jpg~ | boiled eggs
File:Boondhi raita picture.JPG | boondi raita
File:Bread Pakora (Stuffed with Mashed-Spicy Potatoes).JPG | bread pakora
File:Sesame seed hamburger buns.jpg | bun
File:Beets, bell peppers, and broccoli on mixed greens, with Bayley Hazen blue cheese vinaigrette - Massachusetts.jpg | broccoli salad
File:Blue Cactus Tacos & Tequila Bar - June 2022 - Sarah Stierch 06.jpg! | burrito bowl; chicken burrito bowl
File:Buttermilk Chess Pie, August 2009.jpg | buttermilk pie
File:Kapusniak.jpg | cabbage soup
File:Guinea Fowl Cafreal.jpg! | cafreal; chicken cafreal
File:G-H-Cretors-Caramel-Corn.jpg | caramel popcorn; caramel corn
File:Nest of Carrot Salad, by LadyofProcrastination.jpg | carrot salad
File:Carrot curry soup.jpg | carrot soup
File:2019-02-07 19 47 17 Domino's stuffed cheesy bread in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg | cheese bread
File:-2020-04-29 Manchego cheese and chive scones, Trimingham (1).JPG | cheese scone
File:-2019-01-13 Stilton and Broccoli soup, Cromer (2).JPG | cheese soup
File:A tray of Italian-American style chicken cutlets.jpg! | chicken cutlet
File:Beef and chicken kebabs from Grill Kabob in Tysons Corner Center.jpg! | chicken kebab
File:Chicken Meatballs (8366981596).jpg! | chicken meatball
File:09516 rosol z makaronem, sanok.jpg! | chicken noodle soup
File:2020-06-13 19 53 02 Chick-fil-A Nuggets in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg! | chicken nugget
File:Chicken roll with vegetables & goat cheese (5742199145).jpg! | chicken roll; chicken wrap
File:Chicken salad sandwich 01.jpg! | chicken sandwich
File:9152Photos taken during 2020 coronavirus pandemic in Baliuag 25.jpg! | chicken skewer
File:Chicken stew with bread.jpg! | chicken stew
File:Hummus salad.jpg | chickpea salad; chole salad
File:Chili mac and cheese.jpg! | chili mac
File:Chicken Chilli.JPG! | chilli chicken
File:Grøntsager og tigerrejer i rød karry (4477230448).jpg! | chingri malai curry; prawn malai curry; prawn curry; shrimp curry; prawn masala
File:04672 Chocolate Cheesecake, Sanok.JPG | chocolate cheesecake
File:02116jfMuffins in Philippinesfvf 03.jpg | chocolate chip muffin
File:2021-12-18 07 04 31 A powdered chocolate cookie in the Dulles section of Sterling, Loudoun County, Virginia.jpg | chocolate cookie
File:2019-08-22 10 23 04 A chocolate cupcake with chocolate icing mixed with chocolate chips in Purcellville, Loudoun County, Virginia.jpg | chocolate cupcake
File:2021-12-23 19 48 48 Chocolate gelato in Ashburn, Loudoun County, Virginia.jpg | chocolate ice cream
File:2019-01-29 13 33 56 A McDonald's chocolate milkshake with whipped cream removed in Chantilly, Fairfax County, Virginia.jpg | chocolate milkshake; chocolate shake
File:25th anniversary - the girl & the fig - August 2022 - Sarah Stierch 03.jpg | chocolate mousse
File:02116jfMuffins in Philippinesfvf 06.jpg | chocolate muffin
File:Another chocolate tart view (19653798163).jpg | chocolate tart
File:Chow chow bath ( khara bath & kesari bath ).jpg | chow chow bath
File:Club sandwich at Café Picnic.jpg! | club sandwich
File:Coconut Barfi with dry fruits.jpg | coconut barfi
File:A slice of coconut cake.jpg | coconut cake
File:Cocadas-Lágrimas de San Isidro.jpg | coconut cookie
File:Coconut Cream Pie (Golden Nugget) (79939882).jpg | coconut cream pie
File:Florida Pie.jpg | coconut pie
File:Nasi Liwet Solo.jpg | coconut rice; thengai sadam
File:Vegan Garden Corn Chowder with Chives (cropped).jpg | corn chowder
File:CornDog.jpg! | corn dog
File:Barranquilla buñuelos de maíz.jpg | corn fritter
File:Salat af majs, peberfrugt, bladselleri og chili (5344019296).jpg | corn salad
File:Asakuma Komaki 20211031-03.jpg | corn soup; sweet corn soup
File:Couscous and lentil salad (3658113458).jpg | couscous salad
File:Caril de caranguejo.jpg! | crab curry
File:CrabDipAndFlatbread.jpg! | crab dip
File:Crab and avocado salad.jpg! | crab salad
File:Creamed spinach at Pappas Bros. Steakhouse in Houston, Texas.jpg | creamed spinach
File:Cucumber-raita.jpg | cucumber raita
File:Cucumber Salad (30974695127).jpg | cucumber salad
File:Benedictine sandwiches.jpg | cucumber sandwich
File:Dal Dhokali.jpg | dal dhokli
File:Double Ka Meetha - Hyatt Hyderabad Gachibowli - Hyderabad 2023-04-30 9351.jpg | double ka meetha
File:Spicy egg bhurji @ the eggfactory.jpg~ | egg bhurji; anda bhurji
File:An Egg Biryani.jpg~ | egg biryani
File:Egg curry pic.jpg~ | egg curry; anda curry; egg masala
File:Egg fried rice.jpg~ | egg fried rice; fried rice
File:-2020-09-09 Crispbread with cheese, tomatoe and egg, Trimingham.JPG~ | egg sandwich
File:Erisseri.jpg | erissery
File:Faafada.JPG | fafda
File:Fish Biriyani - 1.jpg! | fish biryani
File:Fish Cutlet - മീൻ കട്‌ലെറ്റ്.JPG! | fish cutlet; fish cake
File:Bulion z nototenii.JPG! | fish soup
File:2011-365-108 You Can't Beat a Good Fish Taco (5633014729).jpg! | fish taco
File:Fried Egg 2.jpg~ | fried egg
File:Fried green tomatoes.jpg | fried green tomatoes; fried tomatoes
File:PXL 20210225 175911638~2.jpg | fruit pizza
File:Butter Chicken with Garlic Naan.jpg | garlic naan; butter garlic naan
File:Ghevar with Malai Topping.jpg | ghevar
File:Ginger tea.jpg | ginger tea; adrak chai
File:Gobhi Parantha (cropped).JPG | gobi paratha; stuffed gobi paratha
File:2016-07-21-Muesliriegel-6146.jpg | granola bar
File:Grilled egg plant and chopped onion w sesame oil (863390507).jpg | grilled eggplant
File:"15 - ITALY - grill salmon with lattuce.jpg! | grilled fish
File:Asado argentino en asturias.jpg | grilled vegetables
File:Slices of hamloaf.jpg! | ham loaf
File:20260310 Zelenopark (32994).jpg | hot and sour soup
File:A delicious dessert.jpeg | ice cream cake
File:Idly upma 01.jpg | idli upma
File:JalebiIndia.jpg | imarti
File:Coconut puttu, kadala curry and steamed banana.jpg | kadala curry
File:Kalakand 02.jpg | kalakand
File:Karangee.JPG | karanji; gujiya
File:Kashmiri Pulao (cropped).JPG | kashmiri pulao
File:Gujarati Khandvi.JPG | khandvi
File:Cucumber kosambri.jpg | kosambari; moong dal kosambari; moong dal salad
File:"Aesthetic Dal Kuzhambu-Sambar".jpg | kuzhambu
File:-2022-01-06 Lamb loin chops, Trimingham, Norfolk.JPG! | lamb chops; mutton chops
File:Armenian Lamb Stew (4568014155).jpg! | lamb stew; mutton stew
File:(20240421) Zitronen Kranz 01.jpg | lemon cake
File:2009-05-29 Lemon cookies in a cup.jpg | lemon cookie
File:2024-05-18, Lemon curd.jpg | lemon curd
File:Couscous and lentil salad (3658113458).jpg | lentil salad
File:Puri - Digha - East Midnapore - 2015-05-03 9778.JPG | luchi
File:0001jfPhilippine cuisine dishes Baliuag Bulacafvf 01.jpg | macaroni salad
File:Coconut and Banana Malpua.jpg | malpua
File:Chicken Manchow Soup.jpg | manchow soup
File:Fresh-mango-smoothie 01.jpg | mango smoothie
File:Mathri.JPG | mathri
File:-2019-12-22 Venison, beef and lamb Yule Pie with onions, herbs and mushrooms topped with short crust pastry.JPG! | meat pie
File:Methi (fenugreek) parathas.jpg | methi paratha
File:Corn Puttu with Mint Chutney.jpg | mint chutney; pudina chutney; mint coriander chutney
File:Missi Roti Recipe From North Indian Cuisine By Sonia Goyal.jpg | missi roti
File:Moong dal ka halwa.jpg | moong dal halwa
File:Mud Pie.jpg | mud pie
File:Sauce champignons.jpg | mushroom sauce
File:Gujrati Muthia.jpg | muthia
File:Neer-dosa.jpg | neer dosa
File:Beef, couscous, and crispy noodle salad - Aoraki Mount Cook, New Zealand.jpg | noodle salad
File:Bobbattu (Puran Poli) in making in Kadapa, Andhra Pradesh.jpg | obbattu; holige
File:OnionRings.JPG | onion rings
File:Apfelsinentorte.jpg | orange cake
File:Golden Chopsticks orange chicken.jpg! | orange chicken
File:Cake oreo.jpg | oreo cake
File:Paneer Bhurji.jpg | paneer bhurji
File:Paneer Parantha (cropped).jpg | paneer paratha; stuffed paneer paratha
File:2013 Tam Lao.jpg | papaya salad
File:Pasta primavera.jpg | pasta primavera
File:Chocolate peanut butter cups-2.jpg | peanut butter cups
File:Milk Chocolate Peanut Butter Fudge (30776552510).jpg | peanut butter fudge
File:Noble Folk Ice Cream and Pie Bar - March 2025 - Sarah Stierch 02.jpg | peanut butter pie
File:Baobab juice with peanut butter - neteri.jpg | peanut sauce
File:Mamma Tanino's - May 2022 - Sarah Stierch 02.jpg | pear salad
File:Indian Sweet Dessert Peda in a white bone china plate.jpg | peda
File:Red Pepper Jelly (1962318754) (cropped).jpg | pepper jelly
File:Chinese Chilli Beef.JPG! | pepper steak
File:Ananaspaj.jpg | pineapple pie
File:Fog Eater Cafe - April 2023 - Sarah Stierch 04.jpg~ | poached eggs
File:Beetroot Poriyal from Tamilnadu.jpg | beetroot poriyal; beetroot thoran
File:ポークステーキ.jpg! | pork steak
File:Prawn Biryani, Hyderabad.jpg! | prawn biryani
File:BrezelnSalz02 (cropped).JPG | pretzel
File:LEMON PULIHORA.JPG | pulihora; nimmakaya pulihora
File:2019.01.18 LCHF Food, Washington, DC USA 09636 (46775349382).jpg | pumpkin cake
File:Pumpkin Cranberry Orange Walnut Muffins.jpg | pumpkin muffin
File:Ragi Dosa Mumbai.jpg | ragi dosa
File:Chewy Vegan Oatmeal Raisin Cookies (5580608975).jpg | raisin cookie
File:Dosa (9736481825).jpg | rava dosa; onion rava dosa
File:2019 Khao yam mixed.jpg | rice salad
File:Sunday roast lamb Cock Inn Henham Essex England 01.jpg! | roast lamb; leg of lamb
File:Roasted broccoli and peas on paratha - Massachusetts.jpg | roasted broccoli
File:Rum ball cookies.jpg | rum balls
File:Sausage roll - One Market, One Garden Brighton (cropped).jpg! | sausage roll
File:Mixed Schezwan Fried Rice - Noodles & Live Pasta - Avani Riverside Mall - Howrah 2016-10-10 0153.JPG | schezwan fried rice; fried rice; vegetable fried rice
File:Set Dosa.jpg | set dosa
File:Sukkto.jpg | shukto
File:02015 1208 Geräucherte Spezialitäten aus Podlachien.JPG! | smoked salmon
File:Spinach & artichoke dip.jpg | spinach dip
File:Cream of spinach soup (rotated).jpg | spinach soup
File:A Grelha at The Gun, Blackwall, London (3813191504).jpg | strawberry ice cream
File:Strawberry jam (home preservation).jpg | strawberry jam
File:Milkshake beverage strawberry drink-1021027.jpg | strawberry milkshake; strawberry shake
File:Erdbeer-Pudding-Kuchen 2013-04-01-2677.jpg | strawberry pie
File:European Solidarity Centre 2015 019.jpg | strawberry salad
File:Glass of strawberry smoothie (6828826294).jpg | strawberry smoothie
File:Blanc de volaille des Landes cropped.jpg! | stuffed chicken; stuffed chicken breast
File:Alberginia farcida d'arròs de verdures.jpg | stuffed eggplant; bharwa baingan
File:Pomidor dolması Azerbaijani cuisine.jpg | stuffed tomatoes
File:Kousa Mahshi.jpg | stuffed zucchini; zucchini boats
File:A tray of sweet potato fries.jpg | sweet potato fries
File:Steam arising from a sliced tamale pie.jpg! | tamale pie
File:Holi festive thandai.jpg | thandai
File:KHAJUR.JPG | thekua
File:Thukpa, Tibetan noodle in Osaka, Japan.jpg | thukpa
File:Tomato Chutney.jpg | tomato chutney; tomato thokku
File:Turkey and cranberry burger from Ingrid's in Whistler (12209834745).jpg! | turkey burger
File:One-Pot Turkey Chili Mac (32384324441).jpg! | turkey chili
File:Caesar Salat Schönebeck.jpg! | turkey salad
File:2021-06-26 11 56 57 Small ham, roast beef and turkey sandwiches at the Lawrence Road Presbyterian Church in Lawrence Township, Mercer County, New Jersey.jpg! | turkey sandwich
File:Vaanghi Baath.jpg | vangi bath
File:Gyujiru at Kunigami Village Industrial Festival 202601.jpg! | vegetable beef soup
File:Vegan Chickpea Cutlets (4041279764).jpg | vegetable cutlet; veg cutlet
File:Vegetable salad, Christmas Eve dinner in Brisbane, Australia, 2023.jpg | vegetable salad
File:Vegetable sandwiches.jpg | vegetable sandwich
File:Semia upma with capsicum.jpg | vermicelli upma; semiya upma
File:2014.04.13 Traditionelle Osterkirmes und Ostermarkt 2014 im Sanoker Freilichtmuseum.JPG | walnut cake
File:Bean soup with tomatoes and red peppers.jpeg | white bean soup
File:Xacuti-2.jpg! | xacuti; chicken xacuti
File:Chia jars with bleuberries (Unsplash).jpg | yogurt parfait; parfait
File:Ana-segota-418568.jpg | zucchini noodles
File:Jhunka Bhakri Marathi Food by Dr. Raju Kasambe DSCN0221 (7).jpg | zunka
"""
# More photos of the dishes people search for most, so that a page of results is not one photo repeated.
MORE = """
fried rice | Cha-han (Fried Rice) (2732233562).jpg | Chaulafan.jpg
palak paneer | Cottage cheese in spinach sauce.jpg | Cottage cheese in spinach gravy(palak paneer).jpg
biryani | Arabian Camel Meat Biryani.JPG | Achari Biryani.JPG | A Biryani.jpg | Biryani chicken.JPG | Biryani and Raita.jpg
dal | Daal after Tadka Pulse Soup India.jpg | Dal Fry.JPG | Daal Look.JPG | Dal Fry (15295329183).jpg | Dal Fry Recipe In Dhaba Style From Indian Cuisine By Sonia Goyal.jpg | Makke ki Roti with dal fry and paneer tikka masala.jpg
sambar | IMG-20210314-WA0010.jpg
chana masala | Chana masala (5727362126).jpg | Black channa and luchi Rayagada Odisha 08.jpg
dosa | Astoria dosai.jpg | Chicken masala dosa.jpg
idli | A plate of Idly and Vadai.JPG | Breakfast (6090558570).jpg | "Idly".jpg | An idly show.jpg
upma | Bambino Upma.jpg | Broken rice upma & coconut chutney.jpg | Bowl of delicious upma (6005013773).jpg
pilaf | Cactus pilaf (5869236121).jpg | Jalolobod samovar oshi.jpg | A Golden fried rice at Lunchbox.jpg
aloo gobi | Aloo gobi.jpg | Aaloo Gobhi.JPG | Aaloo Gobi (Cauliflower with potato) (887168235).jpg | Aalu gobi fry.jpg
paratha | An aestheticTandoori Parata.jpg | A Tandoori Parata.jpg
kheer | Biscuit Kheer.JPG | Birthday wali kheer.jpg | Banana Kheer Recipe - A Perfect Fasting Dessert Recipe By Sonia Goyal.jpg
chocolate cake | 00 Chocolate Cake.jpg | 020211219 151114 Christmas market in Sanok.jpg | 001 Portuguese cuisine - Brigadeiro chocolate cake in Portugal.jpg | Belgian Chocolate Fudge Cake - Caffè Nero 2025-09-05.jpg | Chocolate Brownie Fudge Cake - Costa Coffee 2026-11-01.jpg | Chocolate cake - be Ehud Kenan.jpg
pound cake | Lemon drizzle and coconut and lime cake Copped Hall rackets court Epping Essex England.jpg | 004 1024x944.jpg | 2020-04-23 19 15 16 Freshly baked pound cake in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg | 2020-04-24 15 40 35 A slice of pound cake in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg
cheesecake | 01787jfMilka Crem Products Philippine Carabao Science City Munozfvf 18.JPG | 1963 mandarin cheese cake with stamp.jpg
chocolate chip cookie | 109 365 - Double Choc Chip Cookies (6343791094).jpg
sugar cookie | 3523.Сахарное печенье со вкусом апельсина «Mini orange cookies» вес.2,1кг Зарканд.jpg | 5-25-2025 Earl grey cookies with extra orange rind - 003.jpg
chocolate brownie | Chocolate brownies without table.jpg
neapolitan pizza | Kitchen 17 Vegan Sausage Deep Dish.jpg | Delicious Pizza (38940998455).jpg | 2023-03-14 18 37 17 A vegetarian pizza pie on Pi Day 2023 along Aquetong Lane in the Mountainview section of Ewing Township, Mercer County, New Jersey.jpg | 2023-03-14 18 37 34 A half vegetarian, half sausage and pepperoni pizza pie on Pi Day 2023 along Aquetong Lane in the Mountainview section of Ewing Township, Mercer County, New Jersey.jpg
spaghetti aglio e olio | Bacon and maitake mushroom spaghetti (6362929143).jpg | Aglio e olio e prezzemolo.jpg | Seafood linguine at the White Hart Inn, Moreton, Essex, England - Fujifilm Superia 200 emulation.jpg
penne alla vodka | 236wikimangia2008.jpg
bolognese sauce | Barbecue spaghetti.jpg | 5213Baliuag Bulacan Landmarks during the 2020 coronavirus pandemic 07.jpg
salad | 13-01-19-kichererbsensalat-23.jpg | 13-09-01-kochtreffen-wien-Bi-frie-089.jpg | 10 minute Recipe for a Healthy Garden Salad.jpg
fruit salad | Abeguf.JPG
tomato soup | Basil and Organic Tomato Soup.jpg | Cream of Tomato Soup.JPG | Cream of Tomato Soup with Brie Toast.jpg
vegetable soup | 500px photo (31315987).jpeg | Chestnut and Mushroom soup Central Bar & Kitchen Subscription Rooms Stroud Gloucestershire England.jpg
chow mein | Beef and chicken chow mein.JPG | Buff Chow mein.jpg | Buff Chow Mein.jpg | 202408191910 IMG 1996.jpg
omelette | 2707796094 1b7a69b430.jpg | 06211jfPulilan Calumpit Bulacan Roadfvf 01.JPG | 2014-365-67 Special Omelette Randall House (13005188685).jpg
pancake | Abby's favourite food 2013-11-09 02-50.jpg | American panecakes.jpg
muffin | 2013. Фестиваль славянской культуры в Донецке 209.jpg | Almond quinoa muffins (42460411234).jpg
bread | Bread (997629937).jpg | Bread (998662720).jpg | JP 日本 Japan 沖繩 OKINAWA 那霸 Naha 安里 Asato Hewitt Resort Naha Okinawa Hotel restaurant 自助早餐 breakfast buffet food burger round bread February 2026 N13P 02.jpg
roast chicken | , feliz navidad.^ - panoramio.jpg | "Pollo al ast" y "patatas al ast", cocinado en asador rotatorio (España).jpg
fried chicken | American Penyet.jpg | Ayam goreng kalasan, sleman.jpg | Addendum Fried Chicken (5975971946).jpg | Ayam goreng McD Malaysia (2022).jpg
samosa | Aushak, sambosa, bulanee (4415940364).jpg | Beef Samosas (7558541924).jpg
hamburger | Dos hamburguesas caseras servidas con lechuga y tomate en Argentina.jpg | 20260916 Minsk Vasilki Burger.jpg | 20260916 Minsk Vasilki Burger (22407).jpg
taco | BBQ Mahi-Mahi Tacos.jpg | Birria taco at Barrio Comida, Durham.jpg | El Nutri Taco, Lents, Portland, Oregon, 2025 - 4.jpg
ice cream | 3 kuler iskrem ved Bilittkiosken på Toten.jpg | 2019-05-19 Stammtisch Augsburg - Heiße Liebe Eis.jpg
banana bread | Banana Bread (3943830081).jpg | 2020-05-10 01 24 50 A loaf of home-baked banana bread in the Dulles section of Sterling, Loudoun County, Virginia.jpg | Banana Bread (3283428347).jpg
chili con carne | Chili con carne (8085378954).jpg | Chili con carne (5123202867).jpg | Chili con carne (5034005470).jpg
french toast | 00 French Toast.jpg | Alibi Brunch (4360604057).jpg | A French Toast with Fruit jam and butter.jpg
raita | Aloo Ka Raita.JPG | Bathua Raita.JPG | Azur Afghan (Lyon) - raïta.jpg
vegetable curry | Aunt Yoke Ling's Vegetable Curry (2874458745).jpg | Midnight curry with mixed Goan spices and vegetables pan-stirred.jpg | Mixed vegetable curry 1.jpg
paneer butter masala | Shahi Butter Paneer.jpg | Matar Paneer 2.jpg | Kadai Paneer - Mohali 2016-08-06 8215.JPG | Kadai Paneer the Indian recipe.jpg
matar paneer | Matar Paneer - Mohali 2016-08-07 8547.JPG | Matar Paneer 3.jpg
kadai paneer | Green pepper Kadai paneer.jpg | Kadai Paneer - Mohali 2016-08-06 8215.JPG | Kadai Paneer (15913018051).jpg | Kadai Paneer the Indian recipe.jpg
paneer tikka | Assorted Indian Barbecue.jpg | Bawarchi Paneer Tikka.jpg | Dishoom Paneer Tikka.jpg
kadai chicken | Aunt Lay Leong's Curry Chicken.jpg | Bhuna curry bowl.jpg | Butter Chicken (2446546141).jpg | 2020-02-22 20 57 16 Butter chicken in tomato sauce with fenugreek at Karma Modern Indian in Washington, D.C.jpg
butter chicken | Butter Chicken 0000x0000 0.jpg | A shot of butter chicken masala.jpg | Butter Chicken 1.jpg
chicken tikka masala | Chicken Tikka Masala 2.JPG | Chicken Tikka Masala @ Indian's Food @ Annecy (38894403364).jpg
gajar ka halwa | Carrot Halwa 03062015.jpg | Carrot Halwa 1.jpg | Carrot Halwa - Woodlands Indian Restaurant - Muscat, Oman - DSC 0005.jpg
poha | Aloo Poha with Sing.jpg | Aloo Poha.JPG | Avalakki.jpg
baingan bharta | Baigan ( Brinjal ) Bharta.jpg | Baigan Bhurta.JPG | Baingan Bharta.JPG | Baigan Bharta.jpg
malai kofta | MalaiKofta.jpg | Malai Koftha.jpg | Malai kofta.jpg
bhindi masala | Bhinda (Gujarati style okra curry) at Prashad, Bradford.jpg | Bhindi masala6B28F933-2AD2-4AD5-8D5D-7105F119C55F.jpg | Bhindi masala (49657981033).jpg
cupcake | 2010 Brown Bomber Cupcake.jpg | 30 Days of Gratitude- Day 15 (6347253194).jpg | 500px photo (192476401).jpeg
apple pie | Apple cranberry pie ready to eat, November 2008.jpg | 2015-365-319 Someone Has to Eat Apple Pie And Bacon! (22637981938).jpg | 2026-03-14 10 22 08 An apple pie on Pi Day 2026 in Westampton Township, Burlington County, New Jersey.jpg | 2026-03-14 10 31 07 An apple pie with a small slice removed on Pi Day 2026 in Westampton Township, Burlington County, New Jersey.jpg
aloo tikki | Allo tikki with a cup of Coffee!.JPG
murukku | Chakli in a bowl.jpg | Chakali.JPG
fajita | Chicken Fajita.JPG | Chicken fajita platter, Lone Star Texas Grill, Windsor, Ontario, 2025-06-14 02.jpg
shawarma | Chicken Shawarma on a Stick.jpg
dal makhani | Creamy Lentils (Dal Makhani) (2239000538).jpg
dum aloo | Dum Aloo Kashmiri.jpg
frittata | -2019-01-14 Bacon and Mushroom Frittata, Cromer.JPG | -2019-10-27 Potato & onion frittata, Cromer.JPG
fruitcake | 12 10 fruit cake out of pan (4190976493).jpg | Raspberry cake mug of tea at Hatfield Heath Festival 2023 darker.jpg
manchurian | Cryspy gobi manchuri.jpg | Dry Gobi Manchurians.JPG | Gobhimanchori.JPG
haleem | Bombay Haleem.JPG
oatmeal raisin cookie | 2020-04-13 19 48 38 The bottom of a homemade oatmeal chocolate chip cookie in the Dulles section of Sterling, Loudoun County, Virginia.jpg | 2026-06-14 16 33 35 Oatmeal raisin cookie in Westampton Township, Burlington County, New Jersey.jpg
pasta salad | Bowtie pasta salad bowl.jpg
peanut butter cookie | Peanut butter cookies, September 2009.jpg | 2006-June-26-Peanut-Butter-Cookies-Uncooked.JPG
pesarattu | Grean gram dosa.jpg | MLA Pesarattu.JPG
ras malai | Angor rasmalai 02.jpg | Food-Rosomalai.jpg
ravioli | At New York City 2023 150.jpg
sarson da saag | Makka di roti sarso ka saag with makkhan.jpg | Makki di Roti Te Sarson Da Saag.jpg
puliyogare | Puliyogare Or Tamarind Rice.jpg
lentil soup | An Aesthetic Green Gram Sambar.jpg | Moong Dal for stuffing in Paratha.jpg
fish fry | 081223 fried fish.JPG | A deep fried Rou fish এটা ভজা ৰৌ মাছ.jpg
rasam | Hot Lime Soup.jpg
achappam | Achappam - അച്ചപ്പം 01.JPG | Achappam - അച്ചപ്പം 02.JPG
aloo methi | Oriya charchari 2.jpg | Oriya charchari.jpg
aloo palak | Aloo Palak potato.jpg | Aloo Baigan Palak Sabzi.jpg
aloo paratha | Aaloo prantha.jpg | Aho ji nashta kijie.jpg
apple cake | 0149 Dutch Apple Kuchen - Dutch Apple Kuchen.JPG | 0152 Dutch Apple Kuchen - Dutch Apple Kuchen, Sanok 2013.JPG | 2018-08-25 Norfolk apple Traybake cake, Trimingham (1).JPG
apple fritter | Frittelle di Mele.jpg
avocado toast | Avo toast melbourne (cropped).jpg
baked sweet potato | Baked Cinnamon Sweet Potatoes (30863441397).jpg | Baked potato, baked sweet potato, and steamed kale.jpg
balushahi | Badhusha.JPG
banana cake | Banana cake slices.jpg
banana chips | 2020-06-10 16 34 44 Banana chips from Giant in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg | 2020-06-10 16 38 39 Banana chips from Giant in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg
banana fritter | Banana empanada.jpg | Banana Fritters (441310640).jpg
banana muffin | Banana Wheat Germ Muffins (140490523).jpeg | Banana muffins (3473936544).jpg
banana pancake | Banana Chocolate Pancake.jpg
bean dip | Bean dip and tortilla chips.jpg
bean soup | 13-bean Soup.jpg | 5-Ingredient Black Bean and Salsa Soup - 50383797901.jpg
bebinca | Bebinca, doce de Goa.jpg
beef curry | Beef curry1.jpg | Beef Rendang..JPG | Bengali Beef curry.jpg
beet salad | Beautiful Beet salad (5045983811).jpg | Beet and blue cheese salad - 2021-11-20 - Sarah Stierch.jpg
bhatura | Bhatura.jpg | Bhaturaaaaa.jpg
boondi raita | Boondi Raita.jpg | Boondi Raita.JPG
broccoli salad | Broccoli salad.jpg | Anchovies, broccoli, and carrots on mixed greens, with olive oil and black pepper - Massachusetts.jpg
burrito bowl | Cascabel - October 2022 - Sarah Stierch 05.jpg | Los Gallitos - October 31 2022 - Sarah Stierch 04.jpg | Mayan Fusion - April 2023 - Sarah Stierch 04.jpg
buttermilk pie | Buttermilk Pie.jpg
cabbage soup | 02022 0015 La soupe aux choux.jpg | 020260319 Golden Collagen Cabbage Soup.jpg
caramel popcorn | 2019-10-13 15 20 51 A sample of Trail’s End Caramel Corn in the Dulles section of Sterling, Loudoun County, Virginia.jpg | Candied popcorn bliss bombs.jpg
carrot soup | Carrot ginger soup with sesame oil garnish.jpg | Carrot ginger soup.jpg
cheese bread | 2020-04-29 21 41 04 Domino's stuffed cheesy bread in the Dulles section of Sterling, Loudoun County, Virginia.jpg
cheese scone | -2020-04-29 Manchego cheese and chive scones, Trimingham (2).JPG | Cheese Scones (8339592882).jpg
cheese soup | Beer cheese soup 1.jpg | Beer cheese soup.jpg
chicken cutlet | Chicken Cutlet deep fried.jpg | Chicken cutlets 10.jpg
chicken noodle soup | 2021-07-04 22 38 20 A bowl of spicy Thai chicken soup in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg | 07994 chicken soup, with egg noodles, Sanok.JPG
chicken nugget | 2022-04-13 19 17 09 Chicken nuggets from Chick-fil-A at the Wingate by Wyndham hotel in Chantilly, Fairfax County, Virginia.jpg | Chicken Nuggets.jpg
chicken roll | Chicken wrap 2.jpg | Crispy Chick'n Caesar Wrap.jpg
chicken sandwich | 2015 0929 Chinny's broodje kerrie kip.jpg
chicken skewer | 9152Photos taken during 2020 coronavirus pandemic in Baliuag 27.jpg | 9152Photos taken during 2020 coronavirus pandemic in Baliuag 29.jpg
chicken stew | Chicken stew, Kolkata street food.jpg
chickpea salad | 13-01-19-kichererbsensalat-29.jpg | 13-01-19-kichererbsensalat-30.jpg | Autumn Chickpea Salad (3986173540).jpg
chili mac | Chili mac prepared with spaghetti.jpg | Chili mac.jpg
chocolate chip muffin | 02116jfMuffins in Philippinesfvf 04.jpg | 02116jfMuffins in Philippinesfvf 01.jpg
chocolate cookie | 2021-12-18 07 05 06 A powdered chocolate cookie in the Dulles section of Sterling, Loudoun County, Virginia.jpg | 2020-03-16 09 50 54 A chocolate cookie in Ewing Township, Mercer County, New Jersey.jpg
chocolate cupcake | 2020-08-06 06 28 30 Cupcake with chocolate frosting and sprinkles in the Dulles section of Sterling, Loudoun County, Virginia.jpg | 2020-08-06 06 27 50 Cupcake with chocolate frosting and sprinkles in the Dulles section of Sterling, Loudoun County, Virginia.jpg
chocolate ice cream | A Cup of Chocolate Ice Cream from dinner meal.jpg | 2019-09-21 16 28 10 Chocolate gelato from The Chocolatorium along Old Mill Road in the East Arlington section of Arlington, Bennington County, Vermont.jpg
chocolate milkshake | 2020-03-25 15 08 40 A McDonald's chocolate milk shake with the whipped cream removed in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg
chocolate muffin | 18. Februar 2018 Faschingsdienstag, Sanok 001.JPG
chocolate tart | Carol's Chocolate Pie with decorative web and spiders.jpg | Chikalicious chocolate tart, April 2009.jpg
club sandwich | Brucciani's club sandwich.jpg | City Centre Club Sandwich for room service at Holiday Inn Qingdao City Centre (20191004082448).jpg
coconut cream pie | Coconut cream pie.jpg | Coconut cream pie (4344931695).jpg
coconut rice | Coconut Rice - Easythaiger 2026-04-21.jpg
corn chowder | Charred Nebraska Corn Chowder.jpg | Cheesy Corn Chowder soup.jpg
corn dog | 2019-11-26 22 35 39 A State Fair Brand Classic Corn Dog cut in two in the Franklin Farm section of Oak Hill, Fairfax County, Virginia.jpg
corn soup | Corn cream soup.jpg | Corn soup in Tokyo.jpg
couscous salad | Tomato & Couscous Salad - The Canopy 2025-08-03.jpg
crab dip | Baked crab dip (2).jpg | Crab dip and old bay chips.jpg
crab salad | Crab and smoked kippers on lettuce, with mango vinaigrette and black pepper - Massachusetts.jpg
cucumber raita | Cucumber and Tomato Raita (cropped).jpg
double ka meetha | Double ka meetha 2.jpg
egg biryani | Biryani with hard‐cooked eggs.jpg
egg fried rice | HK WC 灣仔 Wan Chai 譚臣道 Thomson Road 大同大廈 Tai Tung Building shop 陶源酒家 Sportful Garden Seafood Restaurant food November 2026 N13P 40 肉粒炒飯 fried rice.jpg
egg sandwich | 20240705 雞蛋馬鈴薯沙拉三明治的切面.jpg | Beef and Egg Sandwich.jpg | BELT sandwich 1.jpg
fafda | Fafda.JPG
fish biryani | Fish Biryani.JPG | King Fish Biryani.jpg | Pakistani Fish Biryani.JPG
fish soup | Aljotta. Step In Qrendi, Malta.jpg
fish taco | 2012-366-149 Tacos Round One (7293074880).jpg | 2016.09.06 Intersectionality in the Future, Washington, DC USA 3057 (29519263385).jpg
fruit pizza | Fruit pizza.jpg | Pizza 22 cm Moscow 02.jpg
garlic naan | Butter Garlic Naan.jpg
ghevar | GhevarRajasthaniSweet.jpg | Ghewar (cropped).jpg
ginger tea | Ginger Tea (Adrak wali Chai).jpg
gobi paratha | Phoolgobhi Parantha.JPG | Stuffed Parantha (North Indian cuisine).jpg
granola bar | 2016-07-21-Muesliriegel-6150.jpg | CNC milled granola bar? (39195161512).jpg
grilled fish | 01 Food in Gran Canaria - fish and seafood mixed grill plate.jpg
grilled vegetables | BBQ (4684935289).jpg | Barbecue 10.JPG
hot and sour soup | 20260310 Zelenopark (90314).jpg
ice cream cake | Beer Pretzel Ice Cream Cake (25951516940).jpg
idli upma | Idly upma 02.jpg
kalakand | Kalakand of Salem.jpg
kashmiri pulao | Kashmiri pulao (cropped).JPG | Kashmiri Pulao at a restaurant in Hyderabad.jpg
khandvi | Khandavi - 2.jpg | Khandavi 01.JPG | Khandvi (10497367994).jpg
kosambari | Lentils Vegetables salad.jpg
lamb chops | Birkenhead Tavern 20250725-123139.jpg
lamb stew | Bone-in Irish lamb stew made with -guiness and red wine 骨つきラム入り、-ギネス と赤ワインで煮込んだアイリッシュシチュー -stpatricksday -聖パトリックの日.jpg | Lamb stew - Massachusetts.jpg
lemon cake | -2021-08-07 Lemon and Sultana iced sponge cake, Trimingham, Norfolk (2).JPG | -2021-08-07 Lemon and Sultana iced sponge cake, Trimingham, Norfolk (3).JPG
lemon cookie | 2009-05-29 Lemon cookies on a round plate.jpg | Francescano al limone.JPG
lemon curd | Crème de citron (2 pots).jpg
lentil salad | Lentil salad (29308018298).jpg | Kabocha Lentil Salad (45603480082).jpg
macaroni salad | 5594Photos taken 2020 coronavirus pandemic Baliuag, Bulacan 17.jpg
manchow soup | ManchaoSoup HomeMade Mumbai.jpg | Manchow soup - Indo-Chinese cuisine.jpg
meat pie | 100 0832.JPG
methi paratha | Methi ki roti (10497062934).jpg | Methi parantha.JPG | Methi Paratha by Fatima.jpg
missi roti | Missi Roti.jpg | Punjabi Missi Roti.JPG
moong dal halwa | Moong daal ka halwa the super king of sweets.JPG | Moong Dal Halwa - Mohali 2016-08-07 9124.JPG
noodle salad | Khauk swe thoke.jpg
obbattu | Indian Sweet flatbread.jpg
orange chicken | Orange chicken (16018067800).jpg | Orange chicken (4363046795).jpg
oreo cake | Cookies & Cream Cake - Trading Post Coffee Roasters 2026-03-27.jpg
paneer bhurji | Paneer burji.jpg | Paneer Capsicum Bhurji.JPG
paneer paratha | Paneer Paratha.jpg
papaya salad | Blue crab papaya salad, Ban-kru-eed, Rayong.jpg
pasta primavera | Pasta primavera (1) (cropped).jpg | POLLO PESTO PRIMAVERA (27230443866).jpg
peanut butter fudge | Overhead Photo of Peanut Butter Fudge (22767275637).jpg
pear salad | Pear and blue cheese salad at Café Divine (14415352734).jpg
pepper steak | Food 青椒牛肉, 胖子小吃, 八德店, 台北 (20775053708).jpg | Food 青椒牛肉, 鵝肉川, 台北 (25168678306).jpg
poached eggs | -2019-07-11 Poached egg with watercress on toast, Cromer.JPG
prawn biryani | Prawn Biryani.jpg | Prawns biriyani.JPG
pulihora | Pulihora-leman rice.jpg
pumpkin cake | 2019.01.18 LCHF Food, Washington, DC USA 09638 (32952138168).jpg
pumpkin muffin | Pumpkin muffin (31373163026).jpg
ragi dosa | Ravi dosa.jpg | Special Ragi Masala Dosa.JPG
raisin cookie | Cookies (4122537305).jpg
rava dosa | GntRavvaDosa.jpg | Rava Dosa 1.jpg
rice salad | Bean Rice Salad.jpg | Rice salad (3513765313).jpg
roast lamb | -2022-03-08 Lamb Rump, Carrot purée, dauphinoise potatoes, rosemary and mint jus, Trimingham, Norfolk.JPG | A roast lamb dinner at Black Horse Inn, Nuthurst West Sussex England.jpg
roasted broccoli | Ground beef, roasted broccoli, green beans, and cherry tomatoes - Massachusetts.jpg
rum balls | Flickr - cyclonebill - Romkugle (1).jpg
sausage roll | HK Tung Chung Station bakery shop 03 breads Oct-2012.JPG
schezwan fried rice | Schewan Rice-Diu-DSC004.jpg
set dosa | Tasty Set Dosa.jpg
shukto | Bengali Sukto by be hungry.jpg
smoked salmon | Asparagus with salmon.jpg
strawberry jam | -2023-09-01 Stawberry Jam Preparation, Trimingham (1).jpg
strawberry salad | Salad with strawberries.jpg | Strawberry salad.jpg
strawberry smoothie | Smoothie de melón y fresa (6882954646).jpg | Strawberry and lemon smoothie (14430283996).jpg
stuffed chicken | Blanc de volaille des Landes.jpg | Chicken dinner stuffed stuffing.jpg
stuffed eggplant | Albergínia farcida (2).jpg | Albergínies farcides estil "papoutsaki".jpg
stuffed tomatoes | A serving of various dolmas.jpg
stuffed zucchini | Kusa Mahshi a la Toledano.jpg | Полнети тиквици.jpg
sweet potato fries | Baked Sweet Potato Fries With Rosemary and Parmesan - 8420845814.jpg | Day 086 (5625416139).jpg
tamale pie | Tamale pie close-up 1.jpg | Tamale pie close-up 2.jpg
thandai | Holi Special Thandai.jpg
thukpa | Chicken Thukpa.jpg | Egg Thukpa - Noodles served in soup (8903437478).jpg
turkey chili | One-Pot Turkey Chili Mac-4 (32506162505).jpg
turkey salad | Gemischter Salat mit Putenbruststücken.JPG
turkey sandwich | 6 inch Subway turkey sandwich - September 2022 - Sarah Stierch.jpg
vegetable beef soup | Mmm...veggie beef soup (4320521264).jpg | Vegetable beef barley soup.jpg
vegetable cutlet | Vegetable cutlets with cabbage.jpg
vermicelli upma | Semiya Upma 1.jpg | Semiya upma.jpg | Semiya Upma.jpg
white bean soup | Beskidische Bohnensuppe 2015.JPG | Collard Greens and White Bean Soup.jpg
yogurt parfait | Masusten errezeta.jpg | Parfaits at Harvest Table - February 2023 - Sarah Stierch.jpg
zucchini noodles | Burrata with zucchini spaghetti, Johannisberg.jpg | Low-Carb Zoodles with Bolognese.jpg
"""
MEAT = re.compile(r"\b(chicken|beef|lamb|mutton|pork|bacon|ham|sausage|pepperoni|speck|kip|seafood|shrimps?|prawns?|fish|salmon|tuna|turkey|steaks?|meat|tigerrejer)\b", re.I)
API = {"action": "query", "format": "json", "formatversion": 2}


def ask(site, **query):
    request = urllib.request.Request(f"https://{site}/w/api.php?{urllib.parse.urlencode({**API, **query})}",
                                     headers={"User-Agent": "CookMate/1.0 (local recipe website)"})
    for _ in range(6):
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(request, timeout=30) as reply:
                answer = json.load(reply)
            if "error" not in answer:
                return answer.get("query", {})
            time.sleep(8)  # "too busy" comes as a normal answer
        except urllib.error.HTTPError as error:
            if error.code != 429:
                raise
            wait = int(error.headers.get("Retry-After") or 30)
            print("Wikimedia asks to wait", wait, "seconds")
            time.sleep(wait)
        except OSError:  # the internet connection is gone for a moment
            time.sleep(20)
    raise SystemExit("Wikimedia keeps refusing. Try again later.")


def plain(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())[:80]


def main():
    dishes = {}
    for line in DISHES.strip().splitlines():
        article, _, names = line.partition("|")
        article = article.strip()
        shows, article = {"!": "meat", "~": "egg"}.get(article[-1], ""), article.rstrip("!~").strip()
        own = [] if article.startswith("File:") else [re.sub(r"\(.*?\)", "", article).strip().lower()]
        names = own + [n.strip() for n in names.split(";") if n.strip()]
        dishes[names[0]] = {"names": names, "shows": shows, "article": article, "file": article[5:] if article.startswith("File:") else None}
    articles = [dish["article"] for dish in dishes.values() if not dish["file"]]
    first_photo = {}
    for i in range(0, len(articles), 50):
        found = ask("en.wikipedia.org", titles="|".join(articles[i:i + 50]), redirects=1, prop="pageimages",
                    piprop="name", pilicense="free", pilimit=50)
        renamed = {r["from"]: r["to"] for step in ("normalized", "redirects") for r in found.get(step, [])}
        files = {p["title"]: p["pageimage"] for p in found["pages"] if "pageimage" in p}
        for article in articles[i:i + 50]:
            name = article
            while name in renamed:
                name = renamed[name]
            first_photo[article] = files.get(name)
    more = {name: files for name, *files in (line.split(" | ") for line in MORE.strip().splitlines())}
    for dish in dishes.values():
        dish["files"] = [f.replace(" ", "_") for f in [dish.pop("file") or first_photo.get(dish["article"]), *more.pop(dish["names"][0], [])] if f]
    assert not more, f"MORE has a name that no dish starts with: {list(more)}"
    known = sorted({f for dish in dishes.values() for f in dish["files"]})
    cache = Path(tempfile.gettempdir()) / "cookmate-photos.json"  # so that a second try continues where the first one stopped
    details = json.loads(cache.read_text("utf-8")) if cache.exists() else {}
    known = [f for f in known if f not in details]
    for i in range(0, len(known), 20):
        found = ask("en.wikipedia.org", titles="|".join("File:" + f for f in known[i:i + 20]), prop="imageinfo",
                    iiprop="url|extmetadata", iiurlwidth=960, iiextmetadatafilter="Artist|LicenseShortName")
        for page in found["pages"]:
            if "imageinfo" in page:
                info = page["imageinfo"][0]
                meta = {k: plain(str(v["value"])) for k, v in info.get("extmetadata", {}).items()}
                details[page["title"][5:].replace(" ", "_")] = {
                    "image": info["thumburl"].partition("?")[0], "page": info["descriptionurl"],
                    "credit": ", ".join(filter(None, (meta.get("Artist"), meta.get("LicenseShortName"))))}
        cache.write_text(json.dumps(details), "utf-8")
    photos, missing = [], []
    for dish in dishes.values():
        article = dish.pop("article")
        # Many photos of samosa or curry show meat, and their file name says so.
        found = [details[f] for f in dish.pop("files") if f in details and (dish["shows"] == "meat" or not MEAT.search(f.replace("_", " ")))]
        photos.append({**dish, "photos": found}) if found else missing.append(article)
    Path(__file__).with_name("photos.json").write_text(json.dumps(photos, ensure_ascii=False, indent=0), "utf-8")
    print(len(photos), "photos. No free photo for:", ", ".join(missing))


if __name__ == "__main__":
    main()
