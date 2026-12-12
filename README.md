# TracePass conformance evidence

[![Commission data model](https://github.com/malinoto/tracepass-conformance/actions/workflows/commission.yml/badge.svg)](https://github.com/malinoto/tracepass-conformance/actions/workflows/commission.yml)
[![EPCIS 2.0](https://github.com/malinoto/tracepass-conformance/actions/workflows/epcis.yml/badge.svg)](https://github.com/malinoto/tracepass-conformance/actions/workflows/epcis.yml)

Checks of what [TracePass](https://www.tracepass.eu) produces against the published
artefacts of the standards it implements, run with open-source validators that
TracePass did not write. Every check runs again on every change and every day, in
GitHub Actions, and each run's results are public: open a run under **Actions**, read
its summary, or download its reports.

Each check also runs a set of **planted defects**: copies of the documents with one
known error each. A run passes only if every planted defect is rejected, for the right
reason. A validator that silently stopped checking would let one through, and the run
would fail. The branch [`proof-ci-goes-red`](https://github.com/malinoto/tracepass-conformance/tree/proof-ci-goes-red)
shows it: it carries a broken document and a planted change the comparison is
made blind to, and its runs are red.

| Folder | What is checked | Against | Runs |
|---|---|---|---|
| [`commission/`](commission/) | Battery passports in the European Commission's DPP data model: EV, LMT and industrial batteries, the public view and the three restricted tiers, and the two live public demo passports | The Commission's DPP Registry semantic package 1.0.0 (core + batteries): its JSON Schemas (ajv) and its SHACL shapes (pySHACL) | every change, daily |
| [`epcis/`](epcis/) | EPCIS 2.0 events built by the open-source [`@tracepass/dpp-epcis`](https://www.npmjs.com/package/@tracepass/dpp-epcis) package for one battery's life | GS1's EPCIS 2.0 JSON Schema and SHACL shapes, then capture into and query back from [OpenEPCIS](https://github.com/openepcis), an independent open-source EPCIS repository | every change, daily |
| [`citations/`](citations/) | That every field the open DPP schemas mark as required cites the act requiring it, with a quote found in the act's text | The stored text of each act | every change, in [`tracepass-dpp-schemas`](https://github.com/malinoto/tracepass-dpp-schemas) |

## What this proves, and what it does not

- It proves that the documents and events here pass the standards' own validation
  artefacts, and that the checks would notice the defects planted in them.
- It is **not a certification**. There is no EU certification for DPP software or
  service providers today, and the Commission's DPP Registry has not assessed a
  TracePass passport: registration in its production environment is not open yet.
- The Commission-model documents are demo and test passports, not customer data. They
  are produced by TracePass's own transform, exported to this repository whenever that
  code changes. The two live demo passports are fetched as any visitor would fetch them.
- The EPCIS round trip covers the GS1-defined members of each event. TracePass's own
  extension members are removed before capture, because OpenEPCIS refuses an extension
  namespace it has no schema for; each run lists what was removed.
- The citation checks prove each quote is real text of the act. Whether the cited
  provision is the right one for the field is human reading.

Results of GEFEG's BatteryPass-Ready test suite (EN 18222) are stated on
[tracepass.eu/trust](https://www.tracepass.eu/trust).

## Run it yourself

Requirements: Node.js 22 or later, Python 3.12, and Docker for the EPCIS round trip.

```bash
npm ci
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

bash scripts/run-commission.sh          # OFFLINE=1 skips the live demo passports

docker compose -f epcis/openepcis/docker-compose.yml up -d
OPENEPCIS_URL=http://127.0.0.1:8080 bash scripts/run-epcis.sh
docker compose -f epcis/openepcis/docker-compose.yml down -v
```

Reports are written to `build/reports/`; `python scripts/summary.py build/reports`
prints them as tables. A run exits non-zero if any outcome is not the expected one.

## Licences

This repository's own files are under the [Apache License 2.0](LICENSE). The
Commission's semantic package in [`third_party/`](third_party/) is © European
Commission under the EUPL 1.2, included unmodified. GS1's EPCIS artefacts are not
redistributed: the scripts download them from ref.gs1.org and check each file's
SHA-256 against [`epcis/gs1-artefacts.txt`](epcis/gs1-artefacts.txt).
