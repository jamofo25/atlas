#!/usr/bin/env node
'use strict';
// Usage: node lib/pptx/cli.js <deck.json> <out.pptx>
// Exit 1 with "Slide N (type): reason" when content does not fit or a field is missing.
const fs = require('fs');
const path = require('path');
const { build, CapacityError } = require('./build');

async function main() {
  const [inFile, outFile] = process.argv.slice(2);
  if (!inFile || !outFile) {
    console.error('Usage: node lib/pptx/cli.js <deck.json> <out.pptx>');
    process.exit(2);
  }
  const deck = JSON.parse(fs.readFileSync(inFile, 'utf8'));
  try {
    const { buffer, warnings } = await build(deck, { baseDir: path.dirname(path.resolve(inFile)) });
    fs.writeFileSync(outFile, buffer);
    warnings.forEach((w) => console.error(`WARN ${w}`));
    console.log(`OK ${outFile} (${deck.slides.length} slides)`);
  } catch (e) {
    if (e instanceof CapacityError) {
      console.error(`FAIL ${e.message}`);
      process.exit(1);
    }
    throw e;
  }
}

main().catch((e) => { console.error(e.stack || String(e)); process.exit(1); });
