// Checks that openapi.json is a sound OpenAPI 3.0.3 description, that openapi.yaml says the same,
// and that every file in data/ fits the schema the description gives for it. Node 18+, no packages.
import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const read = (f) => fs.readFileSync(path.join(root, f), "utf8");
const spec = JSON.parse(read("openapi.json"));

assert.equal(spec.openapi, "3.0.3");
assert.ok(spec.info.title && spec.info.version && spec.info.description);
assert.equal(spec.info.summary, undefined, "info.summary belongs to OpenAPI 3.1");
assert.equal(spec.info.contact.email, "info@taza.ae");
assert.equal(spec.servers.length, 1, "one server: the static files");
assert.equal(spec.servers[0].url, "https://taza-ae.github.io/dubai-open-data-api/data");

function resolve(ref) {
  assert.ok(ref.startsWith("#/"), "only local references: " + ref);
  return ref.slice(2).split("/").reduce((o, k) => { assert.ok(o && k in o, "broken reference " + ref); return o[k]; }, spec);
}
function fits(v, s, at) {
  if (s.$ref) s = resolve(s.$ref);
  if (v === null) { assert.ok(s.nullable, at + ": null where the schema has no nullable"); return; }
  if (!s.type) return;
  if (s.type === "object") {
    assert.ok(typeof v === "object" && !Array.isArray(v), at + ": not an object");
    for (const k of s.required || []) assert.ok(k in v, at + ": missing " + k);
    for (const [k, x] of Object.entries(v)) { assert.ok(s.properties && k in s.properties, at + ": key not in the schema: " + k); fits(x, s.properties[k], at + "." + k); }
  } else if (s.type === "array") {
    assert.ok(Array.isArray(v), at + ": not an array");
    v.forEach((x, i) => fits(x, s.items || {}, at + "[" + i + "]"));
  } else if (s.type === "integer") assert.ok(Number.isInteger(v), at + ": not an integer");
  else if (s.type === "number") assert.equal(typeof v, "number", at + ": not a number");
  else assert.equal(typeof v, s.type, at + ": not a " + s.type);
}

const ids = new Set();
let files = 0;
for (const [p, item] of Object.entries(spec.paths)) {
  assert.deepEqual(Object.keys(item), ["get"], p + ": static files answer GET only");
  const op = item.get;
  assert.ok(op.operationId && !ids.has(op.operationId), "operationId missing or repeated at " + p);
  ids.add(op.operationId);
  assert.equal(op.parameters, undefined, p + ": a static file takes no parameters");
  const file = path.join("data", p.slice(1));
  assert.ok(fs.existsSync(path.join(root, file)), "no such file: " + file);
  fits(JSON.parse(read(file)), op.responses["200"].content["application/json"].schema, file);
  files++;
}
assert.equal(files, fs.readdirSync(path.join(root, "data")).filter((f) => f.endsWith(".json")).length, "every file in data/ is described");

// The YAML copy: same paths, same schema names, same version.
const y = read("openapi.yaml");
for (const p of Object.keys(spec.paths)) assert.ok(y.includes(JSON.stringify(p) + ":"), "openapi.yaml lacks " + p);
for (const n of Object.keys(spec.components.schemas)) assert.ok(y.includes("\n    " + n + ":"), "openapi.yaml lacks schema " + n);
assert.ok(y.includes('version: "' + spec.info.version + '"'));

// A few values that must hold whatever the edition.
const j = (f) => JSON.parse(read("data/" + f));
const yields = j("dubai-net-yields-2026.json"), rates = j("uae-base-rate.json"), rules = j("dubai-property-rules.json");
assert.equal(yields.count, yields.areas.length);
for (const a of yields.areas) assert.ok(a.net_yield_pct < a.gross_yield_pct, a.area);
assert.equal(rates.count, rates.rates.length);
assert.equal(rates.latest_rate_pct, rates.rates.at(-1).rate_pct);
assert.equal(rules.count, rules.rules.length);
for (const r of rules.rules) assert.ok(r.source_urls.length >= 1 && r.source_urls.every((u) => u.startsWith("https://")), r.id);
const mk = j("makani-samples.json");
const two = mk.decode_samples.find((d) => d.ambiguous);
assert.equal(two.candidates.length, 2);
assert.deepEqual(two.candidates.map((c) => c.region), ["dubai", "hatta"]);

console.log(`PASS: OpenAPI 3.0.3 description sound, ${files} data files fit their schemas.`);
