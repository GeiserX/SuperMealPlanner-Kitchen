# Usage

Say the wake word, then one of these sentences. Capitals, accents and punctuation do not matter, and you can
add "please" or "por favor".

A sentence is a command only when the whole sentence is one. Everything else goes to the chef.

## Cooking

| To | English | Spanish |
|---|---|---|
| Open a recipe | "Cook the baked hake", "Let's make lentil stew", "Open the recipe for hake" | "Cocina la merluza", "Vamos a hacer lentejas", "Abre la receta de merluza" |
| Open the only dish of a meal | "Cook dinner" | "Cocina la cena" |
| Next step | "Next", "Next step", "Continue", "Go on" | "Siguiente", "Siguiente paso", "Continúa", "Sigue" |
| Previous step | "Previous step", "Back", "Go back" | "Paso anterior", "Anterior", "Atrás", "Vuelve atrás" |
| Go to a step | "Step 3", "Go to step three", "Third step" | "Paso 3", "Ve al paso tres", "Tercer paso" |
| Hear it again | "Repeat", "Say that again", "What step am I on?" | "Repite", "Otra vez", "¿En qué paso estoy?" |
| Hear the ingredients | "Ingredients", "What do I need?" | "Ingredientes", "¿Qué necesito?" |

"Cook" and "cocina" open today's dishes. Part of the name is enough, said in the order of the name: "baked hake"
or "hake" for "Baked hake with potatoes". With any other word, such as "without nuts" or "for six", the request goes
to the chef. When two dishes match, it names them and opens neither. A dish that is not on today's menu goes to the chef.

## The day

| To | English | Spanish |
|---|---|---|
| Hear one meal | "What's for dinner?", "What is for lunch today?", "What are we eating tonight?" | "¿Qué hay para cenar?", "¿Qué hay de comida?", "¿Qué cenamos hoy?" |
| Hear every meal still to come today | "What's on the menu today?", "What do we eat today?" | "Menú de hoy", "¿Qué comemos hoy?" |
| Hear today's tasks | "Tasks", "What are today's tasks?", "What do I have to do today?" | "Tareas de hoy", "¿Qué tareas hay hoy?", "¿Qué tengo que hacer hoy?" |

## The screen

| To | English | Spanish |
|---|---|---|
| Go to the first screen and close the recipe | "Home", "Go home", "Close the recipe" | "Inicio", "Vuelve al inicio", "Cierra la receta" |
| Close the chef's answer | "Back", "Stop", "Cancel", "Never mind", "Thanks" | "Atrás", "Para", "Cancela", "Olvídalo", "Gracias" |

"Back" and "atrás" close the chef's answer when one is on screen. Without an answer they go to the previous step.

## Timers

Home Assistant runs the timers, in the words it knows. Some of them:

| To | English | Spanish |
|---|---|---|
| Start | "Set a timer for ten minutes", "Set a 5 minute timer for pasta" | "Pon un temporizador de 10 minutos" |
| Ask | "How much time is left on the timer?" | "¿Cuánto tiempo queda para el temporizador?" |
| Cancel | "Cancel the timer" | "Cancela el temporizador" |

A timer sentence that Home Assistant does not know goes to the chef.

## The chef

Ask anything else: "Can I use cod instead?", "Next week, can we have fish?", "¿Puedo congelar las lentejas?".

- The question is on the screen at once. With a voice that streams, you hear "One moment" while the chef thinks.
- When the chef asks something, such as "Yes or no?", the microphone opens again. Answer without the wake word.
  With a recipe open, "next", "back", "repeat", "step 3" and "ingredients" still work. Every other sentence goes to
  the chef until you answer, also "go on" and "continue", which can mean yes. After about a minute, all commands
  work again.
- After two minutes without an answer it stops waiting. The answer then comes in Telegram, in the chat where the bot
  answers your spoken questions.
