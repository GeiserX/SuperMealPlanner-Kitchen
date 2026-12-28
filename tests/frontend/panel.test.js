// Run with node --test tests/frontend/*.test.js. Chrome checks the actual layout separately.
const { test } = require("node:test");
const assert = require("node:assert/strict");

let Panel;
global.customElements = { define(name, component) {
  assert.equal(name, "supermealplanner-kitchen-panel");
  Panel = component;
} };
global.HTMLElement = class {
  attachShadow() { this.shadowRoot = { append() {} }; }
};
global.document = { createElement: () => ({}) };
global.matchMedia = () => new EventTarget();
global.ResizeObserver = class { observe() {} disconnect() {} };
require("../../custom_components/supermealplanner_kitchen/frontend/supermealplanner-kitchen-panel.js");

// Calls its listeners as home-assistant-js-websocket does: with the connection, not an event.
function connection() {
  const listeners = { ready: new Set(), disconnected: new Set() };
  return {
    addEventListener: (name, listener) => listeners[name].add(listener),
    removeEventListener: (name, listener) => listeners[name].delete(listener),
    fire(name) { [...listeners[name]].forEach(listener => listener(this)); },
  };
}

function fixture(t, entry) {
  const panel = new Panel();
  panel.render = () => {
    panel.words = { offline: "Offline", error: "Try again" };
    panel.status = {};
    panel.notice();
  };
  panel.panel = { config: { entry_id: entry } };
  panel.isConnected = true;
  panel.connectedCallback();
  t.after(() => panel.disconnectedCallback());
  const requests = [];
  const conn = Object.assign(connection(), {
    connected: true,
    subscribeMessage(send, message, options) {
      assert.deepEqual(options, { resubscribe: false });
      return new Promise((resolve, reject) => {
        requests.push({ send, message, resolve, reject });
      });
    },
  });
  panel.hass = { connection: conn };
  return { panel, requests, conn };
}

test("many hass updates use one subscription and the newest callWS", async t => {
  const { panel, requests, conn } = fixture(t, "one");
  const commands = [];
  for (let i = 0; i < 10; i++) panel.hass = { connection: conn, callWS: m => commands.push([i, m]) };
  assert.equal(requests.length, 1);
  assert.deepEqual(requests[0].message, { type: "supermealplanner_kitchen/subscribe", entry_id: "one" });
  await panel.command("cook", "lemon-risotto");
  assert.deepEqual(commands, [[9, {
    type: "supermealplanner_kitchen/command", entry_id: "one", action: "cook", recipe: "lemon-risotto",
  }]]);
});

test("the only loaded entry needs no id and command failures are recoverable", async t => {
  const { panel, requests } = fixture(t);
  assert.deepEqual(requests[0].message, { type: "supermealplanner_kitchen/subscribe" });
  let command;
  panel.ha.callWS = async m => { command = m; throw new Error(); };
  await panel.command("home");
  assert.deepEqual(command, { type: "supermealplanner_kitchen/command", action: "home" });
  assert.equal(panel.status.textContent, "Try again");
  requests[0].send({ online: true });
  assert.equal(panel.status.textContent, "");
});

test("reconnect on the same connection keeps the data and retries a refused subscription", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { panel, requests, conn } = fixture(t);
  const data = { view: "cook", online: true };
  requests[0].send(data);
  conn.connected = false;
  conn.fire("disconnected");
  assert.equal(panel.status.textContent, "Offline");
  assert.equal(panel.state, data);
  requests[0].resolve(() => assert.fail("an id of the old connection"));
  conn.connected = true;
  conn.fire("ready");
  await Promise.resolve();
  assert.equal(requests.length, 2);
  requests[1].reject(new Error("not_found")); // the entry is still loading
  await Promise.resolve();
  assert.equal(panel.status.textContent, "Offline");
  assert.equal(panel.state, data);
  t.mock.timers.tick(5000);
  assert.equal(requests.length, 3);
  requests[2].send({ online: true });
  assert.equal(panel.status.textContent, "");
});

test("a page opened without a connection subscribes once it is there", t => {
  const { panel, requests } = fixture(t);
  const conn = Object.assign(connection(), { connected: false, subscribeMessage: panel.ha.connection.subscribeMessage });
  panel.hass = { connection: conn };
  assert.equal(requests.length, 1);
  assert.equal(panel.status.textContent, "Offline");
  conn.connected = true;
  conn.fire("ready");
  assert.equal(requests.length, 2);
});

test("a failure is not shown for ever", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { panel } = fixture(t);
  panel.ha.callWS = async () => { throw new Error(); };
  await panel.command("cook", "hake");
  assert.equal(panel.status.textContent, "Try again");
  panel.ha.callWS = async () => {};
  await panel.command("home");
  assert.equal(panel.status.textContent, "");
  panel.failed(true);
  t.mock.timers.tick(8000);
  assert.equal(panel.status.textContent, "");
});

test("changing entry or connection ignores late data and releases late subscriptions", async t => {
  const { panel, requests, conn } = fixture(t, "one");
  const closed = [];
  requests[0].send({ entry_id: "one" });
  panel.panel = { config: { entry_id: "two" } };
  assert.equal(panel.state, null);
  assert.equal(requests[1].message.entry_id, "two");
  panel.hass = { connection: { subscribeMessage: conn.subscribeMessage } };
  requests[2].send({ entry_id: "two" });
  requests[0].send({ entry_id: "one" });
  requests[1].send({ entry_id: "stale" });
  assert.equal(panel.state.entry_id, "two");
  panel.isConnected = false;
  panel.disconnectedCallback();
  requests[2].send({ entry_id: "removed" });
  requests.forEach((r, i) => r.resolve(() => closed.push(i)));
  await Promise.resolve();
  assert.deepEqual(closed, [0, 1, 2]);
  assert.equal(panel.state.entry_id, "two");
  panel.isConnected = true;
  panel.connectedCallback();
  assert.equal(requests.length, 4);
});

test("a rejected subscription retries once, then stops on removal", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { requests, panel } = fixture(t);
  requests[0].reject(new Error());
  await Promise.resolve();
  assert.equal(panel.status.textContent, "Offline");
  t.mock.timers.tick(5000);
  assert.equal(requests.length, 2);
  requests[1].reject(new Error());
  await Promise.resolve();
  panel.isConnected = false;
  panel.disconnectedCallback();
  t.mock.timers.tick(5000);
  assert.equal(requests.length, 2);
});

test("the hint is a sentence that opens a recipe", () => {
  const words = { dish: name => `cook ${name}`, start: meal => `cook ${meal.name}`, ask: "ask" };
  const hake = { recipe: "hake", name: "Baked hake" };
  assert.equal(Panel.suggest(words, { name: "Dinner", dishes: [hake] }), "cook Dinner");
  assert.equal(Panel.suggest(words, { name: "Dinner", dishes: [hake, hake] }), "cook Dinner");
  const two = [hake, { recipe: "soup", name: "Soup" }];
  assert.equal(Panel.suggest(words, { name: "Dinner", dishes: two, say: "Soup" }), "cook Soup");
  assert.equal(Panel.suggest(words, { name: "Dinner", dishes: two, say: null }), "ask");
  assert.equal(Panel.suggest(words, null), "ask");
});
