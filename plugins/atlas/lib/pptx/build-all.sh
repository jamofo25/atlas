#!/bin/bash
# Build every fixture into lib/pptx/out/ and run check.js on each.
set -e
cd "$(dirname "$0")"
mkdir -p out
for f in fixtures/*.json; do
  k="$(basename "$f" .json)"
  node cli.js "$f" "out/$k.pptx"
  node check.js "out/$k.pptx" | tail -1
done
