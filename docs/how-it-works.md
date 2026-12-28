# How it works

SuperMealPlanner Kitchen turns a screen in the kitchen into a hands-free view of a
[SuperMealPlanner](https://github.com/GeiserX/SuperMealPlanner) household. You say a wake word, ask,
and the screen shows and speaks the answer.

It is one Home Assistant custom integration. There is no extra server and no extra container.

## The parts

| Part | What it does |
|---|---|
| SuperMealPlanner | The menu, the recipes, the tasks and the chef that answers open questions |
| Home Assistant | Runs the voice pipeline (speech to text, this agent, text to speech) and shows the panel |
| This integration | A conversation agent and a full-screen panel that share one state |
| A kiosk app on the device | Listens for the wake word, wakes the screen, plays the answer, shows the panel |

## One state, two ways in

The integration keeps one state per config entry: which view is on, which recipe is open, which step.
A spoken command and a tap on the panel call the same function, and every open panel gets the new state.

The panel talks to Home Assistant over its authenticated websocket. The SuperMealPlanner token stays in
Home Assistant and never reaches the browser.

### `supermealplanner_kitchen/subscribe`

`{"type": "supermealplanner_kitchen/subscribe", "entry_id"?: str}` sends a full state at once and again
after each change. Without `entry_id` it uses the only loaded entry.

```json
{
  "v": 1,
  "entry_id": "abc",
  "language": "en",
  "online": true,
  "view": "idle",
  "today": {
    "date": "2026-01-14",
    "meal": {
      "id": "dinner",
      "name": "Dinner",
      "from": "19:00",
      "until": "24:00",
      "dishes": [
        {
          "recipe": "hake-bake",
          "name": "Baked hake",
          "plates": [
            {"person": "alex", "name": "Alex", "kcal": 520, "lines": ["Hake 180 g", "Potato 200 g"]}
          ]
        }
      ],
      "say": "Baked hake"
    },
    "tasks": [{"at": "20:00", "kind": "thaw", "text": "Take the chicken out of the freezer"}]
  },
  "cook": {
    "recipe": "hake-bake",
    "name": "Baked hake",
    "step": 0,
    "steps": ["Heat the oven to 200 °C.", "Slice the potatoes."],
    "ingredients": ["Hake 360 g", "Potato 400 g"]
  },
  "answer": {"state": "thinking", "question": "Can I use cod?", "text": ""}
}
```

- `view` is `idle`, `cook` or `answer`.
- `today.meal`, `cook` and `answer` are `null` when there is none. `today` is `null` before the first read,
  but this version never sends that: Home Assistant loads the entry only after the first read.
- `today.meal` is the meal of the moment, or the next one. Meals with the same hours are one: the side salad
  is with the lunch. A meal that nobody eats at home is left out.
- `today.meal.say` is the name of a dish that "cook ..." opens for sure, or `null`. The panel suggests it when the
  meal has several dishes.
- `cook` stays set while an `answer` covers it.
- `answer.state` is `thinking`, `done` or `failed`.
- `online: false` keeps the last data on screen with a small notice. After midnight without the server,
  `today.meal` is `null` and `today.tasks` is empty, so yesterday's dinner is never shown as tonight's.

A subscription survives a reload of the entry: the panel gets `online: false` when it unloads and a full
state when it is back. While no entry is loaded, `subscribe` answers the error `not_found`, so ask again.

### `supermealplanner_kitchen/command`

`{"type": "supermealplanner_kitchen/command", "entry_id"?: str, "action": str, "recipe"?: str, "step"?: int}`

Actions: `home`, `cook` (with `recipe`), `next`, `previous`, `step` (with `step`, from 0), `dismiss`
(closes an answer and goes back to the view under it). `next` on the last step and `previous` on the first
do nothing.

Errors: `not_found` (no such entry or recipe), `unavailable` (the server does not answer), `no_recipe`
(no recipe is open), `no_step` (outside the recipe) and `no_steps` (the recipe has none).

## What answers what

1. **A question the chef asked is open** ("Yes or no?"): what you say goes to the chef, so a "yes" reaches it.
   With a recipe open, the commands that can only be about it (next, back, repeat, step 3, ingredients) still win.
   Home Assistant does not tell an agent when the microphone closes, so the question stays open for the time
   it takes to read it out and 45 seconds more, in that conversation only. A tap on the panel closes it.
2. **Kitchen commands** (next, back, repeat, step 3, ingredients, what is for dinner, today's tasks, cook
   this dish, stop, home): answered at once by this integration, without AI. The microphone stays closed.
3. **Timers**: handed to Home Assistant's own agent, which starts them on the device that heard you.
   Only its timer sentences: "turn off the light" goes to the chef.
4. **Everything else**: goes to the chef. The panel shows the question straight away, and the spoken
   reply starts with a short "One moment" when Home Assistant can stream it
   (the voice has to support streaming). When the answer ends in a question, the microphone opens again.

A command matches only when the whole sentence is a command. "Next week, can we have fish?" goes to the chef.

## What this does not do

- It does not hear the wake word, wake the screen or show timers. The kiosk app does that.
- It keeps one kitchen per Home Assistant.
- It does not store meals or health data. It holds the current day in memory.
- It has no address of its own. Whoever can open Home Assistant can open the panel.
