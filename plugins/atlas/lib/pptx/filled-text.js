#!/usr/bin/env node
'use strict';
// Usage: node lib/pptx/filled-text.js <deck.pptx> | python3 scripts/lint_voice.py -
// Prints every slide's text and speaker notes, one paragraph per line, for the voice lint and secret scan.
// The fixed footer tagline from the slide master is not printed.
require('./vendor-path');
const fs = require('fs');
const JSZip = require('jszip');

const decode = (s) => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
const paras = (xml) => [...xml.matchAll(/<a:p>([\s\S]*?)<\/a:p>/g)].map((p) => decode([...p[1].matchAll(/<a:t>([\s\S]*?)<\/a:t>/g)].map((t) => t[1]).join(''))).filter((t) => t.trim());

async function main() {
  const file = process.argv[2];
  if (!file) { console.error('Usage: node lib/pptx/filled-text.js <deck.pptx>'); process.exit(2); }
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const byNum = (re) => Object.keys(zip.files).filter((n) => re.test(n)).sort((a, b) => Number(a.match(/(\d+)\.xml$/)[1]) - Number(b.match(/(\d+)\.xml$/)[1]));
  const out = [];
  for (const n of byNum(/^ppt\/slides\/slide\d+\.xml$/)) {
    out.push(`[slide ${n.match(/(\d+)\.xml$/)[1]}]`, ...paras(await zip.file(n).async('string')));
  }
  for (const n of byNum(/^ppt\/notesSlides\/notesSlide\d+\.xml$/)) {
    const t = paras(await zip.file(n).async('string')).filter((p) => !/^\d+$/.test(p.trim()));
    if (t.length) out.push(`[notes ${n.match(/(\d+)\.xml$/)[1]}]`, ...t);
  }
  process.stdout.write(out.join('\n') + '\n');
}

main().catch((e) => { console.error(e.stack || String(e)); process.exit(1); });
