"""What the kitchen understands and says, in English and Spanish.

A sentence is a command only when the whole of it is one, so "next week can we have fish" is not
"next". Accents, capitals and punctuation do not count. No Home Assistant import here.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations

WORDS = {
    "en": {
        "one_moment": "One moment.",
        "slow": "The chef is still thinking. The answer will be in Telegram.",
        "down": "I can't reach the chef right now.",
        "unpaired": "SuperMealPlanner has to be paired again in Home Assistant.",
        "unavailable": "I can't reach SuperMealPlanner right now.",
        "not_found": "I can't find that recipe.",
        "no_recipe": "No recipe is open. Say cook and the name of the dish.",
        "last_step": "That was the last step.",
        "first_step": "This is the first step.",
        "no_step": "This recipe has {total} steps.",
        "no_steps": "This recipe has no steps.",
        "no_ingredients": "I don't have the ingredients of this recipe.",
        "step": "Step {n} of {total}. {text}",
        "ingredients": "You need: {items}.",
        "meal": "{meal}: {dishes}.",
        "no_meal": "There is nothing on today's menu for that.",
        "nobody": "Nobody eats that at home today.",
        "no_more_meals": "There are no more meals today.",
        "tasks": "Today: {items}.",
        "task": "at {at}, {text}",
        "no_tasks": "There are no tasks today.",
        "which": "Today there is {dishes}. Say cook and the full name.",
        "okay": "Okay.",
        "and": "and",
    },
    "es": {
        "one_moment": "Un momento.",
        "slow": "El chef sigue pensando. La respuesta estará en Telegram.",
        "down": "Ahora no puedo hablar con el chef.",
        "unpaired": "Hay que volver a vincular SuperMealPlanner en Home Assistant.",
        "unavailable": "Ahora no puedo conectar con SuperMealPlanner.",
        "not_found": "No encuentro esa receta.",
        "no_recipe": "No hay ninguna receta abierta. Di cocina y el nombre del plato.",
        "last_step": "Ese era el último paso.",
        "first_step": "Este es el primer paso.",
        "no_step": "Esta receta tiene {total} pasos.",
        "no_steps": "Esta receta no tiene pasos.",
        "no_ingredients": "No tengo los ingredientes de esta receta.",
        "step": "Paso {n} de {total}. {text}",
        "ingredients": "Necesitas: {items}.",
        "meal": "{meal}: {dishes}.",
        "no_meal": "No hay nada para eso en el menú de hoy.",
        "nobody": "Hoy nadie come eso en casa.",
        "no_more_meals": "Hoy no quedan más comidas.",
        "tasks": "Hoy: {items}.",
        "task": "a las {at}, {text}",
        "no_tasks": "Hoy no hay tareas.",
        "which": "Hoy hay {dishes}. Di cocina y el nombre completo.",
        "okay": "Vale.",
        "and": "y",
    },
}
MEALS = {
    "en": {
        "breakfast": "Breakfast",
        "lunch": "Lunch",
        "side": "Salad",
        "snack": "Snack",
        "dinner": "Dinner",
    },
    "es": {
        "breakfast": "Desayuno",
        "lunch": "Comida",
        "side": "Ensalada",
        "snack": "Merienda",
        "dinner": "Cena",
    },
}


def lang(language: str | None) -> str:
    """The language this file has words for: Spanish, else English."""
    return "es" if (language or "").lower().startswith("es") else "en"


def say(language: str, key: str, **values: object) -> str:
    """One of our sentences."""
    return WORDS[language][key].format(**values)


def listed(language: str, items: Iterable[str]) -> str:
    """Join as "a", "a and b" or "a, b and c"."""
    *first, last = items
    return f"{', '.join(first)} {WORDS[language]['and']} {last}" if first else last


def normal(text: str) -> str:
    """Lower case, no accents, no punctuation, single spaces: "¡El paso 3!" is "el paso 3"."""
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    plain = re.sub(r"['’]", "", plain)  # "what's" is "whats"
    return " ".join(re.sub(r"[^\w\s]", " ", plain).split())


@dataclass(frozen=True)
class Command:
    """A sentence that is a kitchen command."""

    action: str
    step: int | None = None  # for `step`, from 0
    meal: str | None = None  # for `menu`; None is every meal still to come
    dish: str = ""  # for `cook`, as it was said


NUMBERS = {
    "en": "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty",
    "es": "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce "
    "quince dieciseis diecisiete dieciocho diecinueve veinte",
}
ORDINALS = {
    "en": "first second third fourth fifth sixth seventh eighth ninth tenth",
    "es": "primer segundo tercer cuarto quinto sexto septimo octavo noveno decimo",
}
# "step to" and "step for" are what speech to text often writes for 2 and 4
SLIPS = {
    "en": {"to": 2, "too": 2, "for": 4, "won": 1, "free": 3, "ate": 8},
    "es": {"un": 1, "una": 1},
}
_NUMBER = {
    code: {word: n for n, word in enumerate(words.split())} | SLIPS[code]
    for code, words in NUMBERS.items()
}
_ORDINAL = {
    code: {word: n for n, word in enumerate(words.split(), 1)} for code, words in ORDINALS.items()
}
_ORDINAL["es"] |= {"primero": 1, "tercero": 3}
MEAL_WORDS = {
    "en": {
        "breakfast": "breakfast",
        "lunch": "lunch",
        "salad": "side",
        "snack": "snack",
        "dinner": "dinner",
        "supper": "dinner",
        "tonight": "dinner",
    },
    "es": {
        "desayuno": "breakfast",
        "desayunar": "breakfast",
        "desayunamos": "breakfast",
        "comida": "lunch",
        "almuerzo": "lunch",
        "almorzar": "lunch",
        "almorzamos": "lunch",
        "merienda": "snack",
        "merendar": "snack",
        "merendamos": "snack",
        "cena": "dinner",
        "cenar": "dinner",
        "cenamos": "dinner",
        "ensalada": "side",
    },
}
POLITE = {
    "en": (
        r"(?:ok|okay|please|hey|and|now|um|uh|er|so|well|alright|all right|sorry)",
        r"(?:please|now|thanks|thank you)",
    ),
    "es": (
        r"(?:vale|ok|por favor|oye|y|ahora|eh|bueno|pues|venga|a ver|perdona)",
        r"(?:por favor|ahora|gracias)",
    ),
}
# "Can you repeat that?" is a command. "Can you make the stew without salt?" is for the chef.
ASKING = {"en": r"(?:can|could) you ", "es": r"(?:me )?(?:puedes|podrias) "}
# "Done, next" is "next". "Is breakfast done?" is not "breakfast".
FINISHED = {"en": r"(?:im )?done ", "es": r"(?:ya esta|listo|hecho) "}
_COMMANDS = {
    "en": {
        "next": [
            r"(?:go to |(?:show|read|tell) (?:me )?|(?:whats|what is) )?(?:the )?next(?: step| one)?",
            r"go on|continue|carry on|move on|keep going|forward|go forward|whats next|what is next|what next",
        ],
        "previous": [
            r"(?:go (?:back )?to |(?:show|read|tell) (?:me )?|(?:whats|what is|what was) )?"
            r"(?:the )?previous(?: step| one)?"
        ],
        "back": [r"(?:go |step )?back(?: one step| a step)?|one step back"],
        "repeat": [
            r"(?:repeat|read)(?: that| it| the step| this step)?(?: again)?",
            r"(?:say|read) (?:(?:that|it) )?again|again|pardon|come again",
            r"what (?:was|is) (?:that|it|the step)(?: again)?",
            r"(?:what|which) step (?:am i|are we) on|current step",
        ],
        "step": [
            r"(?:(?:go|jump|skip|back|go back) to |(?:show|read|tell) (?:me )?)?(?:the )?"
            r"step (?:number )?(?P<n>\w+)",
            r"(?:(?:go|jump|skip|back|go back) to |(?:show|read|tell) (?:me )?)?(?:the )?"
            r"(?P<nth>\w+) step",
        ],
        "ingredients": [
            r"(?:(?:show|show me|read|read me|tell me|list|whats|what are|what is) )?"
            r"(?:the )?(?:list of )?ingredients(?: again)?",
            r"what (?:ingredients )?(?:do i|do we) need|what ingredients are there",
            r"(?:whats|what is) in (?:it|this|(?:this|the) recipe)",
        ],
        "tasks": [
            r"(?:(?:show|show me|read|read me|tell me|whats|what are) )?"
            r"(?:(?:the|my|our|todays) )?(?:tasks|chores|to do list)(?: for)?(?: today)?",
            r"what (?:do i|do we) have to do(?: today)?",
            r"(?:(?:do i|do we) have |are there )?any (?:tasks|chores)(?: for)?(?: today)?",
            r"what tasks (?:are there|do i have|do we have)(?: today| for today)?",
        ],
        "menu": [
            r"(?:whats|what is|what are we (?:having|eating)|what (?:do|will) we (?:have|eat))"
            r"(?: there)? for (?:the )?(?P<meal>\w+)(?: today| tonight)?",
            r"(?:(?:whats|what is|show me|show|tell me) )?(?:(?:the|todays|tonights) )?"
            r"(?P<meal>breakfast|lunch|salad|snack|dinner|supper)(?: today| tonight)?",
            r"what (?:are we (?:having|eating)|do we (?:have|eat)|is there to eat) "
            r"(?P<meal>tonight)",
            r"what (?:are we (?:having|eating)|do we eat)(?: today)?|(?:whats|what is there) to eat"
            r"(?: today)?",
            r"(?:(?:whats|what is|show me|show|tell me) )?(?:on )?(?:(?:the|todays) )?menu"
            r"(?: for)?(?: today)?",
            r"(?:whats|what is) (?:the )?next meal",
        ],
        "home": [
            r"(?:go |take me |back |go back )?(?:to )?(?:the )?home(?: screen| page)?",
            r"(?:go (?:back )?to )?(?:the )?main screen|(?:close|exit)(?: the)?(?: recipe)?",
            r"stop cooking|finish cooking|im done cooking",
        ],
        "dismiss": [
            r"stop|cancel|never ?mind|dismiss|thanks|thank you|(?:close|hide) (?:the )?answer"
        ],
        "cook": [
            r"(?:(?:lets|i want to|i would like to|id like to|im going to|we are going to) )?"
            r"(?:cook|make|prepare) (?P<dish>.+)",
            r"(?:start )?(?:cooking|making|preparing) (?P<dish>.+)",
            r"(?:(?:open|show|show me|read|start|go to) )?(?:the )?recipe (?:for|of) (?P<dish>.+)",
            r"(?:open|show me|start) (?P<dish>.+) recipe",
        ],
    },
    "es": {
        "next": [
            r"(?:(?:pasa|ve|vamos|ir|pasar) al |(?:(?:cual es|dime|lee|leeme|muestrame) )?el )?"
            r"(?:siguiente|proximo)(?: paso)?|que paso (?:sigue|viene|toca)(?: despues)?",
            r"(?:el )?paso siguiente|adelante|avanza|avanzar|continua|continuar|sigue|seguir",
            r"que (?:sigue|viene)(?: despues)?|(?:y )?que mas",
        ],
        "previous": [
            r"(?:(?:ve|vuelve|volver|vamos|ir) al |(?:(?:cual es|cual era|dime|lee|leeme) )?el )?"
            r"(?:paso )?anterior",
            r"(?:(?:ve|vuelve|volver|vamos|ir) al |el )?anterior paso",
        ],
        "back": [
            r"(?:(?:ve|vete|vuelve|volver|ir|vamos) )?(?:un paso )?(?:para |hacia )?atras",
            r"(?:vuelve|volver)(?: un paso)?",
        ],
        "repeat": [
            r"(?:repite|repetir|repiteme|lee|leeme)(?: eso| (?:el|este) paso)?"
            r"(?: otra vez| de nuevo)?",
            r"repitelo|otra vez|de nuevo|dilo (?:otra vez|de nuevo)|que has dicho|como has dicho",
            r"(?:me )?lo repites(?: otra vez)?|repetirlo|como",
            r"(?:en |por )?que paso (?:estoy|estamos|voy|vamos)|paso actual",
        ],
        "step": [
            r"(?:(?:ve|vuelve|volver|salta|pasa|vamos|ir) al |(?:(?:dime|lee|leeme|muestra|muestrame"
            r"|ensename) )?el )?paso (?:numero )?(?P<n>\w+)",
            r"(?:(?:ve|vuelve|volver|salta|pasa|vamos|ir) al |(?:(?:dime|lee|leeme|muestra|muestrame"
            r"|ensename) )?el )?"
            r"(?P<nth>\w+) paso",
        ],
        "ingredients": [
            r"(?:(?:dime|lee|leeme|muestra|muestrame|ensename|cuales son|que son) )?"
            r"(?:los |la lista de )?(?:los )?ingredientes(?: otra vez)?",
            r"que (?:ingredientes )?(?:necesito|necesitamos|hace falta|hacen falta|lleva)"
            r"(?: esto| esta receta| la receta| este plato)?",
        ],
        "tasks": [
            r"(?:(?:dime|lee|leeme|muestra|muestrame|ensename|cuales son) )?(?:las |mis )?tareas"
            r"(?: de| para)?(?: hoy)?",
            r"que (?:tareas )?(?:hay|tengo|tenemos)(?: que hacer| para)? hoy(?: que hacer)?",
            r"que tareas (?:hay|tengo|tenemos)|que (?:hay|tengo|tenemos) que hacer",
            r"(?:hay|tengo|tenemos) (?:alguna )?tareas?(?: para)?(?: hoy)?",
        ],
        "menu": [
            r"que (?:hay|tenemos|toca)(?: hoy| esta noche)?(?: para| de)? (?:la |el )?(?P<meal>\w+)"
            r"(?: hoy| esta noche)?",
            r"que (?:vamos a )?(?P<meal>desayunar|almorzar|merendar|cenar|desayunamos|almorzamos"
            r"|merendamos|cenamos)(?: hoy| esta noche)?",
            r"(?:(?:cual es|dime|ensename|muestrame) )?(?:la |el )?"
            r"(?P<meal>desayuno|comida|almuerzo|merienda|cena|ensalada)(?: de)?(?: hoy| esta noche)?",
            r"que (?:(?:hay|tenemos|toca) (?:hoy )?(?:de|para) comer|comemos|vamos a comer)(?: hoy)?",
            r"que (?:hay|toca) hoy",
            r"(?:(?:cual es|que hay en|dime|ensename|muestrame) )?(?:el )?menu(?: de)?(?: hoy)?",
            r"cual es la (?:siguiente|proxima) comida",
        ],
        "home": [
            r"(?:(?:ve|vuelve|volver|vamos|ir) )?(?:al |a la )?(?:pantalla de |pantalla )?"
            r"(?:inicio|principal)",
            r"(?:cierra|cerrar|salir)(?: de)?(?: la receta)?|(?:deja|dejar) de cocinar",
        ],
        "dismiss": [
            r"para|cancela|cancelar|dejalo|olvidalo|nada|no importa|basta|gracias|muchas gracias",
            r"(?:cierra|quita|oculta) la respuesta",
        ],
        "cook": [
            r"(?:(?:vamos a|quiero|voy a|empieza a|empezar a) )?"
            r"(?:cocinar|cocina|preparar|prepara|hacer|haz) (?P<dish>.+)",
            r"(?:(?:abre|abrir|muestra|muestrame|ensename|pon|ponme|lee|dame) )?(?:la )?receta "
            r"(?:de |del |para )?(?P<dish>.+)",
        ],
    },
}
_COMPILED = {
    code: [(action, re.compile(p)) for action, patterns in table.items() for p in patterns]
    for code, table in _COMMANDS.items()
}


def _bare(text: str, language: str) -> str:
    """The sentence without "please", "ok" and the like around it, unless it is only that."""
    head, tail = POLITE[language]
    return re.sub(rf"^(?:{head} )+(?=\w)|(?<=\w)(?: {tail})+$", "", text)


def understand(text: str, language: str) -> Command | None:
    """The kitchen command a whole sentence is, or None. `cook` still needs a dish of today."""
    said = _bare(normal(text), language)
    if command := _command(said, language):
        return command
    command = _command(_after(ASKING, said, language), language)
    if command and command.action != "cook":
        return command
    command = _command(_after(FINISHED, said, language), language)
    return command if command and command.action == "next" else None


def _after(start: dict[str, str], said: str, language: str) -> str:
    """The rest of a sentence that starts so, or nothing."""
    match = re.match(start[language], said)
    return _bare(said[match.end() :], language) if match else ""


def _command(said: str, language: str) -> Command | None:
    for action, pattern in _COMPILED[language]:
        if (match := pattern.fullmatch(said)) is None:
            continue
        got = match.groupdict()
        if action == "step":
            word = got.get("n")
            if word is not None:
                number = _NUMBER[language].get(word)
            else:
                word = got["nth"] or ""
                number = _ORDINAL[language].get(word)
            if digits := re.fullmatch("([0-9]{1,3})(?:st|nd|rd|th|o|a|er)?", word):
                number = int(digits[1])
            if number is None:
                continue
            return Command(action, step=number - 1)
        if action == "menu" and got.get("meal"):
            if (meal := MEAL_WORDS[language].get(got["meal"])) is None:
                continue
            return Command(action, meal=meal)
        dish = (got.get("dish") or "").removesuffix(" recipe")
        dish = re.sub(r"^(?:the recipe (?:for|of)|la receta (?:del?|para)) ", "", dish)
        return Command(action, dish=dish)
    return None


# With a question of the chef open, these still move the recipe: hands are wet and the chef is slow.
MOVES = {"next", "previous", "back", "step", "repeat", "ingredients"}
# Unless the word can be the answer: "Shall I change it?" "Go on."
AGREES = {
    "en": {"go on", "continue", "carry on", "move on", "keep going", "forward", "go forward"},
    "es": {
        *("adelante", "avanza", "avanzar", "continua", "continuar", "sigue", "seguir"),
        *("que mas", "y que mas"),
    },
}


def moves(text: str, language: str) -> bool:
    """Whether it can only be about the recipe, also as the reply to a question of the chef."""
    command = understand(text, language)
    if command is None or command.action not in MOVES:
        return False
    said = _bare(normal(text), language)
    return not {normal(text), said, _after(ASKING, said, language)} & AGREES[language]


# By language: "un" is an article in Spanish and turns "salted" around in English
SMALL_WORDS = {
    "en": set("the a an of with and some my our today tonight todays".split()),
    "es": set("el la los las un una unos unas de del con y al en mi hoy".split()),
}


def _tokens(text: str, language: str) -> list[str]:
    return [w for w in normal(text).split() if w not in SMALL_WORDS[language]]


# Letters that sound the same: "rise" is "rice", "merlusa" is "merluza"
_SOUNDS = {
    "en": [("c(?=[ei])|z", "s")],
    "es": [("c(?=[ei])|z", "s"), ("ll", "y"), ("v", "b")],
}


def _key(words: list[str], language: str) -> str:
    """How the words sound, without plurals or spaces: "beet roots" is "beetroot"."""
    key = ""
    for word in words:
        for letters, sound in _SOUNDS[language]:
            word = re.sub(letters, sound, word)
        key += re.sub(r"(?<=\w{3})(?:es|e|s)$", "", word)
    return key


def _names(key: str, name: list[str], language: str) -> bool:
    """Whether it is a piece of the name, and not what the dish is without."""
    for i, j in combinations(range(len(name) + 1), 2):
        if _key(name[i:j], language) == key:
            without = name[i - 1 : i] in (["sin"], ["no"], ["without"]) or name[j : j + 1] == [
                "free"
            ]
            if not without:
                return True
    return False


def find_dishes(said: str, dishes: dict[str, str], language: str) -> list[str]:
    """The ids of the dishes ({id: name}) that `said` names: none, the one, or several.

    It has to be the name or an unbroken piece of it. Strict, because a wrong yes opens a recipe
    with what someone cannot eat, and a wrong no only asks the chef: "salad without nuts" is not
    "Salad without gluten with nuts", though every word of it is there.
    """
    words = _tokens(said, language)
    # "The recipe for four" is about people, not about the "Pizza four cheeses"
    if all(word.isdecimal() or any(word in table for table in _NUMBER.values()) for word in words):
        return []
    key = _key(words, language)
    names = {rid: _tokens(name, language) for rid, name in dishes.items()}
    exact = [rid for rid, name in names.items() if _key(name, language) == key]
    return exact or [rid for rid, name in names.items() if _names(key, name, language)]


def meal_word(said: str, language: str) -> str | None:
    """The meal in "cook dinner" or "cocina la cena"."""
    small = SMALL_WORDS[language] - MEAL_WORDS[language].keys()
    words = [w for w in normal(said).split() if w not in small]
    return MEAL_WORDS[language].get(words[0]) if len(words) == 1 else None
