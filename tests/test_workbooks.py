import json

from conftest import env_file
from gstr1.api import make_model, open_book, result, _state
from gstr1.profiles import default_profile

IGNORE = {"chksum", "flag", "fil_dt"}


def strip(o):
    if isinstance(o, dict):
        return {k: strip(v) for k, v in o.items() if k not in IGNORE}
    if isinstance(o, list):
        return [strip(v) for v in o]
    return o


def run(xlsx, period):
    book = open_book(xlsx.read_bytes())
    profile = default_profile(book.layout, _state["gstin"], _state["name"])
    return result(make_model(book, period, profile), profile)


def test_nks_months():
    xlsx = env_file("GSTR1_NKS_XLSX")
    for period, txval, qty, frm, to, n in [("2026-10", 191498, 3535, "NKS0924", "NKS1060", 137),
                                           ("2026-11", 201705, 3430, "NKS1061", "NKS1201", 141)]:
        res = run(xlsx, period)
        h = res["json"]["hsn"]["hsn_b2c"][0]
        d = res["json"]["doc_issue"]["doc_det"][0]["docs"][0]
        assert (h["txval"], h["qty"], d["from"], d["to"], d["totnum"]) == (txval, qty, frm, to, n)
        assert not [c for c in res["checks"] if c["level"] != "ok"]


def test_nks_matches_filed():
    res = run(env_file("GSTR1_NKS_XLSX"), "2026-11")
    assert strip(res["json"]) == strip(json.loads(env_file("GSTR1_NKS_FILED").read_text()))


def test_register_matches_filed():
    res = run(env_file("GSTR1_REG_XLSX"), "FY2026-Q2")
    assert strip(res["json"]) == strip(json.loads(env_file("GSTR1_REG_FILED").read_text()))
    assert not [c for c in res["checks"] if c["level"] == "error"]
