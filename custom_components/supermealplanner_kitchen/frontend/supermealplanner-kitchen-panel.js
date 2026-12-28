// Home Assistant loads this file as a module. The demo also runs it directly from disk.
const domain = "supermealplanner_kitchen";
const labels = {
  en: {
    title: "Kitchen", waiting: "Waiting for today’s menu…", empty: "No more meals today",
    tasks: "Today’s tasks", clear: "No tasks today", hint: "Try saying",
    start: meal => `“Cook ${meal.name.toLowerCase()}”`, dish: name => `“Cook ${name}”`, ask: "“What’s for dinner?”", ingredients: "Ingredients",
    noSteps: "This recipe has no steps.",
    step: (i, n) => `Step ${i} of ${n}`, upNext: "Up next", next: "Next",
    previous: "Back", home: "Home", thinking: "Thinking…", failed: "I couldn’t answer. Please try again.",
    offline: "Offline", error: "Try again", cook: "Cook",
  },
  es: {
    title: "Cocina", waiting: "Esperando el menú de hoy…", empty: "No quedan comidas para hoy",
    tasks: "Tareas de hoy", clear: "Hoy no hay tareas", hint: "Prueba a decir",
    dish: name => `«Cocina ${name}»`,
    start: meal => `«Prepara ${meal.id === "breakfast" ? "el" : "la"} ${meal.name.toLowerCase()}»`,
    ask: "«¿Qué hay para cenar?»", ingredients: "Ingredientes",
    noSteps: "Esta receta no tiene pasos.",
    step: (i, n) => `Paso ${i} de ${n}`, upNext: "Después", next: "Siguiente",
    previous: "Atrás", home: "Inicio", thinking: "Pensando…", failed: "No he podido responder. Vuelve a intentarlo.",
    offline: "Sin conexión", error: "Inténtalo de nuevo", cook: "Cocinar",
  },
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

const paths = {
  bowl: "M2 12h20c-1 6-5 9-10 9S3 18 2 12ZM7 8c2-2-2-3 0-5m5 5c2-2-2-4 0-6m5 6c2-2-2-3 0-5",
  tasks: "M3 6l1.5 1.5L8 4m3 2h10M3 13l1.5 1.5L8 11m3 2h10M4 20h1m6 0h10",
  voice: "M2 10v4m5-8v12m5-16v20m5-15v10m5-7v4",
  leaf: "M5 18C0 6 14 6 21 3c0 10-2 20-16 15ZM3 21l12-11",
  next: "m9 5 7 7-7 7", previous: "m15 5-7 7 7 7",
  home: "m2 11 10-9 10 9M5 9v12h5v-7h4v7h5V9",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", paths[name]);
  svg.append(path);
  return svg;
}

const styles = `
:host {
  display: block; height: 100dvh; max-height: 100%; width: 100%; container-type: size;
  background: #101614; color: #f3f1e8; color-scheme: dark;
  font-family: system-ui, sans-serif; line-height: 1.3; overflow-wrap: anywhere;
  --gold: #f4bd80; --mint: #a7d6be; --soft: #b1bdb6; --rule: #35423c;
}
* { box-sizing: border-box; margin: 0; min-width: 0; }
.screen {
  height: 100%; --x: 4.5cqw; --y: 3.5cqh;
  padding: calc(var(--y) + var(--dy)) calc(var(--x) - var(--dx))
    calc(var(--y) - var(--dy)) calc(var(--x) + var(--dx)); display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto; gap: 4cqh;
  font-size: clamp(18px, 1.85cqw, 46px);
}
header, footer, nav, button, h2, .hint, .brand, .task, .progress, .question {
  display: flex; align-items: center; gap: .6em;
}
header, footer { justify-content: space-between; }
header { border-bottom: 1px solid var(--rule); padding-bottom: 2.6cqh; }
.brand { font-weight: 650; letter-spacing: -.035em; }
svg { width: 1.1em; height: 1.1em; flex: none; fill: none; stroke: currentColor;
  stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
.brand svg { color: var(--gold); font-size: 1.25em; }
.clock { font-variant-numeric: tabular-nums; font-size: 1.44em; font-weight: 550; }
.status { font-size: max(15px, .75em); color: var(--gold); margin-left: auto; }
main { display: grid; grid-template-columns: 3fr 2fr; gap: 4cqw; min-height: 0; }
main > * { min-height: 0; }
.read { overflow-y: auto; scrollbar-width: thin; scrollbar-color: var(--rule) transparent; }
.center { display: flex; flex-direction: column; }
.center > * { flex: none; }
.center > :first-child { margin-top: auto; }
.center > :last-child { margin-bottom: auto; }
h1, .dish { font: 500 2.75em/1.16 Georgia, serif; letter-spacing: -.035em; }
h2 { font-size: 1.06em; font-weight: 620; letter-spacing: -.025em; }
h2 svg { color: var(--mint); }
.label { color: var(--gold); font-weight: 650; font-size: max(16px, .88em); }
button { background: transparent; color: inherit; font: inherit; cursor: pointer; }
.dish { padding: 0; min-height: 48px; border: none; margin: .27em 0; text-align: left; }
.dish svg { font-size: .45em; color: var(--gold); margin-left: -.8em; }
button:disabled { opacity: .45; cursor: default; }
button:focus-visible { outline: 3px solid var(--gold); outline-offset: -3px; }
.plates { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 10em), 1fr)); gap: 1em; }
.plate { color: #d5dbd4; line-height: 1.5; }
.plate h2 { color: var(--mint); margin-bottom: .2em; }
article + article { margin-top: 1em; }
aside { display: grid; grid-template-rows: auto minmax(0, 1fr); background: #1c2622;
  border-radius: 1em; padding: 3.7cqh 2.5cqw; gap: 2.5cqh; }
.task, .item { padding-block: .62em; border-top: 1px solid var(--rule); }
.task { align-items: baseline; gap: .9em; }
.task time { flex: none; color: var(--mint); font-weight: 560; font-variant-numeric: tabular-nums; }
.hint, .preview { color: var(--soft); font-size: max(17px, .9em); }
.hint svg, .question svg { color: var(--gold); }
.hint strong { color: #e0e6df; font-weight: 500; }
.cook { display: grid; grid-template-rows: auto minmax(0, 1fr) auto; gap: 2.4cqh; }
.bar { flex: 1; height: .17em; border-radius: 1em;
  background: linear-gradient(to right, var(--gold) var(--complete), var(--rule) var(--complete));
  mask: linear-gradient(to right, black 94%, transparent 94%) 0 0 / calc(100% / var(--count)) 100%; }
.progress { gap: .26em; }
.progress .label { margin-right: .6em; }
.step { font-size: 2.16em; line-height: 1.16; font-weight: 540; letter-spacing: -.03em; }
.preview { max-height: 14cqh; }
.preview strong { color: var(--mint); margin-right: .5em; }
.recipe { max-height: 10cqh; font-size: 1.1em; }
nav { margin-left: auto; flex: none; }
nav button { justify-content: center; border: 1px solid #53625b; border-radius: 2em;
  min-height: 52px; padding: .66em 1.1em; font-size: .92em; font-weight: 560; }
nav .next { background: var(--gold); color: #1b211e; border-color: transparent; }
nav button:active { filter: brightness(.8); }
.answer { grid-template-columns: 1fr; grid-template-rows: auto minmax(0, 1fr); gap: 3cqh; }
.question { align-items: flex-start; color: var(--gold); font-size: 1.33em; max-height: 22cqh; }
.reply { font-size: 2.08em; line-height: 1.23; letter-spacing: -.026em; white-space: pre-line; }
.thinking { color: var(--soft); }
@container (max-width: 750px) and (orientation: portrait) {
  .screen { gap: 2.2cqh; --y: 2.6cqh; --x: 5cqw; }
  header { padding-bottom: 1.6cqh; }
  main:not(.answer) { grid-template-columns: 1fr; grid-template-rows: 3fr 2fr; gap: 2cqh; }
  aside { padding: 1.6cqh 4cqw; gap: 1cqh; }
  .plates { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .6em; }
  .hint { gap: .4em; font-size: clamp(14px, 4cqw, 19px); }
  .dish { font-size: 2.2em; }
  .plate { line-height: 1.35; }
  .cook { gap: 1cqh; }
  .cook + aside .read { display: grid; grid-template-columns: 1fr 1fr; gap: 0 .6em; }
  .item { padding-block: .28em; font-size: .92em; }
  .preview { max-height: 9cqh; }
  nav { width: 100%; justify-content: space-between; gap: .3em; }
  nav button { padding: .6em .72em; gap: .24em; }
  footer { flex-wrap: wrap; gap: .75em; }
  .recipe { max-height: 7cqh; }
}
@container (max-height: 500px) {
  .screen { gap: 2cqh; }
  .recipe { font-size: 1em; }
  aside { padding: 2cqh 2cqw; }
  .preview { font-size: 15px; }
  nav button { padding: .4em .8em; }
}
`;

// Fit actual wrapped lines, keeping a readable minimum for exceptionally long content.
function fit(node, baseSize) {
  node.style.fontSize = "";
  let high = Math.ceil(parseFloat(getComputedStyle(node).fontSize));
  const minimum = node.matches(".menu, .step") ? Math.max(14, baseSize * .75) : Math.max(18, baseSize * .85);
  let low = Math.min(high, Math.floor(minimum));
  if (node.scrollHeight <= node.clientHeight) return;
  while (low < high) {
    const mid = Math.ceil((low + high) / 2);
    node.style.fontSize = mid + "px";
    if (node.scrollHeight > node.clientHeight) high = mid - 1;
    else low = mid;
  }
  node.style.fontSize = low + "px";
}

class KitchenPanel extends HTMLElement {
  // What to say now. "Cook lunch" opens nothing when lunch has two dishes, so name the one that opens.
  static suggest(w, meal) {
    const recipes = new Set((meal?.dishes || []).map(dish => dish.recipe));
    if (recipes.size > 1) return meal.say ? w.dish(meal.say) : w.ask;
    return recipes.size && meal.name ? w.start(meal) : w.ask;
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    const style = el("style", "", styles);
    this.screen = el("div", "screen");
    this.shadowRoot.append(style, this.screen);
    this.motion = matchMedia("(prefers-reduced-motion: reduce)");
    this.resize = new ResizeObserver(this.layout);
  }

  set hass(value) {
    this.ha = value;
    this.sync();
  }

  set panel(value) {
    this.config = value?.config;
    this.sync();
  }

  connectedCallback() {
    this.render();
    this.resize.observe(this);
    this.motion.addEventListener("change", this.layout);
    this.timer = setInterval(() => this.tick(), 10000);
    this.sync();
  }

  disconnectedCallback() {
    this.stop();
    this.resize.disconnect();
    this.motion.removeEventListener("change", this.layout);
    clearInterval(this.timer);
    clearInterval(this.scrollTimer);
    clearTimeout(this.errorTimer);
  }

  tick() {
    const date = new Date();
    this.clock.textContent = date.toLocaleTimeString(this.screen.lang, {
      hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    });
    // Move the static parts a few pixels each minute on an always-on display.
    const m = date.getMinutes();
    this.screen.style.setProperty("--dx", this.motion.matches ? "0px" : (m % 7 - 3) + "px");
    this.screen.style.setProperty("--dy", this.motion.matches ? "0px" : (m % 5 - 2) + "px");
  }

  stop() {
    const sub = this.subscription;
    this.subscription = null;
    clearTimeout(this.retry);
    this.retry = null;
    if (!sub) return;
    sub.conn.removeEventListener?.("disconnected", this.connectionChanged);
    sub.conn.removeEventListener?.("ready", this.connectionChanged);
    // A new connection counts its ids from one again, so an old id must not be unsubscribed there.
    sub.pending?.then(unsubscribe => sub.lost || unsubscribe()).catch(() => {});
  }

  // Home Assistant calls this with the connection itself, not with an event.
  connectionChanged = conn => {
    if (conn.connected === false) this.subscription.lost = true;
    else if (this.subscription.lost) {
      this.stop();
      this.sync();
    }
    this.notice();
  };

  notice() {
    const offline = this.state?.online === false || this.ha?.connection?.connected === false ||
      (this.state && !this.ha?.connection) || this.retry;
    this.status.textContent = offline ? this.words.offline : this.error ? this.words.error : "";
  }

  sync() {
    if (!this.isConnected) return;
    const conn = this.ha?.connection;
    const entry = this.config?.entry_id;
    if (this.subscription?.conn === conn && this.entry === entry) return;
    this.stop();
    if (this.entry !== entry) {
      this.entry = entry;
      this.state = null;
      this.error = false;
      this.render();
    }
    if (!conn) {
      this.notice();
      return;
    }
    const sub = this.subscription = { conn, entry, lost: conn.connected === false };
    conn.addEventListener?.("disconnected", this.connectionChanged);
    conn.addEventListener?.("ready", this.connectionChanged);
    if (sub.lost) {
      this.notice();
      return; // "ready" subscribes
    }
    const message = { type: domain + "/subscribe" };
    if (entry) message.entry_id = entry;
    sub.pending = conn.subscribeMessage(state => {
      if (this.subscription !== sub) return;
      this.state = state;
      this.error = false;
      this.render();
      // Home Assistant's own resubscription does not say when it is refused, as it is during a reload.
    }, message, { resubscribe: false });
    sub.pending.catch(() => {
      if (this.subscription !== sub || sub.lost) return;
      this.retry = setTimeout(() => {
        this.stop();
        this.sync();
      }, 5000);
      this.notice();
    });
    this.notice();
  }

  async command(action, recipe) {
    const sub = this.subscription;
    if (!sub || sub.conn.connected === false) return;
    const message = { type: domain + "/command", action };
    if (sub.entry) message.entry_id = sub.entry;
    if (recipe) message.recipe = recipe;
    this.failed(false);
    try {
      await this.ha.callWS(message);
    } catch {
      if (sub === this.subscription) this.failed(true);
    }
  }

  failed(error) {
    clearTimeout(this.errorTimer);
    this.error = error;
    if (error) this.errorTimer = setTimeout(() => this.failed(false), 8000);
    this.notice();
  }

  control(action, label, disabled = false) {
    const button = el("button", action);
    const glyph = icon(action === "dismiss" ? "previous" : action);
    if (action === "next") button.append(label, glyph);
    else button.append(glyph, label);
    button.disabled = disabled;
    button.onclick = () => this.command(action);
    return button;
  }

  render() {
    const state = this.state;
    this.screen.lang = state?.language?.startsWith("es") ? "es" : "en";
    const w = this.words = labels[this.screen.lang];
    const header = el("header", "");
    const brand = el("div", "brand", w.title);
    brand.prepend(icon("bowl"));
    this.status = el("span", "status");
    this.status.setAttribute("role", "status");
    this.clock = el("time", "clock");
    header.append(brand, this.status, this.clock);
    this.tick();
    this.notice();
    const main = el("main", "");
    const footer = el("footer", "");
    const nav = el("nav", "");
    if (state?.view === "cook" && state.cook) {
      const cook = state.cook;
      this.cooking(main, cook);
      nav.append(this.control("home", w.home), this.control("previous", w.previous, cook.step === 0),
        this.control("next", w.next, cook.step >= cook.steps.length - 1));
      footer.append(el("div", "recipe read", cook.name), nav);
    } else if (state?.view === "answer" && state.answer) {
      const { question, text, state: phase } = state.answer;
      main.className = "answer";
      const prompt = el("h1", "question read");
      prompt.append(icon("voice"), el("span", "", question));
      const reply = el("div", "reply center read");
      reply.setAttribute("role", "status");
      const thinking = phase === "thinking";
      reply.append(el("p", thinking ? "thinking" : "", thinking ? w.thinking : text || w.failed));
      main.append(prompt, reply);
      nav.append(this.control("home", w.home), this.control("dismiss", w.previous));
      footer.append(nav);
    } else {
      this.idle(main, footer, state?.today);
    }
    this.screen.replaceChildren(header, main, footer);
    this.layout();
  }

  list(title, glyph, rows) {
    const aside = el("aside", "");
    const heading = el("h2", "", title);
    heading.prepend(icon(glyph));
    const list = el("div", "read");
    list.append(...rows);
    aside.append(heading, list);
    return aside;
  }

  idle(main, footer, today) {
    const w = this.words;
    const menu = el("section", "menu read center");
    const meal = today?.meal;
    if (meal?.dishes?.length) {
      menu.append(el("p", "label", [meal.name, meal.from].filter(Boolean).join("  ·  ")));
      for (const dish of meal.dishes) {
        const article = el("article", "");
        const title = el(dish.recipe ? "button" : "h1", "dish", dish.name);
        if (dish.recipe) {
          title.append(icon("next"));
          title.setAttribute("aria-label", w.cook + " " + dish.name);
          title.onclick = () => this.command("cook", dish.recipe);
        }
        const plates = el("div", "plates");
        for (const plate of dish.plates) {
          const portion = el("div", "plate");
          portion.append(el("h2", "", plate.name));
          for (const line of plate.lines) portion.append(el("p", "", line));
          plates.append(portion);
        }
        article.append(title, plates);
        menu.append(article);
      }
    } else {
      menu.append(el("h1", "", today ? w.empty : w.waiting));
    }
    const tasks = (today?.tasks || []).map(task => {
      const row = el("div", "task");
      if (task.at) row.append(el("time", "", task.at));
      row.append(el("span", "", task.text));
      return row;
    });
    if (!tasks.length && today) tasks.push(el("p", "item", w.clear));
    main.append(menu, this.list(w.tasks, "tasks", tasks));
    const hint = el("div", "hint");
    hint.append(icon("voice"), w.hint, el("strong", "", KitchenPanel.suggest(w, meal)));
    footer.append(hint);
  }

  cooking(main, cook) {
    const w = this.words;
    const section = el("section", "cook");
    const progress = el("div", "progress");
    const count = cook.steps.length;
    if (count) {
      const bar = el("span", "bar");
      bar.style.setProperty("--count", count);
      bar.style.setProperty("--complete", (cook.step + 1) / count * 100 + "%");
      progress.append(el("p", "label", w.step(cook.step + 1, count)), bar);
    }
    const step = el("div", "step center read");
    step.append(el("p", "", cook.steps[cook.step] || w.noSteps));
    const preview = el("p", "preview read");
    if (cook.steps[cook.step + 1]) {
      preview.append(el("strong", "", w.upNext), cook.steps[cook.step + 1]);
    }
    section.append(progress, step, preview);
    main.append(section, this.list(w.ingredients, "leaf", cook.ingredients.map(line => el("p", "item", line))));
  }

  layout = () => {
    clearInterval(this.scrollTimer);
    if (!this.isConnected || !this.clientWidth || !this.clientHeight) return;
    const overflow = [];
    const baseSize = parseFloat(getComputedStyle(this.screen).fontSize);
    for (const node of this.screen.querySelectorAll(".read")) {
      fit(node, baseSize);
      if (node.scrollHeight > node.clientHeight) overflow.push(node);
    }
    if (!overflow.length || this.motion.matches) return;
    // Give readers time at both ends. A touch pauses the automatic scroll.
    const pause = new Map();
    for (const node of overflow) {
      pause.set(node, Date.now() + 4000);
      node.onpointerdown = () => pause.set(node, Date.now() + 20000);
    }
    this.scrollTimer = setInterval(() => {
      for (const node of overflow) {
        if (Date.now() < pause.get(node)) continue;
        if (node.scrollTop + node.clientHeight >= node.scrollHeight - 1) {
          node.scrollTop = 0;
          pause.set(node, Date.now() + 4000);
        } else {
          node.scrollTop += 1;
          if (node.scrollTop + node.clientHeight >= node.scrollHeight - 1) pause.set(node, Date.now() + 5000);
        }
      }
    }, 75);
  };
}

customElements.define("supermealplanner-kitchen-panel", KitchenPanel);
