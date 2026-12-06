'use strict';
// Rough Calibri text metrics, shared by the builder (layout and capacity) and check.js (overflow).
// Widths are in em units per character class. Deliberately a little generous so estimates err toward "does not fit".

const NARROW = new Set([...'iljtfrI!.,;:\'"|()[]{}/']);
const WIDE = new Set([...'mwMW@%']);

function charEm(ch, bold) {
  let w;
  if (ch === ' ') w = 0.23;
  else if (NARROW.has(ch)) w = 0.3;
  else if (WIDE.has(ch)) w = 0.82;
  else if (/[A-Z]/.test(ch)) w = 0.6;
  else if (/[0-9]/.test(ch)) w = 0.51;
  else if (/[a-z]/.test(ch)) w = 0.49;
  else w = 0.55;
  return bold ? w * 1.05 : w;
}

/** Width of a string in inches at a point size (charSpacing in points per character). */
function width(str, pt, { bold = false, spacing = 0 } = {}) {
  let em = 0;
  for (const ch of String(str)) em += charEm(ch, bold);
  return (em * pt + spacing * String(str).length) / 72;
}

/** Number of wrapped lines for one paragraph in a box of widthIn inches. */
function lines(str, pt, widthIn, opts = {}) {
  const s = String(str == null ? '' : str);
  if (!s.trim()) return 1;
  let count = 0;
  for (const para of s.split('\n')) {
    const words = para.split(/\s+/).filter(Boolean);
    if (!words.length) { count += 1; continue; }
    let n = 1;
    let cur = 0;
    const space = width(' ', pt, opts);
    for (const w of words) {
      const ww = width(w, pt, opts);
      if (cur === 0) cur = ww;
      else if (cur + space + ww <= widthIn) cur += space + ww;
      else { n += 1; cur = ww; }
      while (cur > widthIn) { n += 1; cur -= widthIn; } // a single word longer than the box
    }
    count += n;
  }
  return count;
}

/** Height in inches of a paragraph block. lineSpacing is a multiple of 1.2 x font size (PowerPoint single). */
function height(str, pt, widthIn, opts = {}) {
  const ls = opts.lineSpacing || 1.0;
  return (lines(str, pt, widthIn, opts) * pt * 1.2 * ls) / 72;
}

module.exports = { width, lines, height };
