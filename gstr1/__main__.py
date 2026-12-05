"""Command line:

  python -m gstr1 WORKBOOK.xlsx --list
  python -m gstr1 WORKBOOK.xlsx --period 2026-11 [-o out.json]
  python -m gstr1 WORKBOOK.xlsx --period FY2026-Q2 --gstin 24XXXXX... --version GST3.2.4
  python -m gstr1 serve [--port 8000]       # run the web app locally
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .api import make_model, open_book, result
from .profiles import STYLES, default_profile
from .workbook import periods

ICON = {"error": "✗", "warn": "!", "ok": "✓"}


def serve(port):
    import functools
    import http.server
    import webbrowser
    root = Path(__file__).resolve().parent.parent
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    url = f"http://localhost:{port}/"
    print(f"Serving {root} at {url}  (Ctrl+C to stop)")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "serve":
        ap = argparse.ArgumentParser(prog="python -m gstr1 serve")
        ap.add_argument("--port", type=int, default=8000)
        serve(ap.parse_args(argv[1:]).port)
        return 0

    ap = argparse.ArgumentParser(prog="python -m gstr1", description="Build GSTR-1 JSON from an accounting workbook")
    ap.add_argument("workbook")
    ap.add_argument("--list", action="store_true", help="list the periods found")
    ap.add_argument("--period", help="YYYY-MM for a month, FYyyyy-Qn for a quarter (default: latest)")
    ap.add_argument("--gstin")
    ap.add_argument("--version", dest="json_version")
    ap.add_argument("--style", choices=list(STYLES))
    ap.add_argument("-o", "--output", help="output file (default: portal file name in the current folder)")
    a = ap.parse_args(argv)

    book = open_book(Path(a.workbook).read_bytes())
    from .api import _state
    profile = default_profile(book.layout, a.gstin or _state["gstin"], _state["name"])
    if a.json_version:
        profile["version"] = a.json_version
    if a.style:
        profile["style"] = a.style
    ps = periods(book)
    if a.list or not ps:
        print(f"Layout: {book.layout}   Client: {profile['name']} {profile['gstin']}")
        for p in ps:
            print(f"  {p['key']:<11} {p['label']}")
        return 0
    if a.period:
        key = a.period
    else:
        kind = profile["frequency"]
        key = [p for p in ps if p["kind"] == kind][-1]["key"]

    model = make_model(book, key, profile)
    res = result(model, profile)
    t = res["totals"]
    print(f"{profile['name']} {profile['gstin']} – {model['period']['label']} (fp {model['period']['fp']})")
    print(f"  Taxable value {t['returns_total']:,.2f}   Tax {t['tax']:,.2f}   Invoices {t['invoices']}   Qty {t['hsn_qty']:,.2f}")
    for c in res["checks"]:
        print(f"  {ICON[c['level']]} {c['msg']}")
    out = Path(a.output or res["filename"])
    out.write_text(json.dumps(res["json"]), encoding="utf-8")
    print(f"Wrote {out}")
    return 1 if any(c["level"] == "error" for c in res["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main())
