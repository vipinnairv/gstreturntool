"""Checks before upload. Returns [{level: error|warn|ok, msg}]."""
from __future__ import annotations

from datetime import date

from .model import totals
from .util import gstin_checksum_ok, split_invoice


def validate(model, profile, prev_last=None):
    out = []
    add = lambda level, msg: out.append({"level": level, "msg": msg})
    g = (profile.get("gstin") or "").upper()
    if not g:
        add("error", "GSTIN is empty – set it in Settings")
    elif not gstin_checksum_ok(g):
        add("error", f"GSTIN {g} is not valid (15 characters with a correct check digit)")
    elif not (1 <= int(g[:2]) <= 38 or g[:2] == "97"):
        add("error", f"GSTIN state code {g[:2]} is not valid")
    else:
        add("ok", f"GSTIN {g} is valid")

    out.extend(model.get("notes", []))
    invs = model["invoices"]
    if not invs:
        add("error", "No invoices found for this period")

    # continuity per series
    series = {}
    for inv in invs:
        p, n = split_invoice(inv["no"])
        series.setdefault(p, []).append((n, inv["no"]))
    for p, items in series.items():
        nums = [n for n, _ in items if n is not None]
        dups = sorted({no for n, no in items if n is not None and nums.count(n) > 1})
        if dups:
            add("error", "Duplicate invoice numbers: " + ", ".join(dups))
        s = sorted(set(nums))
        gaps = [f"{a}→{b}" for a, b in zip(s, s[1:]) if b != a + 1]
        if gaps:
            missing = sum(b - a - 1 for a, b in zip(s, s[1:]))
            add("error", f"Series {p or '(no prefix)'}: {missing} number(s) missing between " + ", ".join(gaps[:8]))
        if any(b < a for a, b in zip(nums, nums[1:])):
            add("warn", f"Series {p}: invoices are not in number order in the sheet")
        if s and not dups and not gaps:
            add("ok", f"Series {items[0][1]} … {items[-1][1]}: {len(s)} invoices, no gaps or duplicates")
        if prev_last and p in prev_last and s:
            last_p, last_n = split_invoice(prev_last[p])
            if s[0] != last_n + 1:
                add("error", f"First invoice {p}{s[0]} does not follow the previous period's last {prev_last[p]}")
            else:
                add("ok", f"Series continues from the previous period ({prev_last[p]})")

    months = model["period"]["months"]
    bad = [i["no"] for i in invs if not i.get("date") or [date.fromisoformat(i["date"]).year,
                                                             date.fromisoformat(i["date"]).month] not in months]
    if bad:
        add("warn", f"{len(bad)} invoice(s) with no date or a date outside the period: " + ", ".join(bad[:10]))
    elif invs:
        add("ok", "All invoice dates fall inside the period")

    t = totals(model)
    if abs(t["hsn_txval"] - t["returns_total"]) >= 0.01:
        add("error", f"HSN summary taxable value {t['hsn_txval']} ≠ B2B + B2C + nil total {t['returns_total']}")
    elif invs:
        add("ok", f"HSN summary agrees with the supplies tables ({t['hsn_txval']})")
    for h in model["hsn_b2b"] + model["hsn_b2c"]:
        if not (h["qty"] > 0):
            add("error", f"HSN {h['hsn']} @ {h['rt']}%: quantity must be more than 0")
        if not str(h.get("desc") or "").strip():
            add("warn", f"HSN {h['hsn']}: description is empty – type it in the HSN table (it is remembered)")
    for d in model["docs"]:
        tot, can = int(d.get("totnum") or 0), int(d.get("cancel") or 0)
        if can < 0 or can > tot:
            add("error", f"Documents {d['from']}–{d['to']}: cancelled must be between 0 and {tot}")
    return out
