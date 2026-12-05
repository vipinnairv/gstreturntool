"""Model -> GSTR-1 JSON (portal / offline tool upload format)."""
from __future__ import annotations

from .model import NIL_TYPES, b2cs_tax, hsn_tax
from .util import clean_num, r2, tax

DOC_TYPES = {1: "Invoices for outward supply"}


def _n(x):
    return clean_num(r2(x))


def _hsn_rows(rows, compact):
    out = []
    for i, h in enumerate(rows, 1):
        iamt, camt, samt = hsn_tax(h)
        row = {"num": i, "hsn_sc": h["hsn"], "desc": h.get("desc", ""), "uqc": h["uqc"], "qty": _n(h["qty"]),
               "rt": clean_num(float(h["rt"])), "txval": _n(h["txval"]),
               "iamt": _n(iamt), "camt": _n(camt), "samt": _n(samt)}
        if compact:
            row["csamt"] = 0
        out.append(row)
    return out


def build(model, profile):
    compact = profile.get("style") == "compact"
    out = {"gstin": profile["gstin"], "fp": model["period"]["fp"], "version": profile["version"], "hash": "hash"}
    if not compact:
        out["gt"] = 0.0
        out["cur_gt"] = 0.0

    if model["b2b"]:
        by_ctin = {}
        for inv in model["b2b"]:
            itms = []
            val = 0.0
            for k, it in enumerate(inv["items"], 1):
                det = {"rt": clean_num(float(it["rt"])), "txval": _n(it["txval"])}
                if inv["intra"]:
                    half = tax(it["txval"], it["rt"], 0.5)
                    det.update(camt=_n(half), samt=_n(half))
                    val += it["txval"] + 2 * half
                else:
                    det["iamt"] = _n(tax(it["txval"], it["rt"]))
                    val += it["txval"] + det["iamt"]
                det["csamt"] = 0
                itms.append({"num": k, "itm_det": det})
            by_ctin.setdefault(inv["ctin"], []).append({
                "inum": inv["inum"], "idt": inv["idt"], "val": _n(val), "pos": inv["pos"],
                "rchrg": "N", "inv_typ": "R", "itms": itms})
        out["b2b"] = [{"ctin": c, "inv": invs} for c, invs in by_ctin.items()]

    if model["b2cs"]:
        rows = []
        for r in model["b2cs"]:
            iamt, camt, samt = b2cs_tax(r)
            row = {"sply_ty": "INTRA" if r["intra"] else "INTER", "rt": clean_num(float(r["rt"])), "typ": "OE",
                   "pos": r["pos"], "txval": _n(r["txval"])}
            if r["intra"]:
                row.update(camt=_n(camt), samt=_n(samt))
            else:
                row["iamt"] = _n(iamt)
            row["csamt"] = 0
            rows.append(row)
        out["b2cs"] = rows

    hsn_b2c = _hsn_rows(model["hsn_b2c"], compact)
    hsn_b2b = _hsn_rows(model["hsn_b2b"], compact)
    if not hsn_b2b and hsn_b2c:
        # the portal / offline tool keep a zero B2B row when there are no B2B supplies
        z = dict(hsn_b2c[0], qty=0, rt=0, txval=0, iamt=0, camt=0, samt=0)
        hsn_b2b = [z]
    hsn = {"hsn_b2b": hsn_b2b, "hsn_b2c": hsn_b2c}

    nil_rows = []
    for t in NIL_TYPES:
        v = model["nil"][t]
        row = {"sply_ty": t, "expt_amt": _n(v["expt_amt"]), "nil_amt": _n(v["nil_amt"]), "ngsup_amt": _n(v["ngsup_amt"])}
        if not compact or any(row[k] for k in ("expt_amt", "nil_amt", "ngsup_amt")):
            nil_rows.append(row)

    docs = [{"num": i, "from": d["from"], "to": d["to"], "totnum": int(d["totnum"] or 0),
             "cancel": int(d["cancel"] or 0), "net_issue": int(d["totnum"] or 0) - int(d["cancel"] or 0)}
            for i, d in enumerate(model["docs"], 1) if int(d["totnum"] or 0) > 0]
    if compact:
        doc_det = [{"doc_num": 1, "doc_typ": DOC_TYPES[1], "docs": docs}] if docs else []
    else:
        doc_det = [{"doc_num": n, "docs": docs if n == 1 else []} for n in range(1, 13)]

    if compact:
        if nil_rows:
            out["nil"] = {"inv": nil_rows}
        if doc_det:
            out["doc_issue"] = {"doc_det": doc_det}
        out["hsn"] = hsn
    else:
        out["hsn"] = hsn
        out["nil"] = {"inv": nil_rows}
        out["doc_issue"] = {"doc_det": doc_det}
    return out


def filename(model, profile):
    return f"returns_GSTR1_{profile['gstin']}_{model['period']['fp']}.json"
