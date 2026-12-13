/** Independent finite-table oracle for the bundled coupon example only. Node 20+. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const load = name => JSON.parse(read("../examples/contracts/" + name + ".json"));
const rules = load("rules");
const atomic = load("atomic");
const split = load("split");

// This second implementation has a fixed, inspectable meaning. A different problem
// needs a new reference calculation, not changed expectations from the candidate.
assert.deepEqual(rules.bounds, { a: 2, b: 2, discounts: 2 });
assert.deepEqual(rules.initial, { a: 0, b: 0, discounts: 0 });
assert.deepEqual(rules.invariants, [{ name: "AtMostOnce", sum: ["discounts"], max: 1 }]);
assert.equal(rules.cases.length, 8);
for (const model of [atomic, split]) {
  for (const key of ["initial", "invariants", "bounds"]) assert.deepEqual(model[key], rules[key]);
  for (const row of model.actions) {
    assert.deepEqual(Object.keys(row.set), [row.name[0].toLowerCase()]);
    if (row.add) assert.deepEqual(row.add, { discounts: 1 });
    for (const key of Object.keys(row.when)) assert.ok(Object.hasOwn(model.bounds, key));
  }
}

const states = [];
for (let a = 0; a <= 2; a++) {
  for (let b = 0; b <= 2; b++) {
    for (let discounts = 0; discounts <= 2; discounts++) states.push({ a, b, discounts });
  }
}
const outside = states.length;
const disabled = -1;

// Tabulate every action at all 27 points. Repeatedly add successors until the set
// stops growing. This does not call the Python search or its replay code.
function classify(actions) {
  const table = states.map(s => actions.map(action => {
    if (Object.entries(action.when).some(([k, n]) => s[k] !== n)) return disabled;
    const discounts = s.discounts + (action.add?.discounts ?? 0);
    if (discounts < 0 || discounts > 2) return outside;
    return (action.set.a ?? s.a) * 9 + (action.set.b ?? s.b) * 3 + discounts;
  }));
  const reached = new Set([0]);
  const used = new Set();
  let previous = 0;
  while (previous !== reached.size) {
    previous = reached.size;
    for (let i = 0; i < states.length; i++) {
      if (!reached.has(i)) continue;
      table[i].forEach((next, index) => {
        if (next !== disabled) {
          reached.add(next);
          used.add(index);
        }
      });
    }
  }
  if (states.some((s, j) => reached.has(j) && s.discounts > 1)) return "safety";
  if (reached.has(outside) || reached.size === 1 || used.size !== actions.length) return "inconclusive";
  for (const test of rules.cases) {
    let current = 0;
    for (const step of test.steps) {
      const index = actions.findIndex(action => action.name === step);
      if (index < 0 || table[current][index] === disabled) return "example";
      current = table[current][index];
    }
    if (Object.entries(test.expect).some(([k, n]) => states[current][k] !== n)) return "example";
  }
  return "holds";
}

assert.equal(classify(atomic.actions), "holds");
assert.equal(classify(split.actions), "safety");
const rows = ["action,operation,variable,value,result"];
const counts = { safety: 0, example: 0, inconclusive: 0, holds: 0 };
atomic.actions.forEach((action, index) => {
  function record(operation, key, value, edit) {
    const copy = JSON.parse(JSON.stringify(atomic.actions));
    edit(copy, copy[index]);
    const result = classify(copy);
    counts[result]++;
    rows.push([action.name, operation, key, value, result].join(","));
  }
  record("omit", "", "", all => all.splice(index, 1));
  for (const op of ["when", "set"]) {
    for (const [key, current] of Object.entries(action[op])) {
      for (const n of [0, 1, 2]) {
        if (n !== current) record(op, key, n, (_, row) => { row[op][key] = n; });
      }
    }
  }
  if (action.add) {
    record("drop", "discounts", "", (_, row) => { delete row.add; });
    for (const n of [2, -1]) record("add", "discounts", n, (_, row) => { row.add.discounts = n; });
  }
});
assert.deepEqual(counts, { safety: 4, example: 30, inconclusive: 28, holds: 0 });
const csv = rows.join("\n") + "\n";
if (process.argv[2] === "--csv") process.stdout.write(csv);
else {
  assert.equal(read("contract_mutations.csv").replace(/\r\n/g, "\n"), csv);
  console.log("62 changes. 4 safety violations, 30 failed examples, 28 inconclusive, 0 passed.");
}
