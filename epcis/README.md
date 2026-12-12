# EPCIS 2.0 events

EPCIS is GS1's standard for supply-chain events: what happened to which item, when,
where and why. A battery passport's history (made, sold, repaired, recycled) can be
exchanged as EPCIS events between systems that never talked before.

## The events

[`scripts/epcis-build.mjs`](../scripts/epcis-build.mjs) builds one battery's life as
five events with the latest published version of the open-source
[`@tracepass/dpp-epcis`](https://www.npmjs.com/package/@tracepass/dpp-epcis) package:
manufactured (a TransformationEvent), commissioned, sold, repaired, sent to recycling.
Identifiers are GS1's example range.

## The checks

1. **GS1's EPCIS 2.0 JSON Schema** ([`scripts/epcis-json-schema.mjs`](../scripts/epcis-json-schema.mjs)),
   with ajv.
2. **GS1's EPCIS 2.0 SHACL shapes** ([`scripts/epcis_shacl.py`](../scripts/epcis_shacl.py)),
   with pySHACL. GS1's shapes file has a defect that a strict SHACL engine refuses
   (some shapes are typed as node shapes but carry a path); the script corrects it in
   memory, never in the file, and reports how many shapes it changed.
3. **Round trip through OpenEPCIS** ([`scripts/epcis-roundtrip.mjs`](../scripts/epcis-roundtrip.mjs),
   [`scripts/epcis_compare.py`](../scripts/epcis_compare.py)). The events are captured
   into [OpenEPCIS](https://github.com/openepcis) Community Edition, an independent
   open-source EPCIS 2.0 repository, run from [`openepcis/docker-compose.yml`](openepcis/docker-compose.yml)
   (image pinned by digest). The capture must succeed with one-fails-all error
   handling. Each event is then queried back by its event ID, and the battery's whole
   life once more by its identifier (`MATCH_anyEPC`, which must return every event).
   Each returned event is compared with the one sent as an RDF graph built with GS1's
   context, so a different JSON spelling of the same meaning (`2026-11-20T06:30:00.000Z`
   returned as `2026-11-20T06:30:00Z`) is not a difference, while any change of
   meaning is. Identifiers must come back unchanged.

GS1's artefacts are downloaded from ref.gs1.org and checked against the SHA-256 in
[`gs1-artefacts.txt`](gs1-artefacts.txt).

## The planted defects

Validation ([`scripts/epcis_controls.py`](../scripts/epcis_controls.py)): six copies,
each with one defect in the commissioning event. The JSON Schema must reject all six
at the changed member. GS1's SHACL shapes cover three of them (missing action, invalid
action, missing event time) and must reject those; the other three (an event time that
is not a time, a business step and an EPC that are not URIs) are not covered by GS1's
shapes, and the run checks that they still pass, so a change in GS1's shapes is
noticed either way.

Round trip: five copies of the events read back, each with one change of meaning (a
different business step, a different EPC serial, a different location, a dropped
disposition, the event time one second later). The comparison must report exactly the
changed event every time.

## What the round trip does not cover

TracePass's extension members (prefix `tracepass:`) are removed before capture,
because OpenEPCIS refuses an extension namespace it has no schema for. The comparison
covers the GS1-defined members, and each run lists the removed members per event.
