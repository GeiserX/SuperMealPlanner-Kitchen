"""Whole sentences only, in both languages."""

from itertools import combinations

import pytest

from custom_components.supermealplanner_kitchen.speech import (
    MEALS,
    WORDS,
    _key,
    find_dishes,
    meal_word,
    normal,
    understand,
)

SAID = {
    "en": {
        "next": ["What's the next step?", "show me the next step", "move on", "um next", "alright next", "I'm done, next step",
                 "Next.", "next step", "Go to the next step, please", "OK, next", "continue"],
        "previous": ["What was the previous step?",
                 "Previous step", "go to the previous step"],
        "back": ["one step back",
                 "Back", "Go back."],
        "repeat": ["Can you repeat that?", "Sorry, what was that?", "say again", "What was that again?",
                 "Repeat", "Repeat that, please.", "Say that again", "What step am I on?"],
        "ingredients": ["Can you read the ingredients?", "What's in this recipe?",
                 "Ingredients", "What are the ingredients?", "What do I need?"],
        "menu": ["What's for salad?",
                 "What's for dinner?", "What is for lunch today?", "What are we eating tonight?",
                 "What's on the menu today?", "Today's menu", "What do we eat today?"],
        "tasks": ["Do I have any tasks today?", "any tasks today",
                 "Tasks", "What are today's tasks?", "What do I have to do today?"],
        "home": ["I'm done cooking", "Home", "Go home", "Close the recipe"],
        "dismiss": ["Stop", "Never mind", "Thanks"],
        "cook": ["Cook the baked hake", "Let's make lentil stew", "Open the recipe for hake"],
        "step": ["show me step 2", "go to the 2nd step", "1st step", "step free",
                 "Step 3", "Go to step three.", "third step", "step number 12"],
    },
    "es": {
        "next": ["¿Cuál es el siguiente paso?", "¿Qué paso sigue?", "eh siguiente", "Bueno, siguiente paso", "A ver, siguiente", "Ya está, siguiente",
                 "Siguiente", "¡Siguiente paso!", "Pasa al siguiente paso, por favor", "Continúa"],
        "previous": ["¿Cuál era el paso anterior?",
                 "Anterior", "Paso anterior", "Vuelve al paso anterior"],
        "back": ["Vuelve un paso atrás", "volver un paso",
                 "Atrás", "Vuelve atrás"],
        "repeat": ["¿Puedes repetir eso?", "¿Me lo repites?", "¿Cómo?",
                 "Repite", "Repítelo", "Otra vez", "¿En qué paso estoy?"],
        "ingredients": ["¿Qué lleva esto?",
                 "Ingredientes", "Dime los ingredientes", "¿Qué necesito?"],
        "menu": ["¿Qué tenemos para comer?", "¿Qué hay de ensalada?", "¿Cuál es la ensalada?",
                 "¿Qué hay para cenar?", "¿Qué hay hoy de comida?", "¿Qué cenamos hoy?",
                 "Menú de hoy", "¿Qué comemos hoy?", "¿Cuál es la cena?"],
        "tasks": ["¿Hay tareas hoy?", "¿Tengo alguna tarea hoy?",
                 "Tareas de hoy", "¿Qué tareas hay hoy?", "¿Qué tengo que hacer hoy?"],
        "home": ["Inicio", "Vuelve al inicio", "Cierra la receta"],
        "dismiss": ["Para", "Cancela", "Gracias"],
        "cook": ["Cocina la merluza", "Vamos a hacer lentejas", "Abre la receta de merluza"],
        "step": ["Muéstrame el paso 2", "léeme el paso 2", "paso 1º", "tercero paso",
                 "Paso 3", "Ve al paso tres", "Tercer paso", "paso número 12"],
    },
}  # fmt: skip


@pytest.mark.parametrize(
    ("language", "action", "said"),
    [(code, a, s) for code, table in SAID.items() for a, said in table.items() for s in said],
)
def test_commands(language: str, action: str, said: str) -> None:
    command = understand(said, language)
    assert command is not None
    assert command.action == action


@pytest.mark.parametrize(
    ("language", "said"),
    [
        ("en", "Next week, can we have fish?"),
        ("en", "Can we have fish next week"),
        ("en", "No"),
        ("en", "Yes"),
        ("en", "What is for dinner tomorrow?"),
        ("en", "What's for dessert?"),
        ("en", "What is the last step of making bread"),
        ("en", "Can I use cod instead?"),
        ("en", "Step back and think about the menu"),
        ("en", "first of all step outside"),
        ("en", "Can you use cod instead?"),
        ("en", "So what about dessert?"),
        ("en", "Is there any fish left?"),
        ("en", "Can you make the baked hake for six?"),
        ("en", "Can you make dinner?"),
        ("en", "Is step 3 done?"),
        ("en", "Done step 3"),
        ("en", "Open the oven"),
        ("en", "Start over"),
        ("en", "Show me tonight"),
        ("es", "Abre el horno"),
        ("es", "¿Puedes cambiar la cena?"),
        ("es", "¿Puedes hacer la merluza sin sal?"),
        ("es", "¿Ya está el paso 3?"),
        ("es", "¿Ya está listo el desayuno?"),
        ("es", "Bueno, no"),
        ("es", "¿Cómo hago el arroz?"),
        ("es", "La semana siguiente, ¿podemos comer pescado?"),
        ("es", "Siguiente semana pescado"),
        ("es", "No"),
        ("es", "Sí"),
        ("es", "¿Qué hay para cenar mañana?"),
        ("es", "¿Qué tareas hay mañana?"),
        ("es", "¿Puedo usar bacalao?"),
        ("es", "Para mañana quiero pescado"),
    ],
)
def test_not_a_command(language: str, said: str) -> None:
    assert understand(said, language) is None


@pytest.mark.parametrize(
    ("language", "said", "step"),
    [
        ("en", "step 1", 0), ("en", "step to", 1), ("en", "step for", 3), ("en", "fifth step", 4),
        ("en", "step zero", -1), ("es", "paso uno", 0), ("es", "paso veinte", 19),
        ("es", "el segundo paso", 1),
    ],
)  # fmt: skip
def test_step_numbers(language: str, said: str, step: int) -> None:
    assert understand(said, language).step == step


@pytest.mark.parametrize(
    ("language", "said", "meal"),
    [
        ("en", "what's for dinner", "dinner"), ("en", "what are we eating tonight", "dinner"),
        ("en", "what's the menu", None), ("es", "qué hay de cena", "dinner"),
        ("es", "qué hay de comida", "lunch"), ("es", "qué comemos", None),
        ("es", "qué desayunamos", "breakfast"),
    ],
)  # fmt: skip
def test_which_meal(language: str, said: str, meal: str | None) -> None:
    assert understand(said, language).meal == meal


DISHES = {
    "hake": "Baked hake with potatoes",
    "soup": "Tomato soup",
    "salad": "Tomato salad",
    "rice": "Rice",
    "rice-chicken": "Rice with chicken",
    "merluza": "Merluza al horno con patatas",
    "beet": "Beetroot",
}


@pytest.mark.parametrize(
    ("said", "found"),
    [
        ("the baked hake", ["hake"]),
        ("hake", ["hake"]),
        ("baked hake with potato", ["hake"]),
        ("la merluza", ["merluza"]),
        ("MERLUZA AL HORNO", ["merluza"]),
        ("merlusa", ["merluza"]),
        ("beet root", ["beet"]),
        ("tomato", ["soup", "salad"]),  # never a guess
        ("tomatoes soup", ["soup"]),
        ("rice", ["rice"]),  # the whole name of one
        ("chicken rice", []),
        ("cake", []),
        ("the", []),
        ("something with fish", []),
        ("hake tomorrow", []),
        ("hake without potatoes", []),
        # a wish is never swallowed by the name
        ("the hake no potatoes", []),
        ("merluza sin patatas", []),
        ("merluza sinpatatas", []),
        ("hake 2 potatoes", []),
        ("rice no chicken", []),
        ("chickpea rice", []),
        ("beef root", []),
        # how it sounds
        ("rise with chicken", ["rice-chicken"]),
        ("mer luza", ["merluza"]),
        ("merlusa al horno", ["merluza"]),
        ("baked hake with potatoes for six", []),
        ("merluza al horno con patatas sin sal", []),
    ],
)
def test_dishes(said: str, found: list[str]) -> None:
    language = "es" if found == ["merluza"] or "merluza" in said else "en"
    assert find_dishes(said, DISHES, language) == found


def test_cook_a_dish_and_the_word_recipe() -> None:
    assert understand("Cook the baked hake recipe", "en").dish == "the baked hake"
    assert understand("Cook the recipe for hake", "en").dish == "hake"
    assert understand("Prepara la receta de merluza", "es").dish == "merluza"


def test_meal_word() -> None:
    assert meal_word("the dinner", "en") == "dinner"
    assert meal_word("la cena", "es") == "dinner"
    assert meal_word("dinner for ten people", "en") is None


def test_both_languages_say_the_same_things() -> None:
    assert WORDS["en"].keys() == WORDS["es"].keys()
    assert MEALS["en"].keys() == MEALS["es"].keys()
    # a command's reply never ends in a question, which would open the microphone
    assert not [s for table in WORDS.values() for s in table.values() if s.endswith("?")]


def test_normal() -> None:
    assert normal("¡Qué hay, pues!  What's  UP?") == "que hay pues whats up"


NAMES = {
    "salad": "Ensalada con nueces",
    "chicken": "Chicken with peanuts",
    "salmon": "Baked salmon with potatoes",
    "lentils": "Guiso de lentejas con verduras",
    "gluten": "Pasta sin gluten",
    "soja": "Pollo con soja",
}


@pytest.mark.parametrize("name", NAMES.values())
@pytest.mark.parametrize("wish", ["no", "sin", "without", "sin nada de", "not", "2", "less", "mas"])
def test_a_wish_about_an_ingredient_never_opens_the_plain_recipe(name: str, wish: str) -> None:
    """Somebody may be allergic to it."""
    words = name.split()
    for i in range(1, len(words)):
        if wish == "sin" and words[i] in ("sin", "gluten"):
            continue  # that is the name itself
        said = " ".join([*words[:i], wish, *words[i:]])
        assert find_dishes(said, NAMES, "es") == find_dishes(said, NAMES, "en") == [], said


@pytest.mark.parametrize(
    ("said", "name"),
    [
        ("la ensalada sin nueces", "Ensalada sin gluten con nueces"),
        ("la ensalada sin nue ces", "Ensalada sin gluten con nueces"),
        ("la ensalada baja en nueces", "Ensalada baja en calorías con nueces"),
        ("la ensalada nonaranjas", "Ensalada de naranjas"),
        ("el guiso sinsalchichones", "Guiso de salchichones"),
        ("cuatro pizzas", "Pizza cuatro quesos"),
        ("arroz con pimientas", "Arroz con pimientos"),
        ("brownies, walnut free", "Gluten-free walnut brownies"),
        ("bars, no peanut butter", "No-bake peanut butter bars"),
        ("sushi with out salmon", "Inside-out salmon sushi"),
        ("2 banana pancakes", "2-ingredient banana pancakes"),
        ("one lentil chili", "One-pot lentil chili"),
        ("shrimp, hold the butter", "Old Bay butter shrimp"),
        ("salad with jam", "Roasted yam salad"),
        ("tart nonectarine", "Nectarine tart"),
        ("pear barley soup", "Pearl barley soup"),
        ("four", "Four cheese pizza"),
        ("para cuatro", "Pizza cuatro quesos"),
        ("2", "2-ingredient banana pancakes"),
        ("eggs", "Egg-free pancakes"),
        ("huevo", "Bizcocho sin huevo"),
    ],
)
def test_words_taken_from_the_name_do_not_make_it_the_name(said: str, name: str) -> None:
    assert find_dishes(said, {"x": name}, "es") == find_dishes(said, {"x": name}, "en") == []


@pytest.mark.parametrize("said", ["un-salted butter chicken", "un salted butter chicken"])
def test_an_english_un_is_not_an_article(said: str) -> None:
    assert find_dishes(said, {"x": "Salted butter chicken"}, "en") == []


def test_a_name_with_such_a_word_still_opens() -> None:
    assert find_dishes("la pasta sin gluten", NAMES, "es") == ["gluten"]


FOODS_EN = (
    "almond peanut walnut cashew hazelnut pistachio pecan chestnut nut egg milk cheese cream "
    "butter yogurt wheat gluten soy tofu sesame shrimp prawn crab lobster clam mussel oyster "
    "squid octopus fish cod hake tuna salmon sardine anchovy trout bass bream turkey chicken "
    "chickpea chicory duck beef beet veal lamb pork ham bacon sausage rice pasta noodle bread "
    "potato tomato carrot onion garlic leek celery pepper paprika chili cucumber courgette "
    "zucchini pumpkin squash spinach kale cabbage cauliflower broccoli lettuce rocket bean "
    "pea lentil corn mushroom olive caper lemon lime orange apple pear peach plum apricot "
    "cherry strawberry raspberry blueberry grape melon watermelon banana mango pineapple "
    "avocado coconut honey sugar salt vinegar mustard mayonnaise curry cumin cinnamon ginger "
    "parsley basil mint oregano thyme rosemary oat barley quinoa couscous bulgur risotto soup "
    "stew salad pie tart cake omelette "
)
FOODS_ES = (
    "almendra cacahuete nuez nueces anacardo avellana pistacho castana huevo leche queso nata "
    "mantequilla yogur trigo gluten soja tofu sesamo gamba langostino cangrejo langosta "
    "almeja mejillon ostra calamar pulpo pescado bacalao merluza atun salmon sardina anchoa "
    "boqueron trucha lubina dorada pavo pollo garbanzo pato ternera cordero cerdo jamon bacon "
    "salchicha arroz pasta fideo pan patata tomate zanahoria cebolla ajo puerro apio pimiento "
    "pimenton guindilla pepino calabacin calabaza espinaca kale col coliflor brocoli lechuga "
    "rucula alubia judia guisante lenteja maiz champinon seta aceituna alcaparra limon lima "
    "naranja manzana pera melocoton ciruela albaricoque cereza fresa frambuesa arandano uva "
    "melon sandia platano mango pina aguacate coco miel azucar sal vinagre mostaza mayonesa "
    "curry comino canela jengibre perejil albahaca menta oregano tomillo romero avena cebada "
    "quinoa cuscus risotto sopa guiso ensalada tarta tortilla habas hueso caldo pisto "
    "cocido carne crema "
)


@pytest.mark.parametrize(("language", "foods"), [("en", FOODS_EN), ("es", FOODS_ES)])
def test_two_foods_are_never_the_same_word(language: str, foods: str) -> None:
    assert [
        pair
        for pair in combinations(foods.split(), 2)
        if _key([pair[0]], language) == _key([pair[1]], language)
    ] == []
