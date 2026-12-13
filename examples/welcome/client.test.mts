// TypeScript test client for three fixed snapshots. Node 24 strips types at runtime.
import { strict as assert } from "node:assert";
import { readFileSync } from "node:fs";
import { test } from "node:test";

type Body = { message: string };
type Response = { status: number; content_type: string; body: Body };
type Case = { args: [{name: string; language?: string}]; expected: Body };
const read = (path: string) => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));

const contract: {cases: Case[]} = read("./welcome-behavior.json");
const replies: Record<string, Response[]> = read("./responses.json");
const mode = process.env.WELCOME_MODE ?? "";
assert.ok(["baseline", "regression", "candidate"].includes(mode));
const names = ["default language", "Spanish requested", "unsupported language"];
assert.equal(contract.cases.length, names.length);
const results = replies[mode];
assert.ok(results);
assert.equal(results.length, names.length);

function originalClient(body: Body): string {
  assert.deepEqual(Object.keys(body), ["message"]);
  assert.equal(typeof body.message, "string");
  return body.message;
}

contract.cases.forEach((example, index) => {
  const name = names[index];
  assert.ok(name);
  test(name, () => {
    const response = results[index];
    assert.ok(response);
    assert.equal(response.status, 200);
    assert.equal(response.content_type, "application/json");
    assert.equal(originalClient(response.body), example.expected.message);
  });
});
