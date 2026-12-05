"""Entry points used by the browser (via Pyodide) and the CLI. JSON strings in and out."""
from __future__ import annotations

import json

from . import monthly, register
from .build import build as build_json, filename
from .model import totals
from .profiles import STYLES, default_profile as _default_profile
from .util import split_invoice
from .validate import validate
from .workbook import LAYOUT_MONTHLY, Book, period_by_key, periods, previous_period

_state = {}


def _extractor(book):
    return monthly if book.layout == LAYOUT_MONTHLY else register


def open_book(data):
    if hasattr(data, "to_py"):          # Uint8Array from the browser
        data = data.to_py()
    book = Book(data)
    gstin, name = book.detect_client()
    _state.update(book=book, gstin=gstin, name=name)
    return book


def load(data) -> str:
    book = open_book(data)
    return json.dumps({"layout": book.layout, "gstin": _state["gstin"], "name": _state["name"],
                       "sheets": book.sheet_names, "periods": periods(book), "styles": STYLES})


def default_profile(layout, gstin=None, name=None) -> str:
    return json.dumps(_default_profile(layout, gstin, name))


def make_model(book, period_key, profile):
    period = period_by_key(period_key)
    model = _extractor(book).extract(book, period, profile)
    prev = _extractor(book).extract(book, previous_period(period), profile)
    last = {}
    for inv in prev["invoices"]:
        p, n = split_invoice(inv["no"])
        if n is not None and (p not in last or n > split_invoice(last[p])[1]):
            last[p] = inv["no"]
    model["prev_last"] = last
    return model


def prepare(period_key, profile_json) -> str:
    return json.dumps(make_model(_state["book"], period_key, json.loads(profile_json)))


def result(model, profile):
    out = build_json(model, profile)
    t = totals(model)
    purchase = model["info"].get("Purchase (taxable)")
    sales = t["returns_total"]
    return {"json": out, "filename": filename(model, profile), "totals": t,
            "margin": round((sales - purchase) / sales * 100, 2) if purchase and sales else None,
            "checks": validate(model, profile, model.get("prev_last"))}


def build(model_json, profile_json) -> str:
    return json.dumps(result(json.loads(model_json), json.loads(profile_json)))
