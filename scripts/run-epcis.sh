#!/usr/bin/env bash
# Run every EPCIS check: build the events with the published @tracepass/dpp-epcis,
# download GS1's artefacts (hash-checked), validate against GS1's JSON Schema and SHACL
# shapes with the planted-defect controls, then, when OPENEPCIS_URL is set, the round
# trip through OpenEPCIS and the comparison. Reports go to build/reports/. Fails if any
# outcome is not the expected one, or if REQUIRE_ROUNDTRIP=1 and no OpenEPCIS is given.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-.venv/bin/python}
B=build
mkdir -p "$B/reports" "$B/epcis"
rm -rf "$B/epcis"/* "$B/gs1"

node scripts/epcis-build.mjs "$B/epcis/sent.jsonld"
bash scripts/fetch-gs1.sh "$B/gs1"
"$PY" -I scripts/epcis_controls.py "$B/epcis/sent.jsonld" "$B/epcis/controls"

status=0
node scripts/epcis-json-schema.mjs "$B/gs1/epcis-json-schema.json" "$B/epcis/sent.jsonld" \
  "$B/epcis/controls/manifest.json" "$B/reports/epcis-json-schema.json" || status=1
"$PY" -I scripts/epcis_shacl.py "$B/gs1/epcis-context.jsonld" "$B/gs1/epcis-shacl.ttl" "$B/epcis/sent.jsonld" \
  "$B/epcis/controls/manifest.json" "$B/reports/epcis-shacl.json" || status=1

if [ -n "${OPENEPCIS_URL:-}" ]; then
  for i in $(seq 1 90); do
    curl -fsS -o /dev/null "$OPENEPCIS_URL/q/health" && break
    [ "$i" = 90 ] && { echo "OpenEPCIS at $OPENEPCIS_URL is not healthy" >&2; exit 1; }
    sleep 2
  done
  node scripts/epcis-roundtrip.mjs "$OPENEPCIS_URL" "$B/epcis/sent.jsonld" "$B/epcis/captured.jsonld" \
    "$B/epcis/readback.jsonld" "$B/reports/epcis-roundtrip-query.json" || status=1
  if [ -f "$B/epcis/readback.jsonld" ]; then
    "$PY" -I scripts/epcis_compare.py "$B/gs1/epcis-context.jsonld" "$B/epcis/captured.jsonld" \
      "$B/epcis/readback.jsonld" "$B/reports/epcis-roundtrip.json" || status=1
  fi
elif [ "${REQUIRE_ROUNDTRIP:-0}" = "1" ]; then
  echo "REQUIRE_ROUNDTRIP=1 but OPENEPCIS_URL is not set" >&2; status=1
else
  echo "OPENEPCIS_URL not set: round trip skipped"
fi
exit $status
