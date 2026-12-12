// Build the EPCIS 2.0 document under test with the published npm package
// @tracepass/dpp-epcis: five events in one battery's life (manufactured, commissioned,
// sold, repaired, sent to recycling). Identifiers are GS1's example range.
// usage: node scripts/epcis-build.mjs <out.jsonld>
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import * as E from "@tracepass/dpp-epcis";

const out = process.argv[2];
const version = JSON.parse(readFileSync(new URL("../node_modules/@tracepass/dpp-epcis/package.json", import.meta.url), "utf8")).version;
const EPC = "https://id.tracepass.eu/01/09506000134352/21/SN-0002";
const PASSPORT = "demo-passport-0002";
const at = { facilityGln: "9506000134376", operatorGln: "9506000164441" };
const events = [
  E.buildTransformationEvent({ eventType: "manufacturing", timestamp: "2026-11-20T06:30:00.000Z", ...at }, EPC, PASSPORT, 0),
  E.buildCommissioningEvent("2026-11-21T08:00:00.000Z", EPC, PASSPORT, at),
  E.buildOwnershipObjectEvent({ _id: "t1", reason: "sale", status: "accepted", transferredAt: "2026-11-25T10:15:00.000Z",
    fromName: "Example Battery Maker", toName: "Example Fleet Operator" }, EPC, PASSPORT),
  E.buildServiceObjectEvent({ _id: "s1", type: "repair", title: "Module 3 replaced", performedBy: "Example Service Centre",
    performedAt: "2026-12-02T13:45:00.000Z" }, EPC, PASSPORT),
  E.buildOwnershipObjectEvent({ _id: "t2", reason: "recycling", status: "accepted", transferredAt: "2026-12-10T09:00:00.000Z" }, EPC, PASSPORT),
];
const doc = { "@context": E.EPCIS_JSONLD_CONTEXT, type: "EPCISDocument", schemaVersion: "2.0",
  creationDate: "2026-12-12T12:00:00.000Z", epcisBody: { eventList: events } };
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify(doc, null, 2) + "\n");
console.log(`built ${events.length} events with @tracepass/dpp-epcis ${version} -> ${out}`);
