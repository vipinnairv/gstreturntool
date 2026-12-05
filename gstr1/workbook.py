"""Open a workbook, work out its layout, the client and the periods it covers."""
from __future__ import annotations

import io
import re

import openpyxl

from .util import GSTIN_RE, MONTH_LABELS, fy_quarter, parse_month_name, quarter_months, to_date

LAYOUT_MONTHLY = "monthly-sheets"     # one sheet per month ("Nov 26"), Inventory, Invoice Nos ...
LAYOUT_REGISTER = "sales-register"    # single "Sales Register" sheet, HSN Master, Customer Master ...


class Grid:
    """A sheet held as a list of rows of cached values; r and c are 0-based."""

    def __init__(self, ws):
        self.title = ws.title
        self.rows = [list(r) for r in ws.iter_rows(min_row=1, min_col=1, values_only=True)]
        self.ncols = max((len(r) for r in self.rows), default=0)

    def get(self, r, c):
        if 0 <= r < len(self.rows) and 0 <= c < len(self.rows[r]):
            return self.rows[r][c]
        return None

    def __len__(self):
        return len(self.rows)

    def find_header_row(self, *labels, max_rows=30):
        """First row containing all labels (case-insensitive). Returns (row, {label: col})."""
        want = [l.lower() for l in labels]
        for r in range(min(max_rows, len(self.rows))):
            cols = {}
            for c, v in enumerate(self.rows[r]):
                if isinstance(v, str):
                    key = re.sub(r"\s+", " ", v).strip().lower()
                    cols.setdefault(key, c)
            if all(w in cols for w in want):
                return r, cols
        return None, {}


class Book:
    def __init__(self, source):
        if isinstance(source, (bytes, bytearray, memoryview)):
            source = io.BytesIO(bytes(source))
        self.wb = openpyxl.load_workbook(source, data_only=True)
        self.sheet_names = self.wb.sheetnames
        self._grids = {}

    def grid(self, name):
        if name not in self.sheet_names:
            return None
        if name not in self._grids:
            self._grids[name] = Grid(self.wb[name])
        return self._grids[name]

    def find_sheet(self, pattern):
        for n in self.sheet_names:
            if re.search(pattern, n, re.I):
                return n
        return None

    # ---------- layout ----------
    @property
    def layout(self):
        name = self.find_sheet(r"^sales register$") or self.find_sheet(r"sales register")
        if name:
            r, _ = self.grid(name).find_header_row("invoice no", "taxable value")
            if r is not None:
                return LAYOUT_REGISTER
        return LAYOUT_MONTHLY

    def month_sheets(self):
        out = {}
        for n in self.sheet_names:
            p = parse_month_name(n)
            if p:
                out[p] = n
        return dict(sorted(out.items()))

    # ---------- client ----------
    def detect_client(self):
        """Look for the business's own GSTIN ('GSTIN: ...') and name, skipping vendor/customer sheets."""
        gstin = name = None
        for n in self.sheet_names:
            if re.search(r"purchase|customer|vendor|supplier|party", n, re.I):
                continue
            g = self.grid(n)
            for row in g.rows[:80]:
                for v in row:
                    if not isinstance(v, str):
                        continue
                    if gstin is None and "gstin" in v.lower():
                        m = GSTIN_RE.search(v.upper())
                        if m:
                            gstin = m[1]
                    if name is None:
                        m = re.match(r"^\s*(.+?)\s+[—–-]+\s+FY\b", v)
                        if m:
                            name = m[1].strip()
            if gstin and name:
                break
        return gstin, name

    # ---------- periods ----------
    def months(self):
        """(year, month) pairs that have data."""
        if self.layout == LAYOUT_MONTHLY:
            return list(self.month_sheets().keys())
        from .register import register_rows
        seen = set()
        for row in register_rows(self):
            if row["date"]:
                seen.add((row["date"].year, row["date"].month))
        return sorted(seen)


def month_period(y, m):
    return {"key": f"{y}-{m:02d}", "kind": "month", "label": f"{MONTH_LABELS[m - 1]} {y}",
            "fp": f"{m:02d}{y}", "months": [[y, m]]}


def quarter_period(fy, q):
    months = quarter_months(fy, q)
    (y1, m1), (y3, m3) = months[0], months[-1]
    return {"key": f"FY{fy}-Q{q}", "kind": "quarter",
            "label": f"Q{q} {MONTH_LABELS[m1 - 1]}–{MONTH_LABELS[m3 - 1]} {y3}",
            "fp": f"{m3:02d}{y3}", "months": [list(x) for x in months]}


def periods(book):
    months = book.months()
    out = [month_period(y, m) for y, m in months]
    quarters = sorted({fy_quarter(y, m) for y, m in months})
    out += [quarter_period(fy, q) for fy, q in quarters]
    return out


def period_by_key(key):
    m = re.match(r"^(\d{4})-(\d{2})$", key)
    if m:
        return month_period(int(m[1]), int(m[2]))
    m = re.match(r"^FY(\d{4})-Q([1-4])$", key)
    if m:
        return quarter_period(int(m[1]), int(m[2]))
    raise ValueError(f"Unknown period {key!r}; use YYYY-MM or FYYYYY-Qn (e.g. 2026-11, FY2026-Q2)")


def previous_period(p):
    if p["kind"] == "month":
        y, m = p["months"][0]
        return month_period(y - (m == 1), 12 if m == 1 else m - 1)
    fy, q = fy_quarter(*p["months"][0])
    return quarter_period(fy - (q == 1), 4 if q == 1 else q - 1)


def in_period(d, p):
    d = to_date(d)
    return bool(d) and [d.year, d.month] in p["months"]
