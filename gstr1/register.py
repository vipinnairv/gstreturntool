"""Layout 2: a single 'Sales Register' sheet (one row per invoice line), with
'Customer Master' for recipient GSTIN / place of supply.

Columns are found by their header text, so they can move:
  Customer Name, Customer Type, State, Invoice No, Invoice Date, HSN Code, UOM,
  GST Rate, Qty, Taxable Value, IGST, CGST, SGST
"""
from __future__ import annotations

from .model import doc_ranges, empty_model
from .util import num, parse_month_name, r2, state_code, tax, to_date, uqc_from_uom

COLS = {
    "customer": ["customer name", "party name", "customer"],
    "ctype": ["customer type", "supply type", "type"],
    "state": ["state", "place of supply", "pos"],
    "inum": ["invoice no", "invoice number", "bill no"],
    "idate": ["invoice date", "bill date", "date"],
    "month": ["month"],
    "product": ["product name", "item", "description"],
    "hsn": ["hsn code", "hsn"],
    "uom": ["uom", "uqc", "unit"],
    "rate": ["gst rate", "rate"],
    "qty": ["qty", "quantity"],
    "txval": ["taxable value", "taxable amount"],
    "iamt": ["igst"], "camt": ["cgst"], "samt": ["sgst"],
}


def _sheet(book):
    return book.find_sheet(r"^sales register$") or book.find_sheet(r"sales register")


def register_rows(book):
    g = book.grid(_sheet(book))
    hr, cols = g.find_header_row("invoice no", "taxable value")
    idx = {k: next((cols[n] for n in names if n in cols), None) for k, names in COLS.items()}
    get = lambda r, k: g.get(r, idx[k]) if idx[k] is not None else None
    out = []
    for r in range(hr + 1, len(g)):
        inum = get(r, "inum")
        if inum in (None, "") or str(inum).strip().lower().startswith("total"):
            continue
        d = to_date(get(r, "idate"))
        if d is None:
            pm = parse_month_name(get(r, "month"))
            d = None if pm is None else to_date(f"1/{pm[1]}/{pm[0]}")
        rate = num(get(r, "rate"))
        out.append({
            "row": r + 1, "inum": str(inum).strip(), "date": d,
            "customer": str(get(r, "customer") or "").strip(),
            "ctype": str(get(r, "ctype") or "").strip(),
            "state": get(r, "state"),
            "hsn": str(get(r, "hsn") or "").strip(),
            "uom": get(r, "uom"),
            "rate": round(rate * 100, 4) if 0 < rate < 1 else rate,
            "qty": num(get(r, "qty")), "txval": num(get(r, "txval")),
            "iamt": num(get(r, "iamt")), "camt": num(get(r, "camt")), "samt": num(get(r, "samt")),
        })
    return out


def _customers(book):
    name = book.find_sheet(r"customer master")
    if not name:
        return {}
    g = book.grid(name)
    hr, cols = g.find_header_row("gstin of recipient")
    if hr is None:
        return {}
    cname = next((c for k, c in cols.items() if k.startswith("customer name")), 1)
    cg = cols.get("gstin of recipient")
    cpos = next((c for k, c in cols.items() if k.startswith("pos")), None)
    out = {}
    for r in range(hr + 1, len(g)):
        n = g.get(r, cname)
        if not n:
            continue
        out[str(n).strip().lower()] = {
            "gstin": str(g.get(r, cg) or "").strip().upper() or None,
            "pos": state_code(g.get(r, cpos)) if cpos is not None else None,
        }
    return out


def _purchase(book, period):
    for name in book.sheet_names:
        if "purchase" not in name.lower():
            continue
        g = book.grid(name)
        hr, cols = g.find_header_row("invoice date", "taxable value")
        if hr is None:
            continue
        tot = 0.0
        for r in range(hr + 1, len(g)):
            d = to_date(g.get(r, cols["invoice date"]))
            if d and [d.year, d.month] in period["months"]:
                tot += num(g.get(r, cols["taxable value"]))
        return r2(tot)
    return None


def extract(book, period, profile):
    model = empty_model(period)
    note = lambda level, msg: model["notes"].append({"level": level, "msg": msg})
    home = profile["gstin"][:2]
    customers = _customers(book)
    descs = profile.get("hsn_desc", {})
    rows = [r for r in register_rows(book) if r["date"] and [r["date"].year, r["date"].month] in period["months"]]
    if not rows:
        note("error", "No Sales Register rows dated in this period")

    b2b, b2cs, hsn = {}, {}, {}
    recorded_tax = computed_tax = 0.0
    seen_inv = {}
    missing_gstin = set()
    for r in rows:
        cust = customers.get(r["customer"].lower(), {})
        is_b2b = "b2b" in r["ctype"].lower() or (r["ctype"] == "" and cust.get("gstin"))
        if is_b2b and not cust.get("gstin"):
            missing_gstin.add(r["customer"])
            is_b2b = False
        pos = cust.get("pos") or state_code(r["state"], home)
        intra = pos == home
        if r["inum"] not in seen_inv:
            seen_inv[r["inum"]] = r
            model["invoices"].append({"no": r["inum"], "date": r["date"].isoformat(), "row": r["row"],
                                      "sheet": "Sales Register"})
        elif seen_inv[r["inum"]]["date"] != r["date"]:
            note("warn", f"Invoice {r['inum']} has lines with different dates (row {r['row']})")

        if r["rate"] == 0:
            key = ("INTRA" if intra else "INTR") + ("B2B" if is_b2b else "B2C")
            model["nil"][key]["nil_amt"] += r["txval"]
        elif is_b2b:
            inv = b2b.setdefault(r["inum"], {"ctin": cust["gstin"], "name": r["customer"], "inum": r["inum"],
                                             "idt": r["date"].strftime("%d-%m-%Y"), "pos": pos, "intra": intra,
                                             "items": {}})
            inv["items"][r["rate"]] = inv["items"].get(r["rate"], 0.0) + r["txval"]
        else:
            k = (intra, pos, r["rate"])
            b2cs[k] = b2cs.get(k, 0.0) + r["txval"]

        hk = ("b2b" if is_b2b else "b2c", r["hsn"], r["rate"], uqc_from_uom(r["uom"], profile.get("uqc") or "OTH"))
        h = hsn.setdefault(hk, {"qty": 0.0, "txval": 0.0, "intra": 0.0})
        h["qty"] += r["qty"]
        h["txval"] += r["txval"]
        h["intra"] += r["txval"] if intra else 0.0
        recorded_tax += r["iamt"] + r["camt"] + r["samt"]
        computed_tax += tax(r["txval"], r["rate"])

    for c in sorted(missing_gstin):
        note("error", f'"{c}" is marked B2B but has no GSTIN in Customer Master; treated as B2C')
    if rows and abs(recorded_tax - computed_tax) > 1:
        note("warn", f"Tax in the Sales Register ({r2(recorded_tax)}) differs from rate × taxable value ({r2(computed_tax)})")

    for t in model["nil"].values():
        t["nil_amt"] = r2(t["nil_amt"])
    for inv in b2b.values():
        inv["items"] = [{"rt": rt, "txval": r2(v)} for rt, v in sorted(inv["items"].items())]
        model["b2b"].append(inv)
    model["b2cs"] = [{"pos": pos, "intra": intra, "rt": rt, "txval": r2(v)}
                     for (intra, pos, rt), v in sorted(b2cs.items(), key=lambda kv: (not kv[0][0], kv[0][1], kv[0][2]))]
    for (kind, code, rt, uqc), h in sorted(hsn.items(), key=lambda kv: (kv[0][1], kv[0][2])):
        model["hsn_" + kind].append({
            "hsn": code, "desc": descs.get(code, ""), "uqc": uqc, "rt": rt, "qty": r2(h["qty"]),
            "txval": r2(h["txval"]), "intra_share": (h["intra"] / h["txval"]) if h["txval"] else 1.0,
        })
    model["docs"] = doc_ranges(model["invoices"])
    model["info"] = {"Invoice lines read": len(rows), "Invoices": len(model["invoices"]),
                     "Purchase (taxable)": _purchase(book, period)}
    return model
