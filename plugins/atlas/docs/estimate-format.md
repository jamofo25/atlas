# Estimate sheets

Every SDD produces an estimate sheet, and no SOW or CO is drafted until the project has one. The sheet is the Zypheryon estimation template (`templates/estimation-template.xlsx`) filled with rows, like the template'stt's ACME Assembly Unbuild example.

| Rule | Value |
|---|---|
| Project Oversight % | 15% by default (Detailed Summary B17). The user may change it per estimate |
| Rate (B20) and discount (B23) | Pricing: filled only when the effective role is lead or pm AND the user supplies the numbers. Otherwise left blank, so fee formulas evaluate to 0, and a note is written in Detailed Summary B34 |
| LOE sign-off | Reminder only: "Confirm the delivery lead has signed off on the LOE before sending the SOW" |
| File name | `Zypheryon - <Client> - <Project or feature> Estimate.xlsx`, saved by the deliver skill (type Estimate) into the project's Contracts or SOW subfolder |

### `scripts/build_estimate.py`
openpyxl is vendored in `scripts/vendor/` (openpyxl and et_xmlfile, both MIT, pure Python) and put on `sys.path` by the script. No pip install is needed.

`build --data <json> --out <xlsx> [--template <xlsx>]`. The JSON looks like this:
```json
{"client": "ACME", "project": "Assembly Unbuild", "oversight": 0.15, "rate": null, "discount": null,
 "functional": [{"task": "Saved Search(es)", "design": 1, "configuration": 3, "uat": 0, "training": 0, "cutover": 0.5, "support": 2}],
 "technical": [{"task": "Assembly Unbuild Client Script", "type": "Client", "design": 2, "development": 12, "uat": 4, "training": 1, "cutover": 0.5, "support": 6}],
 "integration": [{"flow": "...", "method": "REST API", "frequency": "Scheduled", "source_system": "...", "source_record": "...", "target_system": "...", "target_record": "...", "design": 0, "development": 0, "uat": 0, "training": 0, "cutover": 0, "support": 0}]}
```

What `build` does to each tab (Functional, Technical NetSuite, Integration):
1. Clears the template's data rows.
2. Writes N rows from row 2 with IDs `ZY.001` onward and a row SUM formula in the Total column, styling every row like template row 2. A tab with no rows gets one row named "None" with zeros, like the example's Integration tab.
3. Writes the Total row at N+2 with SUM formulas over rows 2 to N+1, styled like the template's Total row.
4. Points every reference in Detailed Summary rows 5 to 11 at the new Total row.
5. Sets B17 to the oversight %, B20 and B23 to the rate and discount (blank when not supplied), and `fullCalcOnLoad` so Excel recalculates on open.

It prints a JSON summary to stdout with phase totals by area, the oversight hours, and the hourly totals, calculated the same way as the sheet's formulas. The Instructions, SOW Summary, and List Options tabs are unchanged.

`read --file <xlsx>` reads any estimate built from this template, including hand-made ones. It reads the data rows of the three tabs (stopping at the row whose ID cell is "Total") and B17, then prints the same JSON summary computed from those row values. It never trusts cached formula values.

Exit codes: 0 ok, 2 invalid data (missing task names, negative hours, oversight outside 0 to 0.5), 3 template or file not found.

