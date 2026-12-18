"""Спільна схема пошуку Haviton: дерево тек і словник об'єктів (українською → англійські назви/синоніми).

Формат: тека → рядки «українська назва: english, synonyms». Покажчик кожного роз'єму розкладає свої записи
по цих теках; пошук спершу звужує теку, а вже в ній дивиться назви. Словник доповнюється сам (ШІ, вибір людини) —
доповнення зберігаються окремо, у налаштуваннях користувача.
"""

TREE: dict[str, list[str]] = {
    # ---------------------------------------------------------------- моделі: тварини
    "model/тварини/дикі/лісові": [
        "заєць: hare, rabbit, bunny, jackrabbit", "лисиця: fox", "вовк: wolf", "ведмідь: bear, grizzly",
        "їжак: hedgehog", "білка: squirrel", "олень: deer, stag, reindeer, elk, moose", "кабан: boar, wild pig",
        "борсук: badger", "бобер: beaver", "єнот: raccoon", "миша: mouse, mice", "щур: rat", "рись: lynx",
        "кріт: mole", "скунс: skunk", "опосум: opossum",
    ],
    "model/тварини/дикі/савана й джунглі": [
        "лев: lion", "тигр: tiger", "слон: elephant", "жирафа: giraffe", "зебра: zebra", "мавпа: monkey, ape, gorilla, chimp",
        "носоріг: rhino, rhinoceros", "бегемот: hippo, hippopotamus", "крокодил: crocodile, alligator",
        "леопард: leopard, jaguar, cheetah, panther", "кенгуру: kangaroo", "панда: panda", "коала: koala",
        "верблюд: camel", "лінивець: sloth",
    ],
    "model/тварини/дикі/полярні": ["пінгвін: penguin", "білий ведмідь: polar bear", "тюлень: seal", "морж: walrus"],
    "model/тварини/свійські": [
        "кіт: cat, kitten, kitty", "пес: dog, puppy, hound", "корова: cow, bull, cattle, calf", "кінь: horse, pony, stallion",
        "свиня: pig, piglet, hog", "вівця: sheep, lamb, ram", "коза: goat", "курка: chicken, hen, rooster, chick",
        "качка: duck, duckling", "гуска: goose", "осел: donkey", "кролик: rabbit, bunny", "індик: turkey",
        "хом'як: hamster", "папуга: parrot",
    ],
    "model/тварини/птахи": [
        "птах: bird", "сова: owl", "ворона: crow, raven", "орел: eagle, hawk, falcon", "голуб: pigeon, dove",
        "горобець: sparrow", "лелека: stork", "чапля: heron", "лебідь: swan", "фламінго: flamingo",
        "дятел: woodpecker", "чайка: seagull, gull", "синиця: tit, bluebird", "снігур: bullfinch", "павич: peacock",
    ],
    "model/тварини/водні": [
        "риба: fish", "акула: shark", "кит: whale", "дельфін: dolphin", "восьминіг: octopus", "краб: crab",
        "медуза: jellyfish", "черепаха: turtle, tortoise", "жаба: frog, toad", "рак: crayfish, lobster", "кальмар: squid",
    ],
    "model/тварини/комахи й дрібні": [
        "метелик: butterfly, moth", "бджола: bee, wasp, bumblebee", "мураха: ant", "павук: spider", "равлик: snail",
        "жук: beetle, bug, ladybug", "змія: snake, serpent", "ящірка: lizard, gecko", "черв'як: worm",
        "бабка: dragonfly", "кажан: bat",
    ],
    "model/тварини/фантастичні": [
        "дракон: dragon, wyvern", "єдиноріг: unicorn", "чудовисько: monster, creature, beast", "слиз: slime, blob",
        "привид: ghost, spirit", "скелет: skeleton", "зомбі: zombie", "демон: demon, devil", "гриф: griffin, gryphon",
        "фенікс: phoenix",
    ],
    # ---------------------------------------------------------------- персонажі
    "model/персонажі/люди": [
        "людина: human, person, man, woman, character", "хлопчик: boy, kid, child", "дівчинка: girl", "бабуся: grandma, old woman, granny",
        "дідусь: grandpa, old man", "селянин: farmer, peasant, villager", "лицар: knight, paladin", "воїн: warrior, soldier, fighter",
        "чарівник: wizard, mage, sorcerer, witch", "король: king, queen, prince, princess", "пірат: pirate",
        "ніндзя: ninja", "торговець: merchant, trader, shopkeeper", "космонавт: astronaut", "поліцейський: police, cop",
        "лікар: doctor, nurse", "кухар: chef, cook",
    ],
    "model/персонажі/фентезі": [
        "гоблін: goblin", "орк: orc", "ельф: elf", "гном: dwarf, gnome", "тролль: troll", "фея: fairy, pixie",
        "робот: robot, android, mech", "прибулець: alien",
    ],
    # ---------------------------------------------------------------- рослини
    "model/рослини/дерева": [
        "дерево: tree", "ялинка: pine, fir, spruce, conifer, christmas tree", "береза: birch", "дуб: oak",
        "клен: maple", "пальма: palm", "верба: willow", "яблуня: apple tree", "сосна: pine", "мертве дерево: dead tree, bare tree",
        "пень: stump, tree stump", "колода: log, trunk",
    ],
    "model/рослини/кущі й трави": [
        "кущ: bush, shrub, hedge", "трава: grass, grass tuft", "квітка: flower, flowers, tulip, rose, daisy, sunflower",
        "папороть: fern", "кактус: cactus", "гриб: mushroom, toadstool", "очерет: reed, cattail", "лопух: burdock, leaf",
        "ліана: vine, ivy",
    ],
    "model/рослини/овочі й фрукти": [
        "морква: carrot", "яблуко: apple", "капуста: cabbage", "гарбуз: pumpkin", "картопля: potato", "буряк: beet",
        "груша: pear", "вишня: cherry", "банан: banana", "полуниця: strawberry", "кукурудза: corn", "помідор: tomato",
        "диня: melon, watermelon", "виноград: grape, grapes",
    ],
    # ---------------------------------------------------------------- природа
    "model/природа/каміння": [
        "камінь: rock, stone, boulder", "скеля: cliff, rock formation", "галька: pebble, pebbles", "кристал: crystal, gem",
    ],
    "model/природа/рельєф": ["гора: mountain, hill", "острів: island", "печера: cave", "вулкан: volcano"],
    "model/природа/вода": ["річка: river", "озеро: lake, pond", "водоспад: waterfall", "фонтан: fountain", "криниця: well"],
    # ---------------------------------------------------------------- будівлі
    "model/будівлі/житло": [
        "будинок: house, home, cottage, cabin, hut", "хата: hut, cottage", "замок: castle, fortress", "вежа: tower",
        "палац: palace", "намет: tent", "іглу: igloo", "нора: burrow, den",
    ],
    "model/будівлі/господарські": [
        "сарай: barn, shed", "млин: mill, windmill", "курник: coop, chicken coop", "колодязь: well", "паркан: fence",
        "ворота: gate", "міст: bridge", "склад: warehouse", "маяк: lighthouse", "кузня: forge, blacksmith",
    ],
    "model/будівлі/місто": [
        "магазин: shop, store", "церква: church, temple, chapel", "школа: school", "лікарня: hospital",
        "хмарочос: skyscraper, building", "вулиця: street, road", "ліхтар: street lamp, lamp post", "лавка: bench",
        "зупинка: bus stop",
    ],
    "model/будівлі/частини": [
        "двері: door", "вікно: window", "стіна: wall", "дах: roof", "сходи: stairs, staircase, ladder", "колона: column, pillar",
        "арка: arch",
    ],
    # ---------------------------------------------------------------- меблі й побут
    "model/меблі": [
        "стіл: table, desk", "стілець: chair, stool", "диван: sofa, couch", "ліжко: bed", "шафа: wardrobe, cabinet, closet",
        "полиця: shelf, bookshelf", "комод: dresser, chest of drawers", "крісло: armchair", "лампа: lamp",
        "килим: rug, carpet", "дзеркало: mirror", "камін: fireplace", "піч: stove, oven",
    ],
    "model/побут/кухня": [
        "тарілка: plate, dish", "чашка: cup, mug", "каструля: pot, pan, saucepan", "чайник: kettle, teapot",
        "пляшка: bottle", "банка: jar", "кошик: basket", "відро: bucket, pail", "ніж: knife", "ложка: spoon, fork",
        "холодильник: fridge, refrigerator",
    ],
    "model/побут/речі": [
        "скриня: chest, treasure chest", "ящик: crate, box", "бочка: barrel", "мішок: sack, bag", "книга: book",
        "годинник: clock", "свічка: candle", "ліхтар: lantern, torch", "ключ: key", "лист: letter, envelope",
        "мапа: map", "картина: painting, picture frame", "іграшка: toy, teddy", "м'яч: ball", "парасоля: umbrella",
        "рюкзак: backpack",
    ],
    # ---------------------------------------------------------------- предмети гри
    "model/предмети/скарби": [
        "монета: coin", "золото: gold, gold bar, ingot", "діамант: diamond, gem, jewel", "корона: crown",
        "перстень: ring", "амулет: amulet, necklace", "зірка: star",
    ],
    "model/предмети/зброя й інструменти": [
        "меч: sword, blade", "щит: shield", "лук: bow, crossbow", "стріла: arrow", "сокира: axe", "молот: hammer",
        "спис: spear", "палиця: staff, wand, stick", "лопата: shovel", "кирка: pickaxe", "пилка: saw", "граблі: rake",
        "вудка: fishing rod", "бомба: bomb", "пістолет: pistol, gun", "гвинтівка: rifle",
        "булава: mace, flail, club, morning star", "кинджал: dagger, knife blade", "зброя: weapon, weapons",
        "обладунок: armor, armour, helmet",
    ],
    "model/предмети/їжа": [
        "хліб: bread, loaf", "сир: cheese", "торт: cake", "піца: pizza", "м'ясо: meat, ham", "яйце: egg", "мед: honey",
        "цукерка: candy, sweet", "морозиво: ice cream",
    ],
    "model/предмети/зілля й магія": [
        "зілля: potion, flask, elixir", "сувій: scroll", "руна: rune", "портал: portal", "кристал магії: magic crystal",
        "серце: heart", "аптечка: health pack, medkit",
    ],
    # ---------------------------------------------------------------- транспорт
    "model/транспорт/наземний": [
        "машина: car, vehicle", "вантажівка: truck", "автобус: bus", "трактор: tractor", "віз: cart, wagon",
        "велосипед: bicycle, bike", "мотоцикл: motorcycle", "поїзд: train, locomotive", "танк: tank",
    ],
    "model/транспорт/водний": ["човен: boat, rowboat", "корабель: ship, sailboat", "пліт: raft", "підводний човен: submarine"],
    "model/транспорт/повітряний": [
        "літак: airplane, plane, jet", "гелікоптер: helicopter", "ракета: rocket, spaceship, spacecraft",
        "повітряна куля: hot air balloon", "дирижабль: airship",
    ],
    # ---------------------------------------------------------------- текстури
    "texture/земля": [
        "трава: grass, lawn", "ґрунт: ground, soil, dirt, mud", "пісок: sand, desert", "сніг: snow", "лід: ice",
        "гравій: gravel", "листя: leaves, forest floor, moss", "болото: swamp, mud",
    ],
    "texture/камінь": ["камінь: stone, rock, cobblestone", "скеля: cliff, rock face", "мармур: marble", "бруківка: paving, pavement, cobble"],
    "texture/будівельні": [
        "цегла: brick, bricks", "плитка: tiles, tile", "бетон: concrete, asphalt", "штукатурка: plaster, stucco",
        "дах: roof, roofing, shingles", "черепиця: roof tiles",
    ],
    "texture/дерево": ["дерево: wood, planks, timber, bark", "паркет: parquet, wood floor", "кора: bark"],
    "texture/метал": ["метал: metal, steel, iron, rust, rusty", "золото: gold metal"],
    "texture/тканина": ["тканина: fabric, cloth, carpet, wool", "шкіра: leather"],
    "texture/вода": ["вода: water", "лава: lava, magma"],
    # ---------------------------------------------------------------- небо
    "sky/день": ["ясне небо: clear sky, sunny, blue sky", "хмари: cloudy, clouds, overcast"],
    "sky/вечір": ["захід: sunset, evening, dusk", "схід: sunrise, dawn"],
    "sky/ніч": ["ніч: night, stars, moon, starry"],
    # ---------------------------------------------------------------- музика й звуки
    "sound/музика": [
        "спокійна музика: calm music, peaceful, relaxing, ambient music", "весела музика: happy music, cheerful, upbeat",
        "напружена музика: tense music, suspense, danger", "таємнича музика: mystery music, mysterious",
        "епічна музика: epic music, orchestral, battle music", "музика лісу: forest music", "казкова музика: fairy tale music, magical",
    ],
    "sound/природа": [
        "птахи: birds, birdsong, chirp", "вітер: wind", "дощ: rain", "гроза: thunder, storm", "вода: water, stream, river",
        "ліс: forest ambience", "море: sea, waves, ocean", "вогонь: fire, campfire, crackle",
    ],
    "sound/дії": [
        "кроки: footsteps, steps, walking", "стрибок: jump", "удар: hit, punch, impact", "постріл: shot, gunshot",
        "вибух: explosion, boom", "двері: door creak, door", "монета: coin, pickup, collect", "перемога: win, victory, success",
        "поразка: lose, fail, game over", "клік: click, button", "магія: magic, spell, sparkle", "сплеск: splash",
    ],
    "sound/голоси й тварини": [
        "гавкіт: bark, dog bark", "нявкання: meow", "кукурікання: rooster crow", "виття: howl, wolf howl",
        "рик: roar, growl", "сміх: laugh, laughter", "крик: scream, shout",
    ],
}

# Категорії самих бібліотек → наші теки (коли тегів замало, щоб звузити глибше)
LIB_CATEGORIES: dict[str, str] = {
    "animals": "model/тварини", "animals-pets": "model/тварини", "animal": "model/тварини", "creatures": "model/тварини",
    "people": "model/персонажі", "characters": "model/персонажі", "characters-creatures": "model/персонажі",
    "people-characters": "model/персонажі",
    "nature": "model/рослини", "nature-plants": "model/рослини", "plants": "model/рослини", "trees": "model/рослини/дерева",
    "rocks": "model/природа/каміння",
    "architecture": "model/будівлі", "buildings": "model/будівлі", "building": "model/будівлі",
    "furniture": "model/меблі", "furniture-home": "model/меблі", "decorative": "model/побут/речі",
    "props": "model/побут/речі", "food": "model/предмети/їжа", "food-drink": "model/предмети/їжа",
    "weapons": "model/предмети/зброя й інструменти", "weapons-military": "model/предмети/зброя й інструменти",
    "tools": "model/предмети/зброя й інструменти",
    "vehicles": "model/транспорт", "cars-vehicles": "model/транспорт", "transport": "model/транспорт",
    "industrial": "model/будівлі/господарські", "outdoor": "model/природа",
}

KIND_ROOT = {"models": "model", "textures": "texture", "hdris": "sky", "sounds": "sound"}
