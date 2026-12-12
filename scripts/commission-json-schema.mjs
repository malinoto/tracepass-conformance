// Validate battery documents against the European Commission's JSON Schemas (DPP
// Registry semantic package, core + batteries 1.0.0), with ajv on the Commission's
// unmodified files (draft 2020-12, all errors, formats checked).
//
// Checks: the Commission's own per-tier samples and every per-tier document under
// test are valid; each planted-defect control has its expected outcome. The package
// has no schema for the merged document, so merged documents are left to SHACL.
// Any other outcome fails the run (exit 1).
//
// usage: node scripts/commission-json-schema.mjs <package dir> <documents dir> <controls manifest> <report.json>
//          [<extra file>:<subgroup>:<tier> ...]
import { readdirSync, readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { createRequire } from "node:module";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

const require = createRequire(import.meta.url);
const [pkg, docsDir, controlsPath, out, ...extra] = process.argv.slice(2);
const SUBGROUP = { "seed-ev": "evb", "seed-lmt": "lmt", "full-evb": "evb", "full-lmt": "lmt", "full-ind": "ind" };
const TIERS = ["pub", "res1", "res2", "res3"];

const ajv = new Ajv2020({ allErrors: true, strict: false });
addFormats(ajv);
const walk = (d) =>
  readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));
const schemaFiles = walk(pkg).filter((f) => f.endsWith(".schema.json"));
for (const f of schemaFiles) ajv.addSchema(JSON.parse(readFileSync(f, "utf8")));

const schemaId = (sg, tier) =>
  `https://repository.product-passport.ec.europa.eu/product/batteries/1.0.0/subgroup/${sg}/schemas/${tier}-${sg}.schema.json`;
const readJson = (f) => JSON.parse(readFileSync(f, "utf8"));

const cases = [];
for (const sg of ["evb", "lmt", "ind"]) {
  const d = join(pkg, `product/batteries/subgroup/${sg}/1.0.0/tests/conforms`);
  for (const t of TIERS) cases.push({ set: "commission-sample", file: join(d, `${t}-batteries-${sg}.json`), sg, tier: t, expect: "valid" });
}
for (const f of readdirSync(docsDir).filter((n) => n.endsWith(".json")).sort()) {
  const [name, tier] = f.split(".");
  if (tier === "merged") continue;
  cases.push({ set: "document", file: join(docsDir, f), sg: SUBGROUP[name], tier, expect: "valid" });
}
for (const spec of extra) {
  const i2 = spec.lastIndexOf(":");
  const i1 = spec.lastIndexOf(":", i2 - 1);
  cases.push({ set: "live", file: spec.slice(0, i1), sg: spec.slice(i1 + 1, i2), tier: spec.slice(i2 + 1), expect: "valid" });
}
for (const c of readJson(controlsPath).schema) {
  cases.push({ set: "control", file: c.file, sg: c.subgroup, tier: c.tier, expect: c.expect });
}

let unexpected = 0;
const results = [];
for (const c of cases) {
  const validate = ajv.getSchema(schemaId(c.sg, c.tier));
  if (!validate) throw new Error(`no Commission schema for ${c.sg} ${c.tier}`);
  const valid = validate(readJson(c.file));
  const asExpected = (c.expect === "valid") === valid;
  if (!asExpected) unexpected++;
  results.push({ set: c.set, file: basename(c.file), subgroup: c.sg, tier: c.tier, expected: c.expect, valid, asExpected,
    errors: valid ? [] : validate.errors });
  console.log(`${asExpected ? "ok  " : "FAIL"} ${c.set.padEnd(17)} ${basename(c.file).padEnd(42)} sg=${c.sg} tier=${c.tier.padEnd(4)} ${valid ? "valid" : "invalid"} expected=${c.expect}`);
  if (!valid && !asExpected) for (const e of validate.errors) console.log(`       ${e.instancePath || "/"} ${e.keyword} ${e.message}`);
}

mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify({
  validator: `ajv ${require("ajv/package.json").version} (JSON Schema draft 2020-12, allErrors, ajv-formats)`,
  package: "European Commission DPP Registry semantic package, core + batteries 1.0.0",
  schemaFilesLoaded: schemaFiles.length, cases: results.length, unexpected, results,
}, null, 2) + "\n");
console.log(`\n${results.length} cases, ${unexpected} not as expected`);
process.exit(unexpected ? 1 : 0);
