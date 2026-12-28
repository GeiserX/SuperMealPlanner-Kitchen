const panel = document.querySelector("supermealplanner-kitchen-panel");
const controls = document.querySelector("details");
const view = document.querySelector("#view");
const spanish = document.querySelector("#spanish");
const stress = document.querySelector("#stress");
const offline = document.querySelector("#offline");
const params = new URLSearchParams(location.search);
if (params.has("clean")) panel.classList.add("clean");
view.value = params.get("view") || "idle";
spanish.checked = params.has("es");
offline.checked = params.has("offline");
stress.checked = params.has("stress");
let step = 2;
let under = "idle";
let send;

function snapshot() {
  const es = spanish.checked;
  const long = stress.checked;
  const name = es ? "Risotto de limón y guisantes" : "Lemon & pea risotto";
  const lines = es
    ? [["Arroz 90 g", "Guisantes 70 g", "Parmesano 25 g"], ["Arroz 75 g", "Guisantes 60 g", "Parmesano 20 g"]]
    : [["Rice 90 g", "Peas 70 g", "Parmesan 25 g"], ["Rice 75 g", "Peas 60 g", "Parmesan 20 g"]];
  const people = long ? ["Alex", "Sam", "A", "B", "C"] : ["Alex", "Sam"];
  const plates = people.map((person, i) => ({ person, name: person, lines: lines[i % 2] }));
  const tasks = [
    ["17:30", es ? "Descongelar el caldo" : "Thaw the stock"],
    ["18:15", es ? "Lavar las hojas de ensalada" : "Wash the salad leaves"],
    ["18:45", es ? "Rallar el parmesano" : "Grate the Parmesan"],
    ["20:30", es ? "Dejar las alubias en remojo" : "Soak the beans for tomorrow"],
  ].map(([at, text]) => ({ at, text, kind: "prep" }));
  const steps = es ? [
    "Calienta el caldo a fuego lento.", "Sofríe la cebolla en aceite de oliva.",
    "Añade el arroz y remueve durante dos minutos, hasta que los bordes se vean transparentes.",
    "Añade un cucharón de caldo caliente y sigue removiendo.", "Incorpora los guisantes.",
    "Retira del fuego y mezcla con el limón y el parmesano.",
  ] : [
    "Bring the stock to a gentle simmer.", "Soften the onion in olive oil.",
    "Stir in the rice for two minutes, until the edges turn translucent.",
    "Add a ladle of warm stock and keep stirring.", "Fold in the peas.",
    "Take off the heat and stir in the lemon and Parmesan.",
  ];
  const ingredients = es
    ? ["Arroz 165 g", "Guisantes 130 g", "Caldo 650 ml", "1 cebolla", "1 limón", "Parmesano 45 g", "Aceite de oliva 1 cda."]
    : ["Rice 165 g", "Peas 130 g", "Stock 650 ml", "1 onion", "1 lemon", "Parmesan 45 g", "Olive oil 1 tbsp"];
  const text = es
    ? "Sí. Añade los guisantes congelados directamente al arroz unos tres minutos antes de terminar. Remueve hasta que estén tiernos."
    : "Yes. Stir the frozen peas straight into the rice about three minutes before the end. Keep stirring until they’re tender.";
  const recipe = "lemon-risotto";
  const meal = {
    name: es ? "Cena" : "Dinner", id: "dinner", from: "19:00", until: "24:00",
    dishes: [{ name, recipe, plates }],
  };
  if (long) {
    steps[2] = Array(3).fill(steps.join(" ")).join(" ");
    tasks.push(...Array(5).fill(tasks.slice()).flat());
    ingredients.push(...ingredients, ...ingredients);
  }
  const mode = view.value;
  const answer = ["thinking", "done", "failed"].includes(mode);
  return {
    v: 1, entry_id: "demo", language: es ? "es" : "en", online: !offline.checked,
    view: answer ? "answer" : mode === "cook" ? "cook" : "idle",
    today: mode === "loading" ? null : {
      date: "2026-01-14", meal: mode === "empty" ? null : meal, tasks: mode === "empty" ? [] : tasks,
    },
    cook: { recipe, name, step, steps, ingredients },
    answer: answer ? {
      state: mode, question: es ? "¿Puedo usar guisantes congelados?" : "Can I use frozen peas?",
      text: mode === "done" ? (text + " ").repeat(long ? 24 : 1).trim() : "",
    } : null,
  };
}

function update() {
  if (view.value === "cook" || view.value === "idle") under = view.value;
  send(snapshot());
}
controls.onchange = update;
panel.panel = { config: { entry_id: "demo" } };
panel.hass = {
  connection: {
    async subscribeMessage(callback) {
      send = callback;
      update();
      return () => { send = null; };
    },
  },
  async callWS({ action }) {
    switch (action) {
      case "cook": step = 0; view.value = "cook"; break;
      case "home": view.value = "idle"; break;
      case "dismiss": view.value = under; break;
      case "previous": step--; break;
      case "next": step++; break;
    }
    update();
  },
};
