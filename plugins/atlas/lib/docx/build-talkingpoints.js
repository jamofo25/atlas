'use strict';
// Internal talking-points builder (meeting guide, slide by slide). Reuses the One-Pager template: banner, section heading,
// label/value table and open-items table are cloned and refilled. Schema in README.md.
const X = require('./engine');
const C = require('./common');
const { addBulletNumbering } = require('./build-onepager');

const TEMPLATE = 'template-dev-request-one-pager.docx';
const RPR = '<w:rFonts w:ascii="Calibri" w:eastAsia="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:color w:val="262626"/>';
const RPR_B = '<w:rFonts w:ascii="Calibri" w:eastAsia="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:b/><w:bCs/><w:color w:val="262626"/>';
const BULLET = (lvl) => `<w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="${lvl}"/><w:numId w:val="2"/></w:numPr><w:spacing w:after="40"/>`;
const AFTER = (n) => `<w:spacing w:after="${n}"/>`;

async function buildTalkingPoints(data, opts = {}) {
  const pkg = await X.Package.open(C.templatePath(TEMPLATE));
  const body = pkg.body;
  addBulletNumbering(pkg);

  const els = X.kids(body);
  const banner = els[0];
  const headProto = X.clone(els[1]);
  const tblProto = X.clone(els[2]);
  const oqHeadProto = X.clone(els[15]);
  const oqProto = X.clone(els[17]);
  const spacer = X.clone(els[18]);
  const footer = els[19];
  const sect = els[els.length - 1];
  els.slice(1, els.length - 2).forEach(X.remove); // keep banner, footer paragraph (and the spacer before it), sectPr
  // els[18] (spacer) was removed above; re-add before footer
  body.insertBefore(spacer, footer);

  // banner
  const bp = X.desc(banner, 'p');
  X.setParaText(bp[1], C.need(data, 'title'));
  X.setParaText(bp[2], C.need(data, 'subtitle'));
  // footer
  X.setParaText(footer, C.need(data, 'footer'));

  const filledRun = (p, text, bold) => {
    const r = X.newRun(pkg.doc, text);
    X.setRPr(r, bold ? RPR_B : RPR, pkg);
    p.appendChild(r);
  };
  const fillCell = (tc, blocks) => {
    if (!Array.isArray(blocks)) blocks = [blocks];
    const proto = X.clone(X.kids(tc, 'p')[0]);
    X.kids(tc, 'p').forEach(X.remove);
    const out = [];
    blocks.forEach((b, i) => {
      const last = i === blocks.length - 1;
      const mk = (ppr, runs) => {
        const p = X.clone(proto);
        X.kids(p, 'r').forEach(X.remove);
        X.setPPr(p, ppr, pkg);
        runs.forEach(([t, bold]) => filledRun(p, t, bold));
        out.push(p);
      };
      if (typeof b === 'string') mk(AFTER(last ? 40 : 100), [[b, false]]);
      else if (b.bullets) for (const it of b.bullets) {
        const node = typeof it === 'string' ? { text: it } : it;
        mk(BULLET(0), [[node.text, false]]);
        for (const sub of node.sub || []) mk(BULLET(1), [[sub, false]]);
      } else if (b.label) mk(AFTER(last ? 40 : 100), [[b.label + ': ', true], [b.text || '', false]]);
      else throw new Error('Unknown block: ' + JSON.stringify(b));
    });
    out.forEach((p) => tc.appendChild(p));
  };
  const label = (tc, text) => { const p = X.kids(tc, 'p')[0]; X.setParaText(p, text); };

  const add = (n) => { body.insertBefore(n, spacer); return n; };
  const addHeading = (text) => {
    const h = X.clone(headProto);
    X.setParaText(h, text);
    add(h);
  };
  // rows: [label, blocks]; header rows not used for this table
  const addPairs = (rows) => {
    const t = X.clone(tblProto);
    const trs = X.fitRows(t, rows.length, 0);
    rows.forEach(([l, blocks], i) => {
      const cs = X.cellsOf(trs[i]);
      label(cs[0], l);
      fillCell(cs[1], blocks);
    });
    add(t);
  };

  // overview
  addHeading(C.need(data, 'overview.heading'));
  addPairs(C.need(data, 'overview.rows'));

  for (const s of data.slides || []) {
    addHeading(s.heading);
    const rows = [['Goal', s.goal], ['Talking points', [{ bullets: s.points }]]];
    if (s.watch && s.watch.length) rows.push(['Watch for', [{ bullets: s.watch }]]);
    if (s.capture && s.capture.length) rows.push(['Capture', [{ bullets: s.capture }]]);
    addPairs(rows);
  }

  for (const sec of data.sections || []) {
    addHeading(sec.heading);
    addPairs(sec.rows);
  }

  // open items
  const items = data.openItems || [];
  if (items.length) {
    const h = X.clone(oqHeadProto);
    X.setParaText(h, data.openItemsHeading || 'OPEN ITEMS FROM THE PREP CALL');
    add(h);
    const t = X.clone(oqProto);
    const rows = X.fitRows(t, items.length);
    const plain = (tc, txt) => { const p = X.kids(tc, 'p')[0]; X.kids(p, 'r').forEach(X.remove); filledRun(p, txt, false); };
    items.forEach((q, i) => {
      const cs = X.cellsOf(rows[i]);
      X.setCell(cs[0], String(i + 1).padStart(2, '0'));
      plain(cs[1], q.item);
      plain(cs[2], q.owner || 'Owner TBD');
      X.setCell(cs[3], q.status || 'Open');
    });
    // header labels
    const hc = X.cellsOf(X.rowsOf(t)[0]);
    X.setCell(hc[1], 'Item'); X.setCell(hc[2], 'Owner'); X.setCell(hc[3], 'Status');
    add(t);
  }

  X.paginate(pkg);
  X.applyBrandType(pkg);
  X.setAllTablesType(body, new Set([X.tablesIn(body)[0]])); // the navy banner keeps its own sizes
  return pkg.toBuffer();
}

module.exports = { buildTalkingPoints };
