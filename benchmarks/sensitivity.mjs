/** Check the offline teaching example against the saved scheduling results. */
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const read = name => readFileSync(new URL("../examples/iterations/" + name, import.meta.url), "utf8");
const html = read("sensitivity.html");
const record = JSON.parse(read("ci/results.json"));
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length, 1);
const src = scripts[0][1];
const hash = createHash("sha256").update(src).digest("base64");
assert.ok(html.includes("script-src 'sha256-" + hash + "'"));
assert.ok(html.includes("default-src 'none'"));
assert.ok(!/fetch\(|XMLHttpRequest|innerHTML|localStorage|sessionStorage/.test(src));

const fields = new Map();
for (const [, id] of html.matchAll(/ id="([^"]+)"/g)) {
  assert.ok(!fields.has(id));
  fields.set(id, {
    value: id === "rank" ? "20" : id === "case" ? "primary" : "",
    events: {}, style: {}, dataset: {},
    addEventListener(type, handler) { this.events[type] = handler; },
  });
}
const get = id => {
  assert.ok(fields.has(id), "Missing field " + id);
  return fields.get(id);
};
runInNewContext(src, {document: {getElementById: get}}, {timeout: 2000});
const value = id => get(id).textContent;
const pct = n => (n > 0 ? "+" : "") + n.toFixed(2) + "%";
const sec = n => (n / 1000).toFixed(3) + " s";
assert.equal(value("gain"), "+8.07%");
assert.equal(value("place"), "20 of 40");

// Changing the puzzle clock must not change the independent simulation.
assert.ok(html.includes('type="checkbox" id="startup"'));
const checkSplit = (name, a, b) => {
  for (const [machine, seconds] of [["A", a], ["B", b]]) {
    assert.equal(value(name + machine), seconds + " s");
    assert.equal(get(name + machine + "Bar").style.width, (100 * seconds / 15) + "%");
  }
  assert.equal(value(name + "Wait"), "Team waits " + Math.max(a, b) + " s");
};
checkSplit("old", 11, 15);
checkSplit("new", 14, 12);
for (const included of [true, false]) {
  get("startup").checked = included;
  get("startup").events.change();
  checkSplit("old", included ? 10 : 11, included ? 10 : 15);
  checkSplit("new", included ? 12 : 14, included ? 8 : 12);
  assert.ok(value("verdict").includes(included ? "costs two seconds" : "saves one second"));
  assert.ok(value("clock-note").includes(included ? "10 seconds" : "15 seconds"));
  assert.equal(value("gain"), "+8.07%");
  assert.equal(value("place"), "20 of 40");
}

for (const key of ["primary", "perfect_estimates", "extra_jitter", "primary"]) {
  assert.ok(html.includes('value="' + key + '"'));
  get("case").value = key;
  get("case").events.change();
  const row = record[key];
  assert.equal(row.score.builds, 40);
  checkSplit("old", 11, 15);
  checkSplit("new", 14, 12);
  assert.equal(value("gain"), pct(row.score.median_gain_pct));
  assert.equal(value("worst"), pct(row.score.worst_gain_pct));
  assert.equal(value("wins"), row.score.wins + " of 40");
  assert.equal(value("status").startsWith("Keep"), row.gate_failures.length > 0);
  assert.ok(value("interval").includes(row.median_interval_pct.map(pct).join(" to ")));
  assert.ok(value("tail").includes(row.score.p90_ms.map(sec).join(" to ")));
  const gain = index => (1 - row.after_ms[index] / row.before_ms[index]) * 100;
  const order = row.before_ms.map((_, i) => i).sort((a, b) => gain(a) - gain(b));
  for (const [i, j] of order.entries()) {
    get("rank").value = String(i + 1);
    get("rank").events.input();
    assert.equal(value("place"), (i + 1) + " of 40");
    assert.equal(value("pair"), "Build " + (j + 1) + " took " + sec(row.before_ms[j]) +
      " before and " + sec(row.after_ms[j]) + " after. Its gain is " + pct(gain(j)) + ".");
    const bar = get("bar" + i);
    assert.equal(bar.className, "bar chosen");
    assert.equal(bar.dataset.direction, gain(j) > 0 ? "faster" : gain(j) < 0 ? "slower" : "equal");
    const top = parseFloat(bar.style.top), height = parseFloat(bar.style.height);
    assert.ok(top >= 0 && height > 0 && top + height <= 100);
    assert.equal(order.filter((_, k) => get("bar" + k).className.includes("chosen")).length, 1);
  }
}
console.log("Both clocks, three scenarios, all 120 pairs and return to the first scenario passed.");
