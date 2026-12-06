#!/usr/bin/env python3
"""Build or read an Zypheryon estimate sheet (templates/estimation-template.xlsx).

  build_estimate.py build --data <json> --out <xlsx> [--template <xlsx>]
  build_estimate.py read  --file <xlsx>

build fills the Functional, Technical NetSuite and Integration tabs from the JSON, rewrites the
Detailed Summary references to the new Total rows, sets the oversight % (B17), and leaves the rate
(B20) and discount (B23) blank unless the JSON supplies them. Both subcommands print one JSON
summary on stdout (phase hours by area, oversight, hourly totals, row counts) computed the way the
sheet's formulas do. read never trusts cached formula values.

Exit codes: 0 ok, 2 invalid data, 3 template or file not found (or unreadable).

openpyxl and et_xmlfile (both MIT, pure Python) are vendored in scripts/vendor and put at the front
of sys.path, so no pip install is needed.

Dropdowns: openpyxl drops the template's dropdown lists (an Excel 2010 extension), so build re-adds
them as standard list validations on the Technical Type cells (List Options A2:A9) and the Integration
Method cells (List Options B2:B7). The warning openpyxl raises about the dropped extension is suppressed.
"""
import argparse
import copy
import json
import math
import os
import re
import sys
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "vendor"))
warnings.filterwarnings("ignore", message=".*Data Validation extension.*")
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

import openpyxl  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402

PLUGIN_ROOT = os.path.dirname(HERE)
DEFAULT_TEMPLATE = os.path.join(PLUGIN_ROOT, "templates", "estimation-template.xlsx")

ALL_PHASES = ["design", "configuration", "development", "uat", "training", "cutover", "support"]
DEFAULT_OVERSIGHT = 0.15
MAX_OVERSIGHT = 0.5
SUMMARY_SHEET = "Detailed Summary"
RATE_NOTE = ("Rate and discount not entered. A lead or PM enters the standard hourly rate in B20 and any "
             "discount in B23; the fee lines show $0 until then.")

# Per area: tab name, column holding the first hours value, phases in column order, text fields in
# column order starting at column B, and the field that must be non-blank.
AREAS = {
    "functional": {"sheet": "Functional", "text": ["task"], "required": "task",
                   "phases": ["design", "configuration", "uat", "training", "cutover", "support"]},
    "technical": {"sheet": "Technical NetSuite", "text": ["task", "type"], "required": "task",
                  "dropdown": ("C", "'List Options'!$A$2:$A$9"),
                  "phases": ["design", "development", "uat", "training", "cutover", "support"]},
    "integration": {"sheet": "Integration", "dropdown": ("C", "'List Options'!$B$2:$B$7"),
                    "text": ["flow", "method", "frequency", "source_system", "source_record",
                             "target_system", "target_record"], "required": "flow",
                    "phases": ["design", "development", "uat", "training", "cutover", "support"]},
}
for _a in AREAS.values():
    _a["first_hours_col"] = 2 + len(_a["text"])           # A is the ID, then the text fields
    _a["total_col"] = _a["first_hours_col"] + len(_a["phases"])


class Fail(Exception):
    def __init__(self, code, msg):
        Exception.__init__(self, msg)
        self.code = code
        self.msg = msg


# ---------- math, the same as the sheet's formulas ----------

def excel_round(x):
    """Excel ROUND(x, 0): half away from zero."""
    return int(math.floor(x + 0.5 + 1e-9)) if x >= 0 else -int(math.floor(-x + 0.5 + 1e-9))


def clean(x):
    x = round(float(x), 6)
    return int(x) if x == int(x) else x


def summarize(hours_by_area, counts, pct):
    """hours_by_area: {area: [ {phase: hours}, ... one dict per row ]}."""
    areas, phases = {}, {p: 0.0 for p in ALL_PHASES}
    oversight_by_area, hourly_by_area, oversight_total = {}, {}, 0.0
    for area, spec in AREAS.items():
        sums = {p: 0.0 for p in spec["phases"]}
        for r in hours_by_area[area]:
            for p in spec["phases"]:
                sums[p] += r.get(p, 0.0)
        subtotal = sum(sums.values())
        over = subtotal * pct
        areas[area] = {p: clean(v) for p, v in sums.items()}
        oversight_by_area[area] = clean(over)
        oversight_total += over
        hourly_by_area[area] = excel_round(subtotal + over)
        for p, v in sums.items():
            phases[p] += v
    return {
        "areas": areas,
        "phases": {p: clean(v) for p, v in phases.items()},
        "oversight_pct": clean(pct),
        "oversight_hours": clean(oversight_total),
        "oversight_by_area": oversight_by_area,
        "hourly_by_area": hourly_by_area,
        "hourly_total": sum(hourly_by_area.values()),
        "rows": counts,
    }


# ---------- validation ----------

def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate(data):
    if not isinstance(data, dict):
        raise Fail(2, "The JSON must be an object")
    pct = data.get("oversight", DEFAULT_OVERSIGHT)
    if pct is None:
        pct = DEFAULT_OVERSIGHT
    if not is_num(pct) or pct < 0 or pct > MAX_OVERSIGHT:
        raise Fail(2, "oversight must be a number from 0 to %s" % MAX_OVERSIGHT)
    rate, discount = data.get("rate"), data.get("discount")
    if rate is not None and (not is_num(rate) or rate < 0):
        raise Fail(2, "rate must be a number of 0 or more, or null")
    if discount is not None and (not is_num(discount) or discount < 0 or discount >= 1):
        raise Fail(2, "discount must be a number from 0 up to (not including) 1, or null")
    rows = {}
    for area, spec in AREAS.items():
        items = data.get(area, [])
        if items is None:
            items = []
        if not isinstance(items, list):
            raise Fail(2, "%s must be a list" % area)
        out = []
        for i, item in enumerate(items, 1):
            where = "%s row %d" % (area, i)
            if not isinstance(item, dict):
                raise Fail(2, "%s must be an object" % where)
            for p in ALL_PHASES:
                if p in item and p not in spec["phases"]:
                    raise Fail(2, "%s: %s hours do not belong on this tab" % (where, p))
            req = item.get(spec["required"])
            if not isinstance(req, str) or not req.strip():
                raise Fail(2, "%s: %s is missing" % (where, spec["required"]))
            text = {}
            for f in spec["text"]:
                v = item.get(f)
                if v is not None and not isinstance(v, str):
                    raise Fail(2, "%s: %s must be text" % (where, f))
                text[f] = (v or "").strip()
            hours = {}
            for p in spec["phases"]:
                v = item.get(p, 0)
                if v is None:
                    v = 0
                if not is_num(v) or v < 0:
                    raise Fail(2, "%s: %s must be a number of 0 or more" % (where, p))
                hours[p] = v
            out.append({"text": text, "hours": hours})
        rows[area] = out
    return pct, rate, discount, rows


# ---------- helpers on the workbook ----------

def open_workbook(path):
    if not os.path.isfile(path):
        raise Fail(3, "File not found: %s" % path)
    try:
        return openpyxl.load_workbook(path)
    except Exception as e:  # not a workbook, or damaged
        raise Fail(3, "Cannot open %s: %s" % (path, e))


def need_sheets(wb):
    for name in [SUMMARY_SHEET] + [s["sheet"] for s in AREAS.values()]:
        if name not in wb.sheetnames:
            raise Fail(2, "Missing tab: %s" % name)


def col_letter(n):
    return openpyxl.utils.get_column_letter(n)


def find_total_row(ws):
    for r in range(2, ws.max_row + 1):
        v = ws.cell(r, 1).value
        if isinstance(v, str) and v.strip().lower() == "total":
            return r
    return None


def num(v, where):
    if v is None or v == "":
        return 0.0
    if not is_num(v) or v < 0:
        raise Fail(2, "%s must be a number of 0 or more (found %r)" % (where, v))
    return float(v)


# ---------- build ----------

def fill_tab(wb, area, rows):
    spec = AREAS[area]
    ws = wb[spec["sheet"]]
    fh, tc = spec["first_hours_col"], spec["total_col"]
    old_total = find_total_row(ws)
    if old_total is None:
        raise Fail(3, "Template tab %s has no Total row" % spec["sheet"])
    data_style = [copy.copy(ws.cell(2, c)._style) for c in range(1, tc + 1)]
    total_style = [copy.copy(ws.cell(old_total, c)._style) for c in range(1, tc + 1)]
    merges = [(m.min_col, m.max_col) for m in list(ws.merged_cells.ranges) if m.min_row == old_total and m.max_row == old_total]
    for m in list(ws.merged_cells.ranges):
        if m.min_row >= 2:
            ws.unmerge_cells(str(m))
    ws.delete_rows(2, max(ws.max_row - 1, 1))

    entries = rows or [{"text": dict.fromkeys(spec["text"], ""), "hours": dict.fromkeys(spec["phases"], 0)}]
    if not rows:
        entries[0]["text"][spec["required"]] = "None"
    n = len(entries)
    total_row = n + 2
    for i, e in enumerate(entries):
        r = i + 2
        vals = ["ZY.%03d" % (i + 1)] + [e["text"][f] or None for f in spec["text"]]
        vals += [e["hours"][p] for p in spec["phases"]]
        vals.append("=SUM(%s%d:%s%d)" % (col_letter(fh), r, col_letter(tc - 1), r))
        for c, v in enumerate(vals, 1):
            cell = ws.cell(r, c)
            cell._style = copy.copy(data_style[c - 1])
            cell.value = v
            if 2 <= c < fh and isinstance(v, str) and v.startswith("="):
                cell.data_type = "s"          # a name that starts with "=" stays text
    for c in range(1, tc + 1):
        cell = ws.cell(total_row, c)
        cell._style = copy.copy(total_style[c - 1])
        if c == 1:
            cell.value = "Total"
        elif c >= fh:
            L = col_letter(c)
            cell.value = "=SUM(%s2:%s%d)" % (L, L, total_row - 1)
    if spec.get("dropdown"):
        col, source = spec["dropdown"]
        dv = DataValidation(type="list", formula1=source, allow_blank=True,
                            showInputMessage=True, showErrorMessage=True)
        dv.add("%s2:%s%d" % (col, col, total_row - 1))
        ws.add_data_validation(dv)
    for lo, hi in merges:
        ws.merge_cells(start_row=total_row, start_column=lo, end_row=total_row, end_column=hi)
    return total_row, n


def point_summary(wb, total_rows, pct, rate, discount):
    ws = wb[SUMMARY_SHEET]
    sheet_for = {spec["sheet"]: area for area, spec in AREAS.items()}
    rx = re.compile(r"('Technical NetSuite'|Functional|Integration)!(\$?[A-Z]+)\$?\d+")

    def sub(m):
        name = m.group(1).strip("'")
        return "%s!%s%d" % (m.group(1), m.group(2), total_rows[sheet_for[name]])

    for r in range(5, 12):
        for c in (3, 4, 5):
            cell = ws.cell(r, c)
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.value = rx.sub(sub, cell.value)
    ws["B17"] = pct
    ws["B20"] = rate
    ws["B23"] = discount
    if rate is None:
        ws["B34"] = RATE_NOTE
    wb.calculation.fullCalcOnLoad = True


def cmd_build(a):
    if not os.path.isfile(a.data):
        raise Fail(3, "Data file not found: %s" % a.data)
    try:
        with open(a.data, encoding="utf-8") as f:
            data = json.load(f)
    except ValueError as e:
        raise Fail(2, "The data file is not valid JSON: %s" % e)
    pct, rate, discount, rows = validate(data)
    wb = open_workbook(a.template or DEFAULT_TEMPLATE)
    try:
        need_sheets(wb)
    except Fail as e:
        raise Fail(3, "Template problem: " + e.msg)
    total_rows, counts = {}, {}
    for area in AREAS:
        total_rows[area], _ = fill_tab(wb, area, rows[area])
        counts[area] = len(rows[area])
    point_summary(wb, total_rows, pct, rate, discount)
    out_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(out_dir, exist_ok=True)
    wb.save(a.out)
    return summarize({k: [r["hours"] for r in v] for k, v in rows.items()}, counts, pct)


# ---------- read ----------

def cmd_read(a):
    wb = open_workbook(a.file)
    need_sheets(wb)
    pct = wb[SUMMARY_SHEET]["B17"].value
    if not is_num(pct) or pct < 0 or pct > MAX_OVERSIGHT:
        raise Fail(2, "Detailed Summary B17 must be a number from 0 to %s (found %r)" % (MAX_OVERSIGHT, pct))
    hours_by_area, counts = {}, {}
    for area, spec in AREAS.items():
        ws = wb[spec["sheet"]]
        fh = spec["first_hours_col"]
        hours_by_area[area], count = [], 0
        for r in range(2, ws.max_row + 1):
            idv = ws.cell(r, 1).value
            if isinstance(idv, str) and idv.strip().lower() == "total":
                break
            hrs = {p: num(ws.cell(r, fh + i).value, "%s!%s%d" % (spec["sheet"], col_letter(fh + i), r))
                   for i, p in enumerate(spec["phases"])}
            name = ws.cell(r, 2).value
            named = isinstance(name, str) and name.strip() and name.strip().lower() != "none"
            other = any(isinstance(ws.cell(r, c).value, str) and ws.cell(r, c).value.strip() for c in range(3, fh))
            if named or other or any(hrs.values()):
                count += 1
            hours_by_area[area].append(hrs)
        counts[area] = count
    return summarize(hours_by_area, counts, pct)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build or read an Zypheryon estimate sheet")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--data", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--template")
    r = sub.add_parser("read")
    r.add_argument("--file", required=True)
    a = ap.parse_args(argv)
    try:
        result = cmd_build(a) if a.cmd == "build" else cmd_read(a)
    except Fail as e:
        sys.stderr.write("build_estimate: %s\n" % e.msg)
        return e.code
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
