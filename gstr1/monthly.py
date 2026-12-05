"""Layout 1: one sheet per month (e.g. 'Nov 26'), plus Inventory / Sales HSN Summary / Invoice Nos.

Month sheet: rows from row 4 while column A holds an invoice number (NKS0924 ...).
  A invoice no, B date, C HSN, E GST exempt sale, F taxable value, H qty, I GST rate.
Inventory:   a header row of month dates; item rows below it down to the 'Total' row (quantity sold).
Formula cells often have no saved values, so figures are computed from the raw rows and the
cached summary cells are only used for cross checks.
"""
from __future__ import annotations

from .model import doc_ranges, empty_model
from .util import num, r2, split_invoice, to_date


def _month_rows(grid, prefix):
    if prefix is None:
        prefix = split_invoice(grid.get(3, 0))[0]
    rows, r = [], 3
    while True:
        a = grid.get(r, 0)
        if a is None or not str(a).strip().upper().startswith(prefix.upper()) or not prefix:
            break
        d = None
        for c in (1, 2, 3):
            d = to_date(grid.get(r, c))
            if d:
                break
        rate = num(grid.get(r, 8))
        rows.append({
            "no": str(a).strip(), "row": r + 1, "date": d,
            "hsn": str(grid.get(r, 2) or "").strip(),
            "exempt": num(grid.get(r, 4)), "taxable": num(grid.get(r, 5)),
            "qty": num(grid.get(r, 7)), "rate": rate * 100 if 0 < rate < 1 else rate,
        })
        r += 1
    cached_total = None
    for rr in range(r, r + 10):
        if any("total" in str(grid.get(rr, c) or "").lower() for c in (0, 1, 2)):
            cached_total = grid.get(rr, 12)
            break
    return rows, cached_total


def _inventory_qty(book, y, m):
    name = book.find_sheet(r"^inventory$") or book.find_sheet(r"inventory")
    if not name:
        return None, "Inventory sheet not found", None
    g = book.grid(name)
    for hr in range(min(12, len(g))):
        for c in range(g.ncols):
            d = to_date(g.get(hr, c))
            if d and (d.year, d.month) == (y, m):
                q, cached, r = 0.0, None, hr + 1
                while r < min(len(g), hr + 80):
                    if "total" in str(g.get(r, 1) or "").lower():
                        cached = g.get(r, c)
                        break
                    q += num(g.get(r, c))
                    r += 1
                col = _col_letter(c)
                return q, f"Inventory column {col}, rows {hr + 2}–{r}", cached
    return None, f"No Inventory column dated {m:02d}/{y}", None


def _col_letter(c):
    s = ""
    c += 1
    while c:
        c, rem = divmod(c - 1, 26)
        s = chr(65 + rem) + s
    return s


def _summary_row(grid, y, m):
    """Row of a summary sheet whose first columns hold a date or month name for (y, m)."""
    if grid is None:
        return None
    for r in range(len(grid)):
        for c in range(3):
            v = grid.get(r, c)
            d = to_date(v)
            if d and (d.year, d.month) == (y, m):
                return r
    return None


def _purchase(book, period):
    g = book.grid("Purchase") if "Purchase" in book.sheet_names else None
    if g is None:
        return None
    tot, found = 0.0, False
    for r in range(len(g)):
        d = to_date(g.get(r, 0))
        if d and [d.year, d.month] in period["months"]:
            tot += num(g.get(r, 4))
            found = True
    return r2(tot) if found else None


def extract(book, period, profile):
    model = empty_model(period)
    note = lambda level, msg: model["notes"].append({"level": level, "msg": msg})
    sheets = book.month_sheets()
    prefix = profile.get("prefix") or None
    exempt_total = qty_total = 0.0
    rated = {}
    sources = []
    for y, m in period["months"]:
        name = sheets.get((y, m))
        if not name:
            note("error", f"No sheet for {m:02d}/{y} in the workbook")
            continue
        rows, cached_total = _month_rows(book.grid(name), prefix)
        if not rows:
            note("error", f'Sheet "{name}" has no invoices from row 4 down')
        for row in rows:
            model["invoices"].append({"no": row["no"], "date": row["date"].isoformat() if row["date"] else None,
                                      "row": row["row"], "sheet": name})
            exempt_total += row["exempt"]
            if row["taxable"]:
                key = (row["hsn"] or profile["hsn"], row["rate"])
                acc = rated.setdefault(key, {"txval": 0.0, "qty": 0.0})
                acc["txval"] += row["taxable"]
                acc["qty"] += row["qty"]
        month_txval = sum(r["exempt"] + r["taxable"] for r in rows)
        if isinstance(cached_total, (int, float)) and abs(cached_total - month_txval) >= 0.01:
            note("warn", f'"{name}" Total row (col M) shows {cached_total}, invoices add up to {r2(month_txval)}')

        q, src, cached_q = _inventory_qty(book, y, m)
        if q is None:
            note("error", src)
        else:
            qty_total += q
            sources.append(src)
            if isinstance(cached_q, (int, float)) and abs(cached_q - q) >= 0.01:
                note("warn", f"Inventory Total cell shows {cached_q}, item rows add up to {q}")

        # cross checks with cached summary sheets (only when Excel saved values)
        hs = book.grid("Sales HSN Summary") if "Sales HSN Summary" in book.sheet_names else None
        r = _summary_row(hs, y, m)
        if r is not None:
            for col, label, val in ((5, "qty (col F)", q), (7, "taxable value (col H)", month_txval)):
                cv = hs.get(r, col)
                if isinstance(cv, (int, float)) and val is not None and abs(cv - val) >= 0.01:
                    note("warn", f'"Sales HSN Summary" {label} shows {cv}, computed {r2(val)}')
        inv = book.grid("Invoice Nos") if "Invoice Nos" in book.sheet_names else None
        r = _summary_row(inv, y, m)
        if r is not None and rows:
            for col, label, val in ((2, "from", rows[0]["no"]), (3, "to", rows[-1]["no"]), (4, "count", len(rows))):
                cv = inv.get(r, col)
                if cv not in (None, "") and str(cv).strip() != str(val):
                    note("warn", f'"Invoice Nos" {label} shows {cv}, month sheet gives {val}')

    hsn_code = profile.get("hsn") or "0709"
    if exempt_total:
        model["nil"]["INTRAB2C"]["nil_amt"] = r2(exempt_total)
        model["hsn_b2c"].append({"hsn": hsn_code, "desc": profile.get("hsn_desc", {}).get(hsn_code, ""),
                                 "uqc": profile.get("uqc") or "KGS", "rt": 0, "qty": r2(qty_total),
                                 "txval": r2(exempt_total), "intra_share": 1.0})
    for (code, rate), acc in sorted(rated.items()):
        model["b2cs"].append({"pos": profile["gstin"][:2], "intra": True, "rt": rate, "txval": r2(acc["txval"])})
        model["hsn_b2c"].append({"hsn": code, "desc": profile.get("hsn_desc", {}).get(code, ""),
                                 "uqc": profile.get("uqc") or "KGS", "rt": rate, "qty": r2(acc["qty"]),
                                 "txval": r2(acc["txval"]), "intra_share": 1.0})
    model["docs"] = doc_ranges(model["invoices"])
    purchase = _purchase(book, period)
    model["info"] = {"Invoices read": len(model["invoices"]),
                     "Quantity source": "; ".join(sources) or "—",
                     "Purchase (taxable)": purchase}
    return model
