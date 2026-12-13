/** Offline behavioral check for the checkout exercise. Run on a trusted Factory copy. */
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const read = file => readFileSync(new URL("../examples/contracts/" + file, import.meta.url), "utf8");
const html = read("index.html");
const scripts = Array.from(html.matchAll(/<script>([\s\S]*?)<\/script>/g));
assert.equal(scripts.length, 1);
const source = scripts[0][1];
const digest = createHash("sha256").update(source).digest("base64");
assert.ok(html.includes("script-src 'sha256-" + digest + "'"));

// Only the controls used in this example. This is not a browser layout test.
const nodes = new Map();
for (const [, id] of html.matchAll(/ id="([^"]+)"/g)) {
  assert.ok(!nodes.has(id), "Duplicate ID");
  nodes.set(id, {
    value: id === "order" ? "ABAB" : null, dataset: {}, events: {},
    addEventListener(event, handler) { this.events[event] = handler; },
  });
}
const get = id => {
  assert.ok(nodes.has(id), "Unknown control " + id);
  return nodes.get(id);
};
runInNewContext(source, { document: { getElementById: get } }, { timeout: 2000 });

// Enumerate terminal action sequences directly from the models. Each model's
// skip combines a read of an already used coupon with the decision to do nothing.
function totals(file) {
  const model = JSON.parse(read(file + ".json"));
  const rules = JSON.parse(read("rules.json"));
  for (const key of ["bounds", "initial", "invariants"]) {
    assert.deepEqual(model[key], rules[key]);
  }
  const states = new Set();
  const actions = new Set();
  const ends = new Map();
  function visit(state, order) {
    assert.ok(order.length <= 4, "The checkout exercise should terminate within four turns");
    states.add(JSON.stringify(state));
    const next = model.actions.filter(action =>
      Object.entries(action.when).every(([key, value]) => state[key] === value));
    if (!next.length) {
      assert.equal(state.a, 2);
      assert.equal(state.b, 2);
      assert.ok(!ends.has(order));
      ends.set(order, "$" + (30 - 5 * state.discounts));
    }
    for (const action of next) {
      actions.add(action.name);
      const updated = { ...state, ...action.set };
      for (const [key, delta] of Object.entries(action.add ?? {})) updated[key] += delta;
      for (const [key, value] of Object.entries(updated)) {
        assert.ok(value >= 0 && value <= model.bounds[key]);
      }
      const who = action.name[0];
      visit(updated, order + who.repeat(action.name.endsWith("_skips_used") ? 2 : 1));
    }
  }
  visit(model.initial, "");
  assert.equal(ends.size, 6);
  assert.equal(states.size, file === "split" ? 10 : 9);
  assert.equal(actions.size, model.actions.length);
  return ends;
}

const before = totals("split");
const after = totals("atomic");
for (const order of ["AABB", "ABAB", "ABBA", "BAAB", "BABA", "BBAA"]) {
  get("order").value = order;
  get("order").events.change();
  assert.equal(get("row-" + order).dataset.active, "true");
  assert.equal(before.get(order), order[0] === order[1] ? "$25" : "$20");
  assert.equal(after.get(order), "$25");
  get("reset").events.click();
  for (let step = 0; step <= 4; step++) {
    assert.equal(get("progress").textContent, "Step " + step + " of 4");
    assert.equal(get("previous").disabled, step === 0);
    assert.equal(get("next").disabled, step === 4);
    for (const mode of ["split", "atomic"]) {
      for (let i = 0; i < 4; i++) {
        assert.equal(get(mode + i).textContent === "Waiting", i >= step);
      }
    }
    if (step < 4) get("next").events.click();
  }
  for (const [mode, total] of [["split", before.get(order)], ["atomic", after.get(order)], ["off", "$30"]]) {
    assert.equal(get(mode + "-amount").textContent, total);
    assert.equal(get(order + "-" + mode).textContent, total);
  }
  for (let i = 0; i < 4; i++) get("previous").events.click();
  assert.equal(get("previous").disabled, true);
}
assert.equal(get("split-pass").textContent, "2 of 6");
assert.equal(get("atomic-pass").textContent, "6 of 6");
assert.equal(get("off-pass").textContent, "0 of 6");
console.log("All six orders agree with the models. Guarded checkouts pass. Disabled coupons fail.");
