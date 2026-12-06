#!/usr/bin/env node
'use strict';
// Usage: node lib/pptx/check.js <deck.pptx>
// Independent check of a built (or hand-edited) deck against tokens.json.
// ERROR (exit 1): color outside the palette, font other than the token font, shape outside the slide,
//   text that overflows its box, em dash. WARN: dollar amounts (no pricing on slides), slides with no text.
require('./vendor-path');
const fs = require('fs');
const JSZip = require('jszip');
const T = require('./tokens.json');
const M = require('./measure');

const EMU = 914400;
const ALLOWED = new Set([...Object.values(T.colors), ...T.chartColors].map((c) => c.toUpperCase()));
const BULLET_FONTS = new Set(['Arial', 'Wingdings', 'Symbol', 'Courier New']);
const num = (re, s, d) => { const m = re.exec(s); return m ? Number(m[1]) : d; };
const decode = (s) => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');

function textOf(xml) {
  return [...xml.matchAll(/<a:p>([\s\S]*?)<\/a:p>/g)].map((p) => decode([...p[1].matchAll(/<a:t>([\s\S]*?)<\/a:t>/g)].map((t) => t[1]).join(''))).filter(Boolean);
}

/** Estimated text height (inches) of one <p:sp> text body; null when the shape has no text. */
function overflow(sp) {
  const xf = /<a:off x="(-?\d+)" y="(-?\d+)"\/>\s*<a:ext cx="(\d+)" cy="(\d+)"\/>/.exec(sp);
  const body = /<p:txBody>([\s\S]*?)<\/p:txBody>/.exec(sp);
  if (!xf || !body) return null;
  const w = Number(xf[3]) / EMU;
  const h = Number(xf[4]) / EMU;
  const bp = (/<a:bodyPr([^>]*)/.exec(body[1]) || ['', ''])[1];
  const ins = (k, d) => num(new RegExp(`${k}="(\\d+)"`), bp, d * EMU) / EMU;
  const iw = w - ins('lIns', 0.1) - ins('rIns', 0.1);
  const ih = h - ins('tIns', 0.05) - ins('bIns', 0.05);
  let total = 0;
  let any = false;
  for (const p of body[1].matchAll(/<a:p>([\s\S]*?)<\/a:p>/g)) {
    const px = p[1];
    const rs = [...px.matchAll(/<a:r>\s*<a:rPr([^>]*)>[\s\S]*?<a:t>([\s\S]*?)<\/a:t>\s*<\/a:r>/g)];
    const text = decode(rs.map((r) => r[2]).join(''));
    const ppr = (/<a:pPr([^>]*)>/.exec(px) || ['', ''])[1];
    const endSz = num(/<a:endParaRPr[^>]*sz="(\d+)"/, px, 1800) / 100;
    const sz = rs.length ? Math.max(...rs.map((r) => num(/sz="(\d+)"/, r[1], 1800) / 100)) : endSz;
    const bold = rs.some((r) => /\bb="1"/.test(r[1]));
    const spc = rs.length ? num(/spc="(-?\d+)"/, rs[0][1], 0) / 100 : 0;
    const ls = num(/<a:lnSpc>\s*<a:spcPct val="(\d+)"/, px, 100000) / 100000;
    const aft = num(/<a:spcAft>\s*<a:spcPts val="(\d+)"/, px, 0) / 7200;
    const marL = num(/marL="(\d+)"/, ppr, 0) / EMU;
    if (text.trim()) any = true;
    total += M.height(text, sz, iw - marL, { bold, spacing: spc, lineSpacing: ls }) + aft;
  }
  if (!any) return null;
  return { est: total, h: ih, w };
}

async function check(file) {
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const errors = [];
  const warns = [];
  const names = Object.keys(zip.files);
  const slides = names.filter((n) => /^ppt\/slides\/slide\d+\.xml$/.test(n)).sort((a, b) => Number(a.match(/\d+/)[0]) - Number(b.match(/\d+/)[0]));
  const parts = [...slides, ...names.filter((n) => /^ppt\/(slideMasters\/slideMaster|slideLayouts\/slideLayout|charts\/chart)\d+\.xml$/.test(n))];
  const W = T.slide.w;
  const H = T.slide.h;
  for (const name of parts) {
    const xml = await zip.file(name).async('string');
    const where = name.replace(/^ppt\//, '').replace(/\.xml$/, '');
    const bad = [...new Set([...xml.matchAll(/srgbClr val="([0-9A-Fa-f]{6})"/g)].map((m) => m[1].toUpperCase()).filter((c) => !ALLOWED.has(c)))];
    if (bad.length) errors.push(`${where}: colors outside the palette: ${bad.join(', ')}`);
    const fonts = new Set();
    for (const m of xml.matchAll(/<a:(latin|ea|cs|buFont|sym)\b[^>]*typeface="([^"]*)"/g)) {
      const [, tag, face] = m;
      if (!face || face.startsWith('+')) continue;
      if (tag === 'buFont' || tag === 'sym') { if (!BULLET_FONTS.has(face) && face !== T.font) fonts.add(face); continue; }
      if (face !== T.font) fonts.add(face);
    }
    if (fonts.size) errors.push(`${where}: fonts other than ${T.font}: ${[...fonts].join(', ')}`);
    if (!name.startsWith('ppt/slides/')) continue;
    for (const m of xml.matchAll(/<a:off x="(-?\d+)" y="(-?\d+)"\/>\s*<a:ext cx="(\d+)" cy="(\d+)"\/>/g)) {
      const [x, y, cx, cy] = m.slice(1).map((v) => Number(v) / EMU);
      if (x < -0.02 || y < -0.02 || x + cx > W + 0.02 || y + cy > H + 0.02) errors.push(`${where}: shape outside the slide at x=${x.toFixed(2)} y=${y.toFixed(2)}`);
    }
    for (const sp of xml.matchAll(/<p:sp>([\s\S]*?)<\/p:sp>/g)) {
      const o = overflow(sp[1]);
      if (o && o.est > o.h * 1.08 + 0.05) {
        const t = textOf(sp[1]).join(' ').slice(0, 50);
        errors.push(`${where}: text overflows its box ("${t}", needs ~${o.est.toFixed(2)}in, has ${o.h.toFixed(2)}in)`);
      }
    }
    const text = textOf(xml).join('\n');
    if (text.includes('\u2014')) errors.push(`${where}: em dash in slide text`);
    const money = text.match(/\$\s?\d[\d,.]*\s?[KMB]?\+?(\/\w+)?/g);
    if (money) warns.push(`${where}: dollar amount(s) ${[...new Set(money)].join(', ')}. No pricing on slides; confirm these are not prices`);
    if (!text.trim() && !/<p:pic>|<p:graphicFrame>/.test(xml)) warns.push(`${where}: slide has no text`);
  }
  const notes = names.filter((n) => /^ppt\/notesSlides\/notesSlide\d+\.xml$/.test(n));
  let withNotes = 0;
  for (const n of notes) {
    const t = textOf(await zip.file(n).async('string')).join(' ').replace(/\b\d+\b/g, '').trim();
    if (t) withNotes += 1;
  }
  return { slides: slides.length, withNotes, errors, warns };
}

if (require.main === module) {
  const file = process.argv[2];
  if (!file) { console.error('Usage: node lib/pptx/check.js <deck.pptx>'); process.exit(2); }
  check(file).then((r) => {
    r.errors.forEach((e) => console.log(`ERROR ${e}`));
    r.warns.forEach((w) => console.log(`WARN ${w}`));
    console.log(`${r.errors.length ? 'FAIL' : 'OK'} ${r.slides} slides, speaker notes on ${r.withNotes}, ${r.errors.length} errors, ${r.warns.length} warnings`);
    process.exit(r.errors.length ? 1 : 0);
  }).catch((e) => { console.error(e.stack || String(e)); process.exit(1); });
}

module.exports = { check };
