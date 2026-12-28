// Optional real-browser check with Chrome and playwright-core installed outside the repo.
// NODE_PATH=/path/to/node_modules node tests/frontend/browser.mjs
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const { chromium } = createRequire(import.meta.url)("playwright-core");
const demo = new URL("../../dev/index.html", import.meta.url);
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const page = await browser.newPage({ colorScheme: "dark" });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  const panel = page.locator("supermealplanner-kitchen-panel");
  const inspect = selector => panel.locator(selector).textContent();
  const open = query => page.goto(demo.href + "?clean&view=" + query);
  const views = ["idle", "cook", "thinking", "done", "failed", "loading", "empty",
    "idle&stress", "cook&stress", "done&stress", "cook&offline"];
  for (const [width, height] of [[1920, 1080], [1280, 720], [390, 844]]) {
    await page.setViewportSize({ width, height });
    for (const language of ["en", "es"]) {
      for (const view of views) {
        await open(view + (language === "es" ? "&es" : ""));
        const faults = await panel.evaluate((p, { view, language }) => {
          const root = p.shadowRoot;
          const issues = [];
          const check = (ok, why) => { if (!ok) issues.push(why); };
          check(root.querySelector(".screen").lang === language, "language");
          const doc = document.documentElement;
          check(doc.scrollWidth <= innerWidth && doc.scrollHeight <= innerHeight, "page overflow");
          const state = p.state;
          const many = view.includes("stress");
          for (const node of root.querySelectorAll("*")) {
            if (!node.clientHeight) continue;
            check(node.scrollWidth <= node.clientWidth + 1, node.className + " too wide");
            if (node.scrollHeight <= node.clientHeight + 1) continue;
            check(many && node.matches("aside .read, .reply") && getComputedStyle(node).overflowY === "auto",
              node.className + " text overflows");
            node.scrollTop = node.scrollHeight;
            check(node.scrollTop + node.clientHeight >= node.scrollHeight - 1, "end unreachable");
            node.scrollTop = 0;
          }
          for (const b of root.querySelectorAll("button")) {
            check(b.clientHeight >= 48 && b.clientWidth >= 48, "small touch target");
          }
          const content = selector => root.querySelector(selector)?.textContent;
          if (view.startsWith("idle")) {
            check(root.querySelectorAll(".plate").length === (many ? 5 : 2), "plates missing");
            check(root.querySelectorAll(".task").length === (many ? 24 : 4), "tasks missing");
          } else if (view.startsWith("cook")) {
            check(content(".step") === state.cook.steps[2], "wrong step");
            check(content(".label") === (language === "es" ? "Paso 3 de 6" : "Step 3 of 6"), "step number");
            check(content(".preview").includes(state.cook.steps[3]), "no preview");
            check(root.querySelectorAll(".item").length === state.cook.ingredients.length, "ingredients");
            check(!!content(".status") === view.includes("offline"), "offline notice");
          } else if (state.view === "answer") {
            check(content(".question") === state.answer.question, "question");
            check(content(".reply") === (state.answer.text || p.words[view]), "reply");
          } else {
            check(content(".menu") === (view === "loading" ? p.words.waiting : p.words.empty), "empty menu");
          }
          return issues;
        }, { view, language });
        assert.deepEqual(faults, [], `${width} ${view} ${language} ${faults.join(", ")}`);
      }
    }
    console.log(`${width}x${height}: ${views.length * 2} layouts passed`);
  }

  await page.goto(demo.href);
  await page.locator("summary").click();
  await page.locator("#spanish").check();
  await page.locator("#view").selectOption("cook");
  await page.locator("#offline").check();
  await page.locator("summary").click();
  assert.equal(await inspect(".status"), "Sin conexión");
  assert.equal(await inspect(".label"), "Paso 3 de 6");
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.locator(".next").click();
  assert.equal(await inspect(".label"), "Paso 4 de 6");
  await page.setViewportSize({ width: 390, height: 844 });
  await open("idle");
  const click = selector => panel.locator(selector).click();
  await click(".dish");
  assert.equal(await inspect(".label"), "Step 1 of 6");
  assert.ok(await panel.locator(".previous").isDisabled());
  await click(".next");
  assert.equal(await inspect(".label"), "Step 2 of 6");
  await click(".previous");
  assert.equal(await inspect(".label"), "Step 1 of 6");
  await click(".home");
  assert.equal(await inspect(".brand"), "Kitchen");
  assert.equal(await panel.locator(".plate").count(), 2);
  await open("cook");
  await page.evaluate(() => {
    const state = snapshot();
    state.cook.steps = [];
    state.cook.step = 0;
    send(state);
  });
  assert.equal(await inspect(".step"), "This recipe has no steps.");
  assert.ok(await panel.locator(".next").isDisabled());
  assert.equal(await panel.locator(".item").count(), 7);
  await click(".home");
  await open("thinking");
  await page.evaluate(() => {
    const state = snapshot();
    state.answer.state = "done";
    state.answer.text = "<b>literal</b> & text";
    send(state);
  });
  assert.equal(await inspect(".reply"), "<b>literal</b> & text");
  assert.equal(await panel.locator("b").count(), 0);
  await click(".dismiss");
  assert.equal(await panel.locator(".dish").count(), 1);
  console.log("Touch controls, thinking to answer and literal text passed");

  await page.clock.install();
  await open("done&stress");
  const position = () => panel.locator(".reply").evaluate(el => el.scrollTop);
  await page.clock.runFor(5100);
  const moved = await position();
  assert.ok(moved > 0 && moved < 50, "answer should move slowly");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => resolve())));
  const paused = await position();
  await page.clock.runFor(5100);
  assert.equal(await position(), paused);
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => resolve())));
  await page.clock.runFor(5100);
  assert.ok(await position() > paused);
  assert.deepEqual(errors, []);
  console.log("Slow scroll, reduced motion and resume passed");
} finally {
  await browser.close();
}
