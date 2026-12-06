'use strict';
// Zypheryon deck builder. deck.json in, branded .pptx out. Schema and capacities: README.md.
// Every color, font, and size comes from tokens.json. Layouts never shrink type: content that does not fit
// throws a CapacityError naming the slide, so the skill splits the slide instead.
require('./vendor-path');
const fs = require('fs');
const path = require('path');
const PptxGenJS = require('pptxgenjs');
const JSZip = require('jszip');
const T = require('./tokens.json');
const M = require('./measure');

const C = T.colors;
const F = T.font;
const G = T.grid;
const TY = T.type;
const CW = G.right - G.left;
const LOGO = path.join(__dirname, '..', '..', 'templates', 'branding', 'pptx', 'zypheryon-logo.png');
const LOGO_RATIO = 436 / 300;

class CapacityError extends Error {}

// ---------- text helpers ----------
const plain = (s) => String(s == null ? '' : s).replace(/\*\*(.+?)\*\*/g, '$1');
const pad2 = (n) => String(n).padStart(2, '0');

/** Split "**accent**" markup into pptxgenjs runs. */
function runs(str, accent, accentBold) {
  const parts = String(str).split(/\*\*(.+?)\*\*/g);
  const out = [];
  parts.forEach((t, i) => {
    if (t === '') return;
    out.push({ text: t, options: i % 2 ? { color: accent, ...(accentBold !== undefined ? { bold: accentBold } : {}) } : {} });
  });
  return out.length ? out : [{ text: '', options: {} }];
}

function hOf(str, size, w, o = {}) {
  return M.height(plain(o.caps ? String(str).toUpperCase() : str), size, w, { bold: o.bold, spacing: o.spacing, lineSpacing: o.ls || 1 }) + 0.04;
}
function linesOf(str, size, w, o = {}) {
  return M.lines(plain(o.caps ? String(str).toUpperCase() : str), size, w, { bold: o.bold, spacing: o.spacing });
}

class Ctx {
  constructor(pptx, n, type) { this.pptx = pptx; this.n = n; this.type = type; }
  fail(msg) { throw new CapacityError(`Slide ${this.n} (${this.type}): ${msg}`); }
  req(v, name) { if (v === undefined || v === null || v === '' || (Array.isArray(v) && !v.length)) this.fail(`missing required field "${name}"`); return v; }
}

function txt(slide, str, o) {
  const s = o.caps ? String(str).toUpperCase() : String(str == null ? '' : str);
  const opts = {
    x: o.x, y: o.y, w: o.w, h: o.h, fontFace: F, fontSize: o.size, color: o.color || C.ink, bold: !!o.bold,
    align: o.align || 'left', valign: o.valign || 'top', margin: 0, fit: 'none', wrap: true,
  };
  if (o.ls) opts.lineSpacingMultiple = o.ls;
  if (o.spacing) opts.charSpacing = o.spacing;
  slide.addText(runs(s, o.accent || C.blue, o.accentBold), opts);
}

function rect(slide, ctx, x, y, w, h, fill, line, shape) {
  const o = { x, y, w, h };
  if (fill) o.fill = { color: fill };
  if (line) o.line = { color: line, width: 0.75 };
  if (shape === 'roundRect') o.rectRadius = 0.08;
  slide.addShape(shape ? ctx.pptx.ShapeType[shape] : ctx.pptx.ShapeType.rect, o);
}

// ---------- shared pieces ----------
function header(slide, s, ctx, dark) {
  if (s.eyebrow) {
    rect(slide, ctx, G.left, 0.92, 0.58, 0.1, C.cyan);
    txt(slide, s.eyebrow, { x: 1.9, y: 0.8, w: 14, h: 0.36, size: TY.eyebrow, bold: true, caps: true, spacing: T.spacing.eyebrow, color: dark ? C.cyan : C.blue });
  }
  ctx.req(s.title, 'title');
  if (linesOf(s.title, TY.title, CW, { bold: true, caps: true }) > 1) ctx.fail('title must fit on one line (about 38 characters)');
  txt(slide, s.title, { x: G.left, y: 1.2, w: CW, h: 0.95, size: TY.title, bold: true, caps: true, spacing: T.spacing.title, color: dark ? C.white : C.ink, accent: dark ? C.cyan : C.blue });
  if (!s.lede) return 2.6;
  const h = hOf(s.lede, TY.lede, CW, { ls: T.lineSpacing.lede });
  if (linesOf(s.lede, TY.lede, CW) > 2) ctx.fail('lede must be two lines or fewer');
  txt(slide, s.lede, { x: G.left, y: 2.3, w: CW, h, size: TY.lede, color: dark ? C.onDark : C.muted, ls: T.lineSpacing.lede });
  return 2.3 + h + 0.4;
}

/** Footnote and band at the bottom of a content slide. Returns the content bottom. */
function bottom(slide, s, ctx) {
  let b = G.contentBottom;
  if (s.footnote) {
    if (linesOf(s.footnote, TY.caption, CW) > 1) ctx.fail('footnote must be one line');
    txt(slide, s.footnote, { x: G.left, y: b - 0.34, w: CW, h: 0.34, size: TY.caption, color: C.subtle, align: 'center' });
    b -= 0.55;
  }
  if (s.band) band(slide, s.band, ctx, b - 0.92, () => { b -= 0.92 + 0.3; });
  return b;
}

function band(slide, bd, ctx, y, consume) {
  const h = 0.92;
  rect(slide, ctx, G.left, y, CW, h, C.panel, C.panelLine);
  if (Array.isArray(bd.equation)) {
    const terms = bd.equation;
    if (terms.length < 2 || terms.length > 4) ctx.fail('band.equation takes 2 to 4 terms');
    const size = TY.lede;
    const ws = terms.map((t, i) => M.width(plain(t), size, { bold: i === terms.length - 1 }) + 0.15);
    const opW = 0.6;
    const total = ws.reduce((a, b) => a + b, 0) + opW * (terms.length - 1);
    if (total > CW - 0.8) ctx.fail('band.equation terms too long for one line');
    let x = G.left + (CW - total) / 2;
    terms.forEach((t, i) => {
      const last = i === terms.length - 1;
      txt(slide, t, { x, y, w: ws[i], h, size, bold: last, color: last ? C.blue : C.ink, valign: 'middle' });
      x += ws[i];
      if (!last) {
        txt(slide, i === terms.length - 2 ? '=' : '+', { x, y, w: opW, h, size: 25.5, color: C.cyan, align: 'center', valign: 'middle' });
        x += opW;
      }
    });
  } else {
    ctx.req(bd.text, 'band.text');
    const tx = bd.label ? G.left + 3.4 : G.left + 0.45;
    const tw = G.right - 0.45 - tx;
    if (linesOf(bd.text, TY.body, tw) > 2) ctx.fail('band.text must be two lines or fewer');
    if (bd.label) txt(slide, bd.label, { x: G.left + 0.45, y, w: 2.8, h, size: TY.small, bold: true, caps: true, spacing: T.spacing.label, color: C.blue, valign: 'middle' });
    txt(slide, bd.text, { x: tx, y, w: tw, h, size: TY.body, color: C.text, valign: 'middle', ls: 1.15 });
  }
  consume();
}

// ---------- panels (cards, split stacks, asides) ----------
const STYLES = {
  light: { fill: C.panel, line: C.panelLine, label: C.blue, title: C.ink, text: C.muted, divider: C.panelLine, num: C.blue },
  highlight: { fill: C.panel, line: C.blue, label: C.blue, title: C.ink, text: C.muted, divider: C.panelLine, num: C.blue },
  dark: { fill: C.ink, line: null, label: C.cyan, title: C.white, text: C.onDark, divider: C.darkLine, num: C.cyan },
  blue: { fill: C.blue, line: null, label: C.white, title: C.white, text: C.white, divider: C.white, num: C.white },
  plain: { fill: null, line: null, label: C.blue, title: C.ink, text: C.muted, divider: C.panelLine, num: C.blue },
  'outline-dark': { fill: null, line: C.darkLine, label: C.cyan, title: C.white, text: C.faint, divider: C.darkLine, num: C.cyan },
};

function panelBlocks(p, w, ctx) {
  const iw = w - 2 * (p.pad || G.pad);
  const b = [];
  if (p.num) b.push({ k: 'num', s: p.num, size: TY.small, bold: true, gap: 0.08 });
  if (p.label) b.push({ k: 'label', s: p.label, size: TY.small, bold: true, caps: true, spacing: T.spacing.label, gap: 0.12 });
  if (p.title) b.push({ k: 'title', s: p.title, size: p.titleSize || TY.cardTitle, bold: true, ls: 1.05, gap: 0.12 });
  if (p.text) b.push({ k: 'text', s: p.text, size: TY.body, ls: T.lineSpacing.body, gap: 0.16 });
  if (p.bullets) {
    if (!Array.isArray(p.bullets)) ctx.fail('bullets must be a list');
    b.push({ k: 'bullets', items: p.bullets, size: TY.body, ls: 1.15, gap: 0.12 });
  }
  b.forEach((x) => {
    if (x.k === 'bullets') {
      x.h = x.items.reduce((a, it) => a + hOf(it, x.size, iw - 0.3, { ls: x.ls }) + 0.08, 0);
    } else x.h = hOf(x.s, x.size, iw, x);
  });
  return b;
}
function footHeight(p, w) {
  if (!p.foot) return 0;
  const iw = w - 2 * (p.pad || G.pad);
  return 0.22 + (p.foot.label ? 0.4 : 0) + (p.foot.text ? hOf(p.foot.text, TY.small, iw, { ls: 1.25 }) : 0);
}
function panelNatural(p, w, ctx) {
  const b = panelBlocks(p, w, ctx);
  const body = b.reduce((a, x, i) => a + x.h + (i < b.length - 1 ? x.gap : 0), 0);
  const foot = footHeight(p, w);
  return 2 * (p.pad || G.pad) + body + (foot ? foot + 0.25 : 0);
}

function drawPanel(slide, x, y, w, h, p, ctx) {
  const st = STYLES[p.style || 'light'];
  if (!st) ctx.fail(`unknown panel style "${p.style}" (light, highlight, dark, blue, plain, outline-dark)`);
  if (!p.title && !p.text && !p.label && !p.bullets) ctx.fail('a card or panel needs at least a title, label, text, or bullets');
  if (st.fill || st.line) rect(slide, ctx, x, y, w, h, st.fill, p.style === 'highlight' ? C.blue : st.line);
  if (p.badge) {
    const bw = Math.min(w - 0.4, M.width(String(p.badge).toUpperCase(), TY.small, { bold: true, spacing: 1 }) + 0.4);
    rect(slide, ctx, x + w - bw - 0.2, y - 0.3, bw, 0.6, C.blue);
    txt(slide, p.badge, { x: x + w - bw - 0.2, y: y - 0.3, w: bw, h: 0.6, size: TY.small, bold: true, caps: true, spacing: 1, color: C.white, align: 'center', valign: 'middle' });
  }
  const pad = p.pad || G.pad;
  const iw = w - 2 * pad;
  const ix = x + pad;
  let cy = y + pad + (p.badge ? 0.15 : 0);
  const blocks = panelBlocks(p, w, ctx);
  blocks.forEach((b) => {
    const color = b.k === 'num' ? st.num : b.k === 'label' ? st.label : b.k === 'title' ? st.title : st.text;
    if (b.k === 'bullets') {
      const items = b.items.map((it, i) => ({
        text: plain(it),
        options: { bullet: { code: '25CF', indent: 22 }, breakLine: i < b.items.length - 1, paraSpaceAfter: 5 },
      }));
      slide.addText(items, { x: ix, y: cy, w: iw, h: b.h, fontFace: F, fontSize: b.size, color: st.text, valign: 'top', margin: 0, lineSpacingMultiple: b.ls, fit: 'none' });
    } else {
      txt(slide, b.s, { x: ix, y: cy, w: iw, h: b.h, size: b.size, bold: b.bold, caps: b.caps, spacing: b.spacing, ls: b.ls, color, accent: st.label });
    }
    cy += b.h + b.gap;
  });
  const contentEnd = cy - (blocks.length ? blocks[blocks.length - 1].gap : 0);
  if (p.foot) {
    const fh = footHeight(p, w);
    let fy = y + h - pad - fh;
    if (fy < contentEnd + 0.15) ctx.fail(`"${plain(p.title || p.label)}" has too much text for its card; shorten it or split the slide`);
    rect(slide, ctx, ix, fy, iw, 0.012, st.divider);
    fy += 0.22;
    if (p.foot.label) { txt(slide, p.foot.label, { x: ix, y: fy, w: iw, h: 0.34, size: TY.small, bold: true, caps: true, spacing: T.spacing.label, color: st.label }); fy += 0.4; }
    if (p.foot.text) txt(slide, p.foot.text, { x: ix, y: fy, w: iw, h: hOf(p.foot.text, TY.small, iw, { ls: 1.25 }), size: TY.small, color: st.text, ls: 1.25 });
  } else if (contentEnd > y + h - pad + 0.02) {
    ctx.fail(`"${plain(p.title || p.label || p.text).slice(0, 40)}" has too much text for its card; shorten it or split the slide`);
  }
}

function grid(slide, items, ctx, top, bot, o = {}) {
  const n = items.length;
  if (n < 1 || n > 8) ctx.fail('cards take 1 to 8 items');
  const rows = n <= 4 ? 1 : 2;
  const cols = Math.ceil(n / rows);
  const w = ((o.w || CW) - (cols - 1) * G.gap) / cols;
  const h = (bot - top - (rows - 1) * G.gap) / rows;
  if (h < 1.2) ctx.fail('not enough room for the cards; remove the band, lede, or some cards');
  items.forEach((it, i) => {
    const r = Math.floor(i / cols);
    const c = i % cols;
    drawPanel(slide, (o.x || G.left) + c * (w + G.gap), top + r * (h + G.gap), w, h, { ...it, num: o.numbered ? pad2(i + 1) : it.num, style: it.style || o.style }, ctx);
  });
}

function aside(slide, s, ctx, top, bot) {
  if (!s.aside) return CW;
  const w = 6.0;
  const p = { style: 'dark', ...s.aside };
  drawPanel(slide, G.right - w, top, w, Math.min(bot - top, Math.max(2.5, panelNatural(p, w, ctx))), p, ctx);
  return CW - w - 0.5;
}

// ---------- archetypes ----------
const L = {};

L.cover = (slide, s, ctx) => {
  slide.addImage({ path: LOGO, x: G.left - 0.15, y: 0.55, w: 3.3 * LOGO_RATIO, h: 3.3 });
  const head = s.headline || (ctx.type === 'closing' ? T.brand.closingHeadline : ctx.req(s.headline, 'headline'));
  if (linesOf(head, TY.hero, CW, { bold: true }) > 2) ctx.fail('headline must fit on two lines');
  const hh = hOf(head, TY.hero, CW, { bold: true, ls: T.lineSpacing.title });
  const y0 = 4.75;
  txt(slide, head, { x: G.left, y: y0, w: CW, h: hh, size: TY.hero, bold: true, spacing: -1.5, color: C.ink, ls: T.lineSpacing.title });
  if (s.subtitle) {
    if (linesOf(s.subtitle, 24, CW) > 2) ctx.fail('subtitle must be two lines or fewer');
    txt(slide, s.subtitle, { x: G.left, y: y0 + hh + 0.2, w: CW, h: hOf(s.subtitle, 24, CW, { ls: 1.2 }), size: 24, color: C.muted, ls: 1.2 });
  }
  const badges = s.badges === undefined ? T.brand.badges : s.badges;
  if (badges.length > 3) ctx.fail('cover takes at most 3 badges');
  const bs = [[C.ink, null, C.white], [C.cyan, null, C.ink], [C.panel, C.panelLine, C.ink]];
  badges.forEach((b, i) => {
    const x = G.left + i * (5.62 + 0.42);
    if (M.width(b, TY.body) > 5.3) ctx.fail(`badge "${b}" is too long`);
    rect(slide, ctx, x, 9.25, 5.62, 0.62, bs[i][0], bs[i][1]);
    txt(slide, b, { x, y: 9.25, w: 5.62, h: 0.62, size: TY.body, color: bs[i][2], align: 'center', valign: 'middle' });
  });
};
L.closing = L.cover;

L.section = (slide, s, ctx) => {
  if (s.eyebrow) {
    rect(slide, ctx, G.left, 2.17, 0.58, 0.1, C.cyan);
    txt(slide, s.eyebrow, { x: 1.9, y: 2.05, w: 14, h: 0.36, size: TY.eyebrow, bold: true, caps: true, spacing: T.spacing.eyebrow, color: C.cyan });
  }
  const head = ctx.req(s.headline, 'headline');
  if (linesOf(head, TY.section, 16.5, { bold: true }) > 2) ctx.fail('headline must fit on two lines');
  txt(slide, head, { x: G.left, y: 2.7, w: 16.5, h: hOf(head, TY.section, 16.5, { bold: true, ls: 1.0 }), size: TY.section, bold: true, spacing: -1.5, color: C.white, accent: C.cyan });
  const items = s.items || [];
  if (items.length > 4) ctx.fail('section takes at most 4 items');
  if (items.length) grid(slide, items, ctx, 6.6, 9.35, { style: 'outline-dark', numbered: true });
};

L.agenda = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const items = ctx.req(s.items, 'items');
  if (items.length < 2 || items.length > 6) ctx.fail('agenda takes 2 to 6 items');
  const rowH = Math.min(1.35, (bot - top) / items.length);
  const tw = CW - 1.0;
  items.forEach((it, i) => {
    const y = top + i * rowH;
    const need = hOf(it.title, TY.cardTitle, tw, { bold: true }) + (it.text ? 0.06 + hOf(it.text, TY.body, tw, { ls: 1.2 }) : 0);
    if (need > rowH - 0.12) ctx.fail(`agenda item ${i + 1} is too long for ${items.length} rows`);
    slide.addShape(ctx.pptx.ShapeType.ellipse, { x: G.left, y, w: 0.62, h: 0.62, fill: { color: C.tint } });
    txt(slide, pad2(i + 1), { x: G.left, y, w: 0.62, h: 0.62, size: TY.small, bold: true, color: C.blue, align: 'center', valign: 'middle' });
    txt(slide, it.title, { x: G.left + 1.0, y: y + 0.08, w: tw, h: hOf(it.title, TY.cardTitle, tw, { bold: true }), size: TY.cardTitle, bold: true });
    if (it.text) txt(slide, it.text, { x: G.left + 1.0, y: y + 0.08 + hOf(it.title, TY.cardTitle, tw, { bold: true }) + 0.06, w: tw, h: hOf(it.text, TY.body, tw, { ls: 1.2 }), size: TY.body, color: C.muted, ls: 1.2 });
    if (i < items.length - 1) rect(slide, ctx, G.left + 1.0, y + rowH - 0.06, tw, 0.012, C.hair);
  });
};

L.statement = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const body = ctx.req(s.body, 'body');
  const w = CW * 0.88;
  const bh = hOf(body, TY.statement, w, { ls: 1.25 });
  let calloutH = 0;
  if (s.callout) calloutH = panelNatural({ style: 'dark', ...s.callout }, CW, ctx);
  if (top + bh + (calloutH ? calloutH + 0.4 : 0) > bot) ctx.fail('body and callout do not fit; shorten the body');
  txt(slide, body, { x: G.left, y: top, w, h: bh, size: TY.statement, color: C.ink, ls: 1.25 });
  if (s.callout) drawPanel(slide, G.left, bot - calloutH, CW, calloutH, { style: 'dark', ...s.callout }, ctx);
};

L.bullets = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const w = aside(slide, s, ctx, top, bot);
  const items = ctx.req(s.bullets, 'bullets');
  if (items.length > 8) ctx.fail('bullets slide takes at most 8 bullets');
  const paras = [];
  let h = 0;
  items.forEach((it) => {
    const main = typeof it === 'string' ? it : it.text;
    const subs = typeof it === 'string' ? [] : it.sub || [];
    h += hOf(main, TY.lede, w - 0.4, { ls: 1.15 }) + 0.14;
    paras.push({ text: plain(main), options: { bullet: { code: '25CF', indent: 28 }, fontSize: TY.lede, color: C.text, breakLine: true, paraSpaceAfter: 10 } });
    subs.forEach((sb) => {
      h += hOf(sb, TY.body, w - 0.9, { ls: 1.15 }) + 0.1;
      paras.push({ text: plain(sb), options: { bullet: { code: '25CB', indent: 24 }, indentLevel: 1, fontSize: TY.body, color: C.muted, breakLine: true, paraSpaceAfter: 7 } });
    });
  });
  if (top + h > bot) ctx.fail('bullets do not fit; split the slide or shorten bullets');
  paras[paras.length - 1].options.breakLine = false;
  slide.addText(paras, { x: G.left, y: top, w, h: bot - top, fontFace: F, valign: 'top', margin: 0, lineSpacingMultiple: 1.15, fit: 'none' });
};

L.cards = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const items = ctx.req(s.items, 'items');
  grid(slide, items, ctx, top + (items.some((i) => i.badge) ? 0.2 : 0), bot, { numbered: s.numbered });
};

L.steps = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const items = ctx.req(s.items, 'items');
  if (items.length < 2 || items.length > 6) ctx.fail('steps take 2 to 6 items');
  if (s.lead) {
    const lw = 5.2;
    drawPanel(slide, G.left, top, lw, bot - top, { style: 'dark', ...s.lead }, ctx);
    txt(slide, '→', { x: G.left + lw + 0.05, y: (top + bot) / 2 - 0.3, w: 0.6, h: 0.6, size: 30, color: C.blue, align: 'center', valign: 'middle' });
    grid(slide, items.map((it) => ({ ...it, titleSize: TY.rowTitle })), ctx, top, bot, { x: G.left + lw + 0.7, w: CW - lw - 0.7, numbered: true });
    return;
  }
  const n = items.length;
  const colW = CW / n;
  const railY = top + 0.05;
  for (let i = 0; i < n; i++) {
    const x = G.left + i * colW;
    if (i < n - 1) rect(slide, ctx, x + 0.27, railY + 0.085, colW - 0.27, 0.06, C.rail, null, 'roundRect');
    slide.addShape(ctx.pptx.ShapeType.ellipse, { x, y: railY, w: 0.23, h: 0.23, fill: { color: i === n - 1 ? C.cyan : C.blue } });
  }
  const cTop = top + 0.6;
  items.forEach((it, i) => {
    const x = G.left + i * colW + (i ? 0.25 : 0);
    const w = colW - (i ? 0.25 : 0) - 0.2;
    if (i) rect(slide, ctx, G.left + i * colW, cTop, 0.012, bot - cTop, C.hair);
    slide.addShape(ctx.pptx.ShapeType.ellipse, { x, y: cTop, w: 0.54, h: 0.54, fill: { color: C.tint } });
    txt(slide, pad2(i + 1), { x, y: cTop, w: 0.54, h: 0.54, size: TY.small, bold: true, color: C.blue, align: 'center', valign: 'middle' });
    const tw = w - 0.7;
    ctx.req(it.title, `items[${i}].title`);
    if (linesOf(it.title, 20, tw, { bold: true, caps: true, spacing: 0.2 }) > 2) ctx.fail(`step ${i + 1} title must fit on two lines`);
    txt(slide, it.title, { x: x + 0.68, y: cTop, w: tw, h: 0.62, size: 20, bold: true, caps: true, spacing: 0.2, valign: 'middle', ls: 1.0 });
    let y = cTop + 0.85;
    const parts = it.bullets || (it.text ? [it.text] : []);
    parts.forEach((p) => {
      const h = hOf(p, TY.small, w, { ls: 1.25 });
      txt(slide, p, { x, y, w, h, size: TY.small, color: C.muted, ls: 1.25 });
      y += h + 0.16;
    });
    if (y - 0.16 > bot) ctx.fail(`step ${i + 1} has too much text; shorten it or split the slide`);
  });
};

L.stats = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const stats = ctx.req(s.stats, 'stats');
  if (stats.length < 2 || stats.length > 4) ctx.fail('stats take 2 to 4 items');
  const n = stats.length;
  const w = (CW - (n - 1) * G.gap) / n;
  let y = top;
  if (s.dark) {
    const tH = Math.max(...stats.map((st) => (st.text ? hOf(st.text, TY.body, w - 2 * G.pad - 0.3, { ls: 1.25 }) : 0)));
    const h = 0.4 + 0.75 + 0.1 + tH + 0.35;
    stats.forEach((st, i) => {
      const x = G.left + i * (w + G.gap);
      rect(slide, ctx, x, y, w, h, C.ink);
      txt(slide, ctx.req(st.value, 'stats.value'), { x: x + 0.43, y: y + 0.4, w: w - 0.6, h: 0.75, size: TY.statDark, bold: true, color: C.cyan });
      if (st.text) txt(slide, st.text, { x: x + 0.43, y: y + 1.25, w: w - 2 * G.pad - 0.3, h: tH, size: TY.body, color: C.onDark, ls: 1.25 });
    });
    y += h + 0.3;
  } else {
    const tH = Math.max(...stats.map((st) => (st.text ? hOf(st.text, TY.small, w - 0.2, { ls: 1.25 }) : 0)));
    stats.forEach((st, i) => {
      const x = G.left + i * (w + G.gap);
      txt(slide, ctx.req(st.value, 'stats.value'), { x, y, w: w - 0.1, h: 0.95, size: TY.stat, bold: true, color: C.blue });
      if (st.text) txt(slide, st.text, { x, y: y + 1.0, w: w - 0.2, h: tH, size: TY.small, color: C.muted, ls: 1.25 });
    });
    y += 1.0 + tH + 0.35;
  }
  if (s.cards) grid(slide, s.cards, ctx, y, bot);
  else if (s.tags) {
    const items = ctx.req(s.tags.items, 'tags.items');
    if (items.length > 8) ctx.fail('tags take at most 8 items');
    if (s.tags.label) { txt(slide, s.tags.label, { x: G.left, y, w: CW, h: 0.34, size: TY.small, bold: true, caps: true, spacing: T.spacing.label, color: C.blue }); y += 0.5; }
    const tw = (CW - (items.length - 1) * 0.15) / items.length;
    const th = Math.min(bot - y, 2.2);
    if (th < 0.8) ctx.fail('not enough room for the tags');
    items.forEach((t, i) => {
      const x = G.left + i * (tw + 0.15);
      if (linesOf(t, TY.body, tw - 0.3, { bold: true }) > 3) ctx.fail(`tag "${t}" is too long`);
      rect(slide, ctx, x, y, tw, th, C.panel, null, 'roundRect');
      txt(slide, t, { x: x + 0.15, y, w: tw - 0.3, h: th, size: TY.body, bold: true, align: 'center', valign: 'middle' });
    });
  } else if (y > bot + 0.01) ctx.fail('stats do not fit');
};

L.split = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const lw = s.leftWidth || 8.3;
  const gapW = 0.6;
  const stack = (panels, x, w, connector) => {
    if (!panels || !panels.length) return;
    panels = panels.map((p) => ({ pad: 0.26, ...p }));
    const hs = panels.map((p) => panelNatural(p, w, ctx));
    const gaps = panels.map((_, i) => (i === 0 ? 0 : i === 1 && connector ? 1.0 : 0.22));
    const total = hs.reduce((a, b) => a + b, 0) + gaps.reduce((a, b) => a + b, 0);
    if (total > bot - top + 0.01) ctx.fail('a column has more panels or text than fits; shorten or split the slide');
    let y = top;
    panels.forEach((p, i) => {
      y += gaps[i];
      if (i === 1 && connector) {
        const cy = y - 1.0;
        rect(slide, ctx, x + w / 2 - 0.03, cy + 0.1, 0.06, 0.22, C.cyan);
        txt(slide, connector, { x, y: cy + 0.33, w, h: 0.34, size: TY.caption, bold: true, color: C.blue, align: 'center', valign: 'middle' });
        rect(slide, ctx, x + w / 2 - 0.03, cy + 0.68, 0.06, 0.22, C.blue);
      }
      drawPanel(slide, x, y, w, hs[i], p, ctx);
      y += hs[i];
    });
  };
  ctx.req(s.left, 'left');
  stack(s.left, G.left, lw, s.connector);
  stack(s.right, G.left + lw + gapW, CW - lw - gapW);
};

L.architecture = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const lw = 3.3;
  const rw = 3.2;
  drawPanel(slide, G.left, top, lw, bot - top, { style: 'blue', titleSize: 27, ...ctx.req(s.left, 'left') }, ctx);
  drawPanel(slide, G.right - rw, top, rw, bot - top, { style: 'dark', titleSize: 27, ...ctx.req(s.right, 'right') }, ctx);
  const cx = G.left + lw + 0.3;
  const cw = CW - lw - rw - 0.6;
  const center = ctx.req(s.center, 'center');
  const rows = ctx.req(center.rows, 'center.rows');
  rect(slide, ctx, cx, top, cw, 0.52, C.cyan);
  txt(slide, ctx.req(center.title, 'center.title'), { x: cx + 0.25, y: top, w: cw - 0.5, h: 0.52, size: TY.small, bold: true, color: C.ink, valign: 'middle' });
  const nameW = cw * 0.33;
  const textW = cw - nameW - 0.5;
  const need = rows.map((r) => Math.max(hOf(r.name, TY.small, nameW - 0.25, { bold: true }), hOf(r.text || '', TY.small - 0.75, textW, { ls: 1.1 })) + 0.24);
  const rowH = Math.max(0.6, ...need);
  if (top + 0.62 + rows.length * (rowH + 0.07) > bot + 0.01) ctx.fail(`center has too many rows (${rows.length}) for this slide`);
  rows.forEach((r, i) => {
    const y = top + 0.62 + i * (rowH + 0.07);
    rect(slide, ctx, cx, y, cw, rowH, C.panel, C.panelLine);
    txt(slide, r.name, { x: cx + 0.25, y, w: nameW - 0.25, h: rowH, size: TY.small, bold: true, valign: 'middle' });
    if (r.text) txt(slide, r.text, { x: cx + nameW + 0.25, y, w: textW, h: rowH, size: TY.small - 0.75, color: C.muted, valign: 'middle', ls: 1.1 });
  });
};

L.flow = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const steps = ctx.req(s.steps, 'steps');
  if (steps.length < 3 || steps.length > 6) ctx.fail('flow takes 3 to 6 steps');
  const n = steps.length;
  const inner = CW - 0.9;
  const colW = inner / n;
  const tH = Math.max(...steps.map((st) => hOf(st.title, TY.body, colW - 0.4, { bold: true }) + (st.text ? 0.08 + hOf(st.text, TY.caption, colW - 0.4, { ls: 1.25 }) : 0)));
  const fh = 0.4 + (s.label ? 0.5 : 0) + tH + 0.4;
  rect(slide, ctx, G.left, top, CW, fh, C.ink);
  let y = top + 0.4;
  if (s.label) { txt(slide, s.label, { x: G.left + 0.45, y, w: CW - 0.9, h: 0.34, size: TY.small, bold: true, caps: true, spacing: T.spacing.label, color: C.cyan }); y += 0.5; }
  steps.forEach((st, i) => {
    const x = G.left + 0.45 + i * colW;
    const hi = s.highlight === i + 1;
    if (i) rect(slide, ctx, x - 0.1, y, 0.012, tH, C.darkLine);
    const th = hOf(st.title, TY.body, colW - 0.4, { bold: true });
    txt(slide, st.title, { x: x + 0.1, y, w: colW - 0.4, h: th, size: TY.body, bold: true, color: hi ? C.cyan : C.white });
    if (st.text) txt(slide, st.text, { x: x + 0.1, y: y + th + 0.08, w: colW - 0.4, h: hOf(st.text, TY.caption, colW - 0.4, { ls: 1.25 }), size: TY.caption, color: hi ? C.white : C.onDark, ls: 1.25 });
  });
  if (s.cards) grid(slide, s.cards, ctx, top + fh + 0.3, bot);
  else if (top + fh > bot) ctx.fail('flow does not fit');
};

L.table = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const cols = ctx.req(s.columns, 'columns');
  const rows = ctx.req(s.rows, 'rows');
  rows.forEach((r, i) => { if (r.length !== cols.length) ctx.fail(`row ${i + 1} has ${r.length} cells, expected ${cols.length}`); });
  const rel = s.widths || cols.map((c, j) => Math.max(plain(c).length, rows.reduce((a, r) => a + plain(r[j]).length, 0) / rows.length, 8));
  if (rel.length !== cols.length) ctx.fail('widths must have one value per column');
  const sum = rel.reduce((a, b) => a + b, 0);
  const colW = rel.map((v) => (v / sum) * CW);
  const mx = 0.14;
  const rowHs = [cols, ...rows].map((r, ri) => Math.max(0.5, ...r.map((c, j) => hOf(c, TY.small, colW[j] - 2 * mx, { bold: ri === 0 || (j === 0 && s.firstColBold !== false), ls: 1.1 }) + 0.2)));
  const total = rowHs.reduce((a, b) => a + b, 0);
  if (top + total > bot + 0.01) ctx.fail(`table is too tall (${rows.length} rows); split it across slides or shorten cells`);
  const cell = (t, o) => ({ text: plain(t), options: o });
  const data = [
    cols.map((c) => cell(c, { bold: true, color: C.white, fill: { color: C.ink } })),
    ...rows.map((r, i) => r.map((c, j) => cell(c, { bold: j === 0 && s.firstColBold !== false, color: j === 0 ? C.ink : C.text, fill: { color: i % 2 ? C.white : C.panel } }))),
  ];
  slide.addTable(data, {
    x: G.left, y: top, w: CW, colW, rowH: rowHs, fontFace: F, fontSize: TY.small, valign: 'middle',
    border: { type: 'solid', pt: 0.75, color: C.panelLine }, margin: [0.06, mx, 0.06, mx], autoPage: false,
  });
};

L.chart = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  const bot = bottom(slide, s, ctx);
  const w = aside(slide, s, ctx, top, bot);
  const kind = ctx.req(s.chartType, 'chartType');
  const map = { bar: 'bar', column: 'bar', stacked: 'bar', line: 'line', donut: 'doughnut' };
  if (!map[kind]) ctx.fail('chartType must be bar, column, stacked, line, or donut');
  const cats = ctx.req(s.categories, 'categories');
  const series = ctx.req(s.series, 'series');
  series.forEach((se) => { if (!Array.isArray(se.values) || se.values.length !== cats.length) ctx.fail(`series "${se.name}" needs one value per category`); });
  if (kind === 'donut' && series.length !== 1) ctx.fail('donut takes exactly one series');
  const data = series.map((se) => ({ name: se.name, labels: cats.map(plain), values: se.values }));
  const axis = { fontFace: F, fontSize: TY.caption, color: C.muted };
  const opts = {
    x: G.left, y: top, w, h: bot - top,
    chartColors: kind === 'donut' ? T.chartColors.slice(0, cats.length) : T.chartColors.slice(0, series.length),
    showLegend: kind === 'donut' || series.length > 1, legendPos: 'b', legendFontFace: F, legendFontSize: TY.caption, legendColor: C.muted,
    catAxisLabelFontFace: F, catAxisLabelFontSize: axis.fontSize, catAxisLabelColor: axis.color,
    valAxisLabelFontFace: F, valAxisLabelFontSize: axis.fontSize, valAxisLabelColor: axis.color,
    catAxisLineShow: true, catAxisLineColor: C.panelLine, valAxisLineShow: false,
    valGridLine: { color: C.hair, size: 0.75 }, catGridLine: { style: 'none' },
    showValue: !!s.showValues, dataLabelFontFace: F, dataLabelFontSize: TY.caption, dataLabelColor: kind === 'donut' ? C.white : C.text,
    titleFontFace: F,
  };
  if (s.format) { opts.valAxisLabelFormatCode = s.format; opts.dataLabelFormatCode = s.format; }
  if (kind === 'bar') opts.barDir = 'bar';
  if (kind === 'column' || kind === 'stacked') opts.barDir = 'col';
  if (kind === 'stacked') opts.barGrouping = 'stacked';
  if (kind === 'bar' || kind === 'column' || kind === 'stacked') opts.barGapWidthPct = 60;
  if (kind === 'line') { opts.lineSize = 2.5; opts.lineDataSymbolSize = 8; }
  if (kind === 'donut') { opts.holeSize = 62; opts.showPercent = !s.showValues; opts.showValue = !!s.showValues; }
  slide.addChart(ctx.pptx.ChartType[map[kind]], data, opts);
};

function pngSize(file) {
  const b = fs.readFileSync(file);
  if (b.length < 24 || b.readUInt32BE(0) !== 0x89504e47) return null;
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

L.image = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  let bot = bottom(slide, s, ctx);
  const w = aside(slide, s, ctx, top, bot);
  const file = path.resolve(ctx.baseDir, ctx.req(s.png, 'png'));
  if (!fs.existsSync(file)) ctx.fail(`image not found: ${s.png}`);
  const dim = pngSize(file);
  if (!dim) ctx.fail(`${s.png} is not a PNG`);
  if (s.caption) {
    if (linesOf(s.caption, TY.caption, w) > 1) ctx.fail('caption must be one line');
    txt(slide, s.caption, { x: G.left, y: bot - 0.34, w, h: 0.34, size: TY.caption, color: C.subtle, align: 'center' });
    bot -= 0.5;
  }
  const bw = w;
  const bh = bot - top;
  let iw = bw;
  let ih = (iw * dim.h) / dim.w;
  if (ih > bh) { ih = bh; iw = (ih * dim.w) / dim.h; }
  slide.addImage({ path: file, x: G.left + (bw - iw) / 2, y: top + (bh - ih) / 2, w: iw, h: ih });
};

L.timeline = (slide, s, ctx) => {
  const top = header(slide, s, ctx);
  let bot = bottom(slide, s, ctx);
  const periods = ctx.req(s.periods, 'periods');
  const items = ctx.req(s.items, 'items');
  if (periods.length < 2 || periods.length > 16) ctx.fail('timeline takes 2 to 16 periods');
  if (items.length > 12) ctx.fail('timeline takes at most 12 rows; split it');
  const statuses = { done: C.ink, active: C.blue, planned: C.cyan };
  const used = [...new Set(items.filter((it) => !it.milestone).map((it) => it.status || 'active'))];
  used.forEach((st) => { if (!statuses[st]) ctx.fail(`unknown status "${st}" (done, active, planned)`); });
  if (used.length > 1) bot -= 0.5;
  const labelW = 4.4;
  const gx = G.left + labelW;
  const gw = CW - labelW;
  const pw = gw / periods.length;
  const headH = 0.5;
  const rowH = Math.min(0.66, (bot - top - headH) / items.length);
  if (rowH < 0.42) ctx.fail('too many rows for the space; split the timeline');
  periods.forEach((p, i) => {
    if (linesOf(p, TY.caption, pw - 0.06, { bold: true }) > 1) ctx.fail(`period label "${p}" is too long for ${periods.length} periods`);
    txt(slide, p, { x: gx + i * pw, y: top, w: pw, h: headH - 0.08, size: TY.caption, bold: true, color: C.muted, align: 'center', valign: 'middle' });
    rect(slide, ctx, gx + i * pw, top + headH, 0.012, rowH * items.length, C.hair);
  });
  rect(slide, ctx, G.left, top + headH - 0.02, CW, 0.02, C.rail);
  items.forEach((it, r) => {
    const y = top + headH + r * rowH;
    ctx.req(it.name, `items[${r}].name`);
    if (linesOf(it.name, TY.small, labelW - 0.25) > 1) ctx.fail(`row name "${it.name}" must fit on one line`);
    txt(slide, it.name, { x: G.left, y, w: labelW - 0.25, h: rowH, size: TY.small, color: C.ink, bold: !!it.milestone, valign: 'middle' });
    rect(slide, ctx, G.left, y + rowH - 0.012, CW, 0.012, C.hair);
    const st = it.start;
    const en = it.end || it.start;
    if (!(st >= 1 && en <= periods.length && en >= st)) ctx.fail(`row "${it.name}" start/end must be within 1..${periods.length}`);
    if (it.milestone) {
      const d = 0.3;
      slide.addShape(ctx.pptx.ShapeType.diamond, { x: gx + (st - 0.5) * pw - d / 2, y: y + (rowH - d) / 2, w: d, h: d, fill: { color: C.blue } });
    } else {
      rect(slide, ctx, gx + (st - 1) * pw + 0.06, y + (rowH - 0.3) / 2, (en - st + 1) * pw - 0.12, 0.3, statuses[it.status || 'active'], null, 'roundRect');
    }
  });
  if (s.today !== undefined) {
    if (!(s.today >= 0 && s.today <= periods.length)) ctx.fail('today must be within the periods');
    const x = gx + s.today * pw;
    slide.addShape(ctx.pptx.ShapeType.line, { x, y: top + headH, w: 0, h: rowH * items.length, line: { color: C.blue, width: 1.5, dashType: 'dash' } });
  }
  if (used.length > 1) {
    let x = G.right;
    [...used].reverse().forEach((st) => {
      const lw = M.width(st, TY.caption) + 0.2;
      x -= lw;
      txt(slide, st[0].toUpperCase() + st.slice(1), { x, y: bot + 0.15, w: lw, h: 0.3, size: TY.caption, color: C.muted, valign: 'middle' });
      x -= 0.35;
      rect(slide, ctx, x, bot + 0.2, 0.25, 0.2, statuses[st], null, 'roundRect');
      x -= 0.35;
    });
  }
};

// ---------- deck ----------
const DARK = new Set(['section']);

function defineMasters(pptx) {
  const foot = (bar, color) => ({
    background: { color: bar === C.ink ? C.white : C.ink },
    objects: [
      { rect: { x: 0, y: G.footerY, w: T.slide.w, h: G.footerH, fill: { color: bar } } },
      { text: { text: T.brand.tagline, options: { x: G.left, y: G.footerY, w: 10, h: G.footerH, fontFace: F, fontSize: TY.footer, color, valign: 'middle', margin: 0 } } },
    ],
    slideNumber: { x: G.right - 1, y: G.footerY + 0.13, w: 1, h: 0.4, fontFace: F, fontSize: TY.footer, color, align: 'right', margin: 0 },
  });
  pptx.defineSlideMaster({ title: 'ZYPHERYON_LIGHT', ...foot(C.ink, C.white) });
  pptx.defineSlideMaster({ title: 'ZYPHERYON_DARK', ...foot(C.cyan, C.ink) });
}

async function patchTheme(buf) {
  const zip = await JSZip.loadAsync(buf);
  const th = T.theme;
  const scheme = '<a:clrScheme name="Zypheryon">' + ['dk1', 'lt1', 'dk2', 'lt2', 'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6', 'hlink', 'folHlink']
    .map((k) => `<a:${k}><a:srgbClr val="${th[k]}"/></a:${k}>`).join('') + '</a:clrScheme>';
  for (const name of Object.keys(zip.files).filter((n) => /^ppt\/theme\/theme\d+\.xml$/.test(n))) {
    let x = await zip.file(name).async('string');
    x = x.replace(/<a:clrScheme[\s\S]*?<\/a:clrScheme>/, scheme)
      .replace(/(<a:(?:majorFont|minorFont)>\s*<a:latin typeface=")[^"]*"/g, `$1${F}"`);
    zip.file(name, x);
  }
  // pptxgenjs hardcodes a few chart defaults (slice borders F9F9F9, some label runs 000000 in Arial). Map them to tokens.
  for (const name of Object.keys(zip.files).filter((n) => /^ppt\/charts\/chart\d+\.xml$/.test(n))) {
    const x = (await zip.file(name).async('string'))
      .replace(/srgbClr val="F9F9F9"/g, `srgbClr val="${C.white}"`)
      .replace(/srgbClr val="000000"/g, `srgbClr val="${C.muted}"`)
      .replace(/typeface="Arial"/g, `typeface="${F}"`);
    zip.file(name, x);
  }
  return zip.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' });
}

/** Build a deck. Returns { buffer, warnings }. Throws CapacityError when content does not fit. */
async function build(deck, { baseDir = process.cwd() } = {}) {
  if (!deck || !Array.isArray(deck.slides) || !deck.slides.length) throw new CapacityError('deck.slides must be a non-empty list');
  const warnings = [];
  const pptx = new PptxGenJS();
  pptx.defineLayout({ name: 'ZYPHERYON', width: T.slide.w, height: T.slide.h });
  pptx.layout = 'ZYPHERYON';
  pptx.theme = { headFontFace: F, bodyFontFace: F };
  pptx.company = 'Zypheryon Ltd';
  if (deck.title) pptx.title = plain(deck.title);
  if (deck.author) pptx.author = deck.author;
  defineMasters(pptx);
  deck.slides.forEach((s, i) => {
    const ctx = new Ctx(pptx, i + 1, s.type);
    ctx.baseDir = baseDir;
    const fn = L[s.type];
    if (!fn) ctx.fail(`unknown type "${s.type}". Types: ${Object.keys(L).join(', ')}`);
    const slide = pptx.addSlide({ masterName: DARK.has(s.type) ? 'ZYPHERYON_DARK' : 'ZYPHERYON_LIGHT' });
    fn(slide, s, ctx);
    if (s.notes) {
      if (deck.speakerNotes) slide.addNotes(plain(s.notes));
      else warnings.push(`Slide ${i + 1}: notes ignored (deck.speakerNotes is not true)`);
    }
  });
  const raw = await pptx.write({ outputType: 'nodebuffer' });
  return { buffer: await patchTheme(raw), warnings };
}

module.exports = { build, CapacityError, TYPES: Object.keys(L) };
