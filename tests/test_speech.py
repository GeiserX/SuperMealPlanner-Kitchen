"""Whole sentences only, in both languages."""

import pytest

from custom_components.supermealplanner_kitchen.speech import (
    MEALS,
    WORDS,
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
        ("bake hake with potato", ["hake"]),
        ("la merluza", ["merluza"]),
        ("MERLUZA AL HORNO", ["merluza"]),
        ("merlusa", ["merluza"]),
        ("beet root", ["beet"]),
        ("tomato", ["soup", "salad"]),  # never a guess
        ("tomatoes soup", ["soup"]),
        ("rice", ["rice"]),  # the whole name of one
        ("chicken rice", ["rice-chicken"]),
        ("cake", []),
        ("the", []),
        ("something with fish", []),
        ("hake tomorrow", []),
        ("hake without potatoes", []),
        ("baked hake with potatoes for six", []),
        ("merluza al horno con patatas sin sal", []),
    ],
)
def test_dishes(said: str, found: list[str]) -> None:
    assert find_dishes(said, DISHES) == found


def test_cook_a_dish_and_the_word_recipe() -> None:
    assert understand("Cook the baked hake recipe", "en").dish == "the baked hake"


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
