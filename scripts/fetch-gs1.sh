#!/usr/bin/env bash
# Download GS1's EPCIS 2.0 artefacts listed in epcis/gs1-artefacts.txt into <out dir>
# and check each SHA-256. Usage: fetch-gs1.sh <out dir>
set -euo pipefail
cd "$(dirname "$0")/.."
out=$1; mkdir -p "$out"
grep -v '^#' epcis/gs1-artefacts.txt | while read -r sha file url; do
  [ -z "$sha" ] && continue
  curl -sS --fail -L --max-time 60 "$url" -o "$out/$file"
  got=$(sha256sum "$out/$file" | cut -d' ' -f1)
  if [ "$got" != "$sha" ]; then
    echo "GS1 artefact changed: $url (expected $sha, got $got)" >&2; exit 1
  fi
  echo "ok $file"
done
