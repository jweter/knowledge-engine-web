import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const html = readFileSync(new URL("../knowledge_engine_web/templates/ask.html", import.meta.url), "utf8");
const helper = html.match(/const milliseconds = [\s\S]*?\n\s*};/);
assert.ok(helper);
const format = runInNewContext(helper[0] + "\nmilliseconds");
for (const missing of [null, undefined, false, true, "", "0", [], {}, NaN, Infinity]) {
  assert.equal(format(missing), "not recorded");
}
for (const [value, label] of [[0, "0ms"], [999, "999ms"], [1050, "1.1s"], [1250, "1.3s"]]) {
  assert.equal(format(value), label);
}
