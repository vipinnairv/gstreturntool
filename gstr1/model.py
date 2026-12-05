"""The return 'model': plain dicts/lists (JSON friendly) that the UI can edit."""
from __future__ import annotations

from .util import r2, split_invoice, tax

NIL_TYPES = ["INTRAB2B", "INTRAB2C", "INTRB2B", "INTRB2C"]


def empty_model(period):
    return {
        "period": period,
        "b2b": [],            # [{ctin, name, inum, idt, val, pos, intra, items:[{rt, txval}]}]
        "b2cs": [],           # [{pos, intra, rt, txval}]
        "nil": {t: {"nil_amt": 0.0, "expt_amt": 0.0, "ngsup_amt": 0.0} for t in NIL_TYPES},
        "hsn_b2b": [],        # [{hsn, desc, uqc, rt, qty, txval, intra_share}]
        "hsn_b2c": [],
        "docs": [],           # [{from, to, totnum, cancel}]
        "invoices": [],       # [{no, date, row, sheet}] one per invoice, in sheet order
        "notes": [],          # [{level, msg}] found while reading
        "info": {},           # anything shown for information only
    }


def hsn_tax(row):
    """(iamt, camt, samt) for an HSN row from its taxable value, rate and intra-state share."""
    share = row.get("intra_share", 1.0)
    intra = r2(row["txval"] * share)
    inter = r2(row["txval"] - intra)
    half = tax(intra, row["rt"], 0.5)
    return tax(inter, row["rt"]), half, half


def b2cs_tax(row):
    if row["intra"]:
        half = tax(row["txval"], row["rt"], 0.5)
        return 0.0, half, half
    return tax(row["txval"], row["rt"]), 0.0, 0.0


def doc_ranges(invoices):
    """Group invoice numbers by prefix into documents-issued rows."""
    groups = {}
    for inv in invoices:
        prefix, n = split_invoice(inv["no"])
        groups.setdefault(prefix, []).append((n if n is not None else 0, inv["no"]))
    out = []
    for prefix, items in groups.items():
        items.sort()
        nums = {n for n, _ in items}
        out.append({"from": items[0][1], "to": items[-1][1], "totnum": len(nums), "cancel": 0})
    return out


def totals(model):
    b2b = sum(i["txval"] for inv in model["b2b"] for i in inv["items"])
    b2cs = sum(r["txval"] for r in model["b2cs"])
    nil = sum(sum(v.values()) for v in model["nil"].values())
    hsn_rows = model["hsn_b2b"] + model["hsn_b2c"]
    taxes = [b2cs_tax(r) for r in model["b2cs"]]
    for inv in model["b2b"]:
        for it in inv["items"]:
            t = tax(it["txval"], it["rt"], 0.5)
            taxes.append((0.0, t, t) if inv["intra"] else (tax(it["txval"], it["rt"]), 0.0, 0.0))
    return {
        "b2b": r2(b2b), "b2cs": r2(b2cs), "nil": r2(nil),
        "returns_total": r2(b2b + b2cs + nil),
        "hsn_txval": r2(sum(h["txval"] for h in hsn_rows)),
        "hsn_qty": r2(sum(h["qty"] for h in hsn_rows)),
        "iamt": r2(sum(t[0] for t in taxes)), "camt": r2(sum(t[1] for t in taxes)),
        "samt": r2(sum(t[2] for t in taxes)),
        "tax": r2(sum(sum(t) for t in taxes)),
        "invoices": sum(int(d.get("totnum") or 0) - int(d.get("cancel") or 0) for d in model["docs"]),
    }
