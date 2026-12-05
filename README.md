# GSTR-1 JSON Generator – New Kerala Store

A browser app that reads `GST_Accounting_FY_2026-27.xlsx` and produces the GSTR-1 JSON for upload on the GST portal. Everything runs in the browser, so no data leaves your computer.

## Use
1. Open `index.html` (double-click it, or host the folder on GitHub Pages). SheetJS is bundled in `lib/`, so it works offline.
2. Drop the workbook, pick the month (the latest month is selected by default).
3. Check the figures and validation messages. You can edit any value.
4. Click **Generate GSTR-1 JSON** to get `returns_GSTR1_<GSTIN>_<MMYYYY>.json`.

Use **Settings** to change GSTIN, HSN, description, UQC, JSON version or invoice prefix. Settings are saved in localStorage.

## How figures are computed
The workbook's formula cells usually have no saved values, so the app works the figures out from the raw data:
- **Invoices**: month sheet, rows from row 4 while column A starts with `NKS`. Taxable value = column E + column F. From/To/count come from the first, last and number of rows.
- **Quantity**: `Inventory` sheet, the column whose header date falls in the month, summing the item rows down to the `Total` row.
- **Purchase** (shown for information only): `Purchase` sheet, column E for bills dated in the month.
- If `Sales HSN Summary`, `Invoice Nos` or the Total cells have saved values, they're compared with these figures and any differences are shown as warnings.

## Test
```bash
node test/run.js path/to/GST_Accounting_FY_2026-27.xlsx path/to/filed_GSTR1.json
```
This checks October 2026 and November 2026 against known figures. If you pass a filed November JSON, it also compares the output with it, ignoring chksum, flag and fil_dt. Keep workbooks and filed returns out of the repo (`samples/` is git-ignored).
