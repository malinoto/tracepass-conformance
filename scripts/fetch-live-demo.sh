#!/usr/bin/env bash
# Fetch the public demo battery passports as served to anyone: a passport's plain JSON
# (EN 18216 content negotiation) is its Commission publication document, the "pub"
# tier. The passport host requires HTTP/2 (EN 18216).
# Usage: fetch-live-demo.sh <out dir>   (writes ev-demo.pub.json and lmt-demo.pub.json)
set -euo pipefail
mkdir -p "$1"
fetch() {
  curl -sS --fail --http2 --max-time 30 -H 'Accept: application/json' "$2" -o "$1/$3"
  echo "fetched $2 ($(wc -c < "$1/$3") bytes)"
}
fetch "$1" https://id.tracepass.eu/01/99999999999997/21/6B27A0000001 ev-demo.pub.json
fetch "$1" https://id.tracepass.eu/01/99999999999997/21/6B27A0000002 lmt-demo.pub.json
