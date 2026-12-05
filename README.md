# GSTR-1 JSON Generator

Turns a client's accounting workbook into the GSTR-1 JSON file for the GST portal / offline tool.

All the work (reading the workbook, totals, checks, building the JSON) is done by the Python package in `gstr1/`. The same code runs in two places:

- **In the browser.** The web page loads Python through [Pyodide](https://pyodide.org), which is bundled in `vendor/`. The workbook is never uploaded anywhere.
- **On the command line**, for scripting or batch use.

## Web app

Open the GitHub Pages site, drop the workbook, pick the month or quarter, check the figures and click **Download JSON**.

- The client is recognised from the GSTIN printed in the workbook. Settings (JSON version, layout, HSN descriptions, …) are remembered per GSTIN in that browser.
- Every figure can be edited before download. Taxes and checks recalculate as you type.
- To run it locally (browsers won't start Python from a `file://` page), use:

```bash
python -m gstr1 serve
```

## Command line

```bash
pip install -r requirements.txt
```

```bash
python -m gstr1 Accounting_FY_2026-27.xlsx --list
```

```bash
python -m gstr1 Accounting_FY_2026-27.xlsx --period FY2026-Q2
```

```bash
python -m gstr1 GST_Accounting_FY_2026-27.xlsx --period 2026-11 -o nov.json
```

Periods are `YYYY-MM` for a month or `FYyyyy-Qn` for a quarter (Indian FY, so `FY2026-Q2` is Jul–Sep 2026, return period `092026`). The command prints the totals and checks. It exits with code 1 if any check is an error.

## Workbook layouts supported

| Layout | How it's recognised | Where figures come from |
|---|---|---|
| **Monthly sheets** (e.g. New Kerala Store) | sheets named `Apr 26`, `Nov 26` … | Month sheet rows from row 4 (invoice no in A, exempt sale E, taxable F, rate I), quantity from the `Inventory` sheet's column for the month. `Sales HSN Summary`, `Invoice Nos` and Total cells are only cross-checked. |
| **Sales register** (e.g. Shree Arun Traders) | a `Sales Register` sheet with `Invoice No` and `Taxable Value` headers | One row per invoice line. Columns are found by header name. `Customer Master` gives recipient GSTIN / place of supply for B2B. |

Tables produced: B2B (4A), B2C others (7), nil / exempt (8), HSN summary split B2B / B2C (12) and documents issued (13).

Two JSON layouts are available in Settings: **Full** (the portal download format, as filed for New Kerala Store) and **Offline tool** (only filled sections, as the GST offline tool exports).

## Checks

GSTIN check digit · invoices found · no gaps or duplicates in each series · series continues from the previous period · invoice dates inside the period · HSN total = B2B + B2C + nil · quantity > 0 and description filled for each HSN · cancelled ≤ total · B2B customers have a GSTIN · tax in the register = rate × taxable value · cached summary cells agree with the raw rows.

## Tests

```bash
pytest -q
```

Unit tests always run. The end-to-end tests compare generated files with returns that were actually filed. They need local copies of the workbooks, which are never committed (see `tests/conftest.py` for the environment variables).
