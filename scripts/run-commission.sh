#!/usr/bin/env bash
# Run every Commission-model check: write the planted-defect controls, fetch the live
# demo passports (unless OFFLINE=1), then the JSON Schemas and the SHACL shapes (with and
# without RDFS inference). Reports go to build/reports/. Fails if any outcome is not
# the expected one.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-.venv/bin/python}
PKG=third_party/commission-dpp-semantic-package-1.0.0
DOCS=commission/documents
B=build
rm -rf "$B/controls" "$B/live" "$B"/reports/commission-*
mkdir -p "$B/reports"

# The Commission's files must be the ones published, byte for byte.
(cd "$PKG" && sha256sum --check --quiet CHECKSUMS.sha256) && echo "Commission package: every file matches CHECKSUMS.sha256"

"$PY" -I scripts/commission_controls.py "$DOCS" "$B/controls"

EXTRA=()
if [ "${OFFLINE:-0}" != "1" ]; then
  bash scripts/fetch-live-demo.sh "$B/live"
  EXTRA=("$B/live/ev-demo.pub.json:evb:pub" "$B/live/lmt-demo.pub.json:lmt:pub")
fi

status=0
node scripts/commission-json-schema.mjs "$PKG" "$DOCS" "$B/controls/manifest.json" "$B/reports/commission-json-schema.json" "${EXTRA[@]}" || status=1
for inf in none rdfs; do
  args=()
  for e in "${EXTRA[@]}"; do args+=(--extra "$e"); done
  "$PY" -I scripts/commission_shacl.py --pkg "$PKG" --documents "$DOCS" --controls "$B/controls/manifest.json" \
    --inference "$inf" --out "$B/reports/commission-shacl-$inf.json" "${args[@]}" || status=1
done
exit $status
