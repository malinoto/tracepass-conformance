// Validate the EPCIS document under test against GS1's EPCIS 2.0 JSON Schema (ajv,
// draft-07, all errors, formats checked), then each planted-defect control, which
// must be rejected with an error at the member it changed. Any other outcome fails
// the run (exit 1).
// usage: node scripts/epcis-json-schema.mjs <epcis-json-schema.json> <sent.jsonld> <controls manifest> <report.json>
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { basename, dirname } from "node:path";
import Ajv from "ajv";
import addFormats from "ajv-formats";

const [schemaPath, sentPath, manifestPath, out] = process.argv.slice(2);
const readJson = (f) => JSON.parse(readFileSync(f, "utf8"));
const ajv = new Ajv({ allErrors: true, strict: false });
addFormats(ajv);
const schema = readJson(schemaPath);
const validate = ajv.compile(schema);

const results = [];
let unexpected = 0;
const check = (set, file, expect, member, event) => {
  const valid = validate(readJson(file));
  const errors = valid ? [] : validate.errors;
  const atMember = errors.some((e) =>
    e.instancePath.startsWith(`/epcisBody/eventList/${event}/${member}`) ||
    (e.instancePath === `/epcisBody/eventList/${event}` && (e.params?.missingProperty === member)));
  const asExpected = expect === "valid" ? valid : !valid && atMember;
  if (!asExpected) unexpected++;
  results.push({ set, file: basename(file), expected: expect === "valid" ? "valid" : `invalid at ${member}`, valid, asExpected, errors });
  console.log(`${asExpected ? "ok  " : "FAIL"} ${set.padEnd(8)} ${basename(file).padEnd(32)} ${valid ? "valid" : "invalid"} expected=${expect === "valid" ? "valid" : "invalid at " + member}`);
  if (!asExpected) for (const e of errors.slice(0, 10)) console.log(`       ${e.instancePath} ${e.keyword} ${e.message}`);
};

check("document", sentPath, "valid");
const MEMBER = { "no-action": "action", "bad-action": "action", "no-event-time": "eventTime",
  "event-time-not-a-time": "eventTime", "bizstep-not-a-uri": "bizStep", "epc-not-a-uri": "epcList" };
for (const c of readJson(manifestPath)) {
  check("control", c.file, "invalid", MEMBER[basename(c.file, ".jsonld")], c.event);
}

mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify({ validator: `ajv (JSON Schema draft-07, allErrors, ajv-formats)`, schema: schema.$id,
  cases: results.length, unexpected, results }, null, 2) + "\n");
console.log(`\n${results.length} cases, ${unexpected} not as expected`);
process.exit(unexpected ? 1 : 0);
