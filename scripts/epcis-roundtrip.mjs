// Capture the EPCIS document under test into OpenEPCIS and read every event back.
//
// OpenEPCIS refuses extension members whose namespace has no registered schema, so the
// TracePass extension members (prefix "tracepass:") are removed before capture, and
// the comparison covers the GS1-defined members only; the comparison lists the
// removed members per event. Capture runs with GS1-Capture-Error-Behaviour: rollback,
// so one refused event fails the whole capture, and the job must report success.
// Each event is then queried back by its eventID (EQ_eventID), and the whole life of
// the battery once more by its identifier (MATCH_anyEPC, which must return every event,
// TransformationEvent output included).
//
// usage: node scripts/epcis-roundtrip.mjs <OpenEPCIS base URL> <sent.jsonld> <captured.jsonld> <readback.jsonld> <query report.json>
import { readFileSync, writeFileSync } from "node:fs";

const [base, sentPath, capturedPath, readbackPath, queryReportPath] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const H = { "GS1-EPCIS-Version": "2.0.0", Accept: "application/ld+json" };

const sent = JSON.parse(readFileSync(sentPath, "utf8"));
const captured = structuredClone(sent);
captured["@context"] = [captured["@context"]].flat().filter((c) => !(c && typeof c === "object" && "tracepass" in c));
for (const e of captured.epcisBody.eventList) for (const k of Object.keys(e)) if (k.startsWith("tracepass:")) delete e[k];
writeFileSync(capturedPath, JSON.stringify(captured, null, 2) + "\n");
const ids = captured.epcisBody.eventList.map((e) => e.eventID);
const epc = captured.epcisBody.eventList.flatMap((e) => e.epcList ?? e.outputEPCList ?? [])[0];

const res = await fetch(`${base}/capture`, {
  method: "POST",
  headers: { ...H, "Content-Type": "application/ld+json", "GS1-Capture-Error-Behaviour": "rollback" },
  body: JSON.stringify(captured),
});
const location = res.headers.get("location");
if (res.status !== 202 || !location) throw new Error(`capture answered ${res.status}: ${(await res.text()).slice(0, 500)}`);
let job;
for (let i = 0; i < 90; i++) {
  await sleep(2000);
  job = await (await fetch(new URL(location, base), { headers: H })).json();
  if (!job.running) break;
}
if (!job || job.running || !job.success) throw new Error(`capture job did not succeed: ${JSON.stringify(job).slice(0, 800)}`);
console.log(`captured ${ids.length} events (job ${location.split("/").pop()}, success)`);

const query = async (params) => {
  const r = await fetch(`${base}/events?${new URLSearchParams(params)}`, { headers: H });
  if (!r.ok) throw new Error(`query ${JSON.stringify(params)} answered ${r.status}: ${(await r.text()).slice(0, 300)}`);
  return (await r.json()).epcisBody?.queryResults?.resultsBody?.eventList ?? [];
};

// Captured events reach the query index asynchronously: wait until each is there.
const back = new Map();
for (let i = 0; i < 60 && back.size < ids.length; i++) {
  for (const id of ids) if (!back.has(id)) for (const e of await query({ EQ_eventID: id })) back.set(e.eventID, e);
  if (back.size < ids.length) await sleep(2000);
}
const missing = ids.filter((id) => !back.has(id));
if (missing.length) throw new Error(`not queryable after capture: ${missing.join(", ")}`);
const byEpc = await query({ MATCH_anyEPC: epc, perPage: "100" });
const anyEpcIds = new Set(byEpc.map((e) => e.eventID));
const anyEpcMissing = ids.filter((id) => !anyEpcIds.has(id));
console.log(`read back ${back.size} of ${ids.length} by eventID; MATCH_anyEPC ${epc} returned ${byEpc.length}` +
  (anyEpcMissing.length ? `, missing ${anyEpcMissing.join(", ")}` : ", all of them"));

writeFileSync(readbackPath, JSON.stringify({
  "@context": ["https://ref.gs1.org/standards/epcis/2.0.0/epcis-context.jsonld"],
  type: "EPCISQueryDocument", schemaVersion: "2.0", creationDate: new Date().toISOString(),
  epcisBody: { queryResults: { queryName: "EQ_eventID per event", resultsBody: { eventList: ids.map((id) => back.get(id)) } } },
}, null, 2) + "\n");
writeFileSync(queryReportPath, JSON.stringify({
  openepcis: base, captureJob: location.split("/").pop(), captureSuccess: true,
  eqEventId: { asked: ids.length, returned: back.size },
  matchAnyEpc: { epc, returned: byEpc.length, missing: anyEpcMissing },
}, null, 2) + "\n");
if (anyEpcMissing.length) process.exit(1);
