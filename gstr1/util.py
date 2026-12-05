"""Small helpers shared by the readers, builder and checks."""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MONTH_LABELS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

STATE_CODES = {
    "jammu and kashmir": "01", "himachal pradesh": "02", "punjab": "03", "chandigarh": "04",
    "uttarakhand": "05", "haryana": "06", "delhi": "07", "rajasthan": "08", "uttar pradesh": "09",
    "bihar": "10", "sikkim": "11", "arunachal pradesh": "12", "nagaland": "13", "manipur": "14",
    "mizoram": "15", "tripura": "16", "meghalaya": "17", "assam": "18", "west bengal": "19",
    "jharkhand": "20", "odisha": "21", "chhattisgarh": "22", "madhya pradesh": "23", "gujarat": "24",
    "dadra and nagar haveli and daman and diu": "26", "maharashtra": "27", "karnataka": "29",
    "goa": "30", "lakshadweep": "31", "kerala": "32", "tamil nadu": "33", "puducherry": "34",
    "andaman and nicobar islands": "35", "telangana": "36", "andhra pradesh": "37", "ladakh": "38",
}

GSTIN_RE = re.compile(r"\b(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b")
_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def r2(x) -> float:
    """Round half-up to 2 decimals (portal style), returning a float."""
    return float(Decimal(str(x or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def tax(txval, rate, share=1.0) -> float:
    """Tax on txval at rate % (exact decimal maths, then rounded)."""
    return r2(Decimal(str(txval or 0)) * Decimal(str(rate or 0)) * Decimal(str(share)) / 100)


def num(v) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(re.sub(r"[,\s₹]", "", str(v)))
    except ValueError:
        return 0.0


def to_date(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str):
        m = re.match(r"^\s*(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\s*$", v)
        if m:
            d, mo, y = int(m[1]), int(m[2]), int(m[3])
            y += 2000 if y < 100 else 0
            try:
                return date(y, mo, d)
            except ValueError:
                return None
    return None


def parse_month_name(name) -> tuple[int, int] | None:
    """'Nov 26' / 'April 26' / 'May-2026' / '2. May-2026' -> (year, month)."""
    m = re.match(r"^\s*(?:\d+\.\s*)?([A-Za-z]+)\.?\s*[-' ]?\s*(\d{2}|\d{4})\s*$", str(name or ""))
    if not m:
        return None
    word = m[1][:3].lower()
    if word not in MONTHS:
        return None
    y = int(m[2])
    return (y + 2000 if y < 100 else y, MONTHS.index(word) + 1)


def split_invoice(no) -> tuple[str, int | None]:
    """'NKS0924' -> ('NKS', 924); '2026-27/003' -> ('2026-27/', 3)."""
    s = str(no or "").strip()
    m = re.match(r"^(.*?)(\d+)$", s)
    return (m[1], int(m[2])) if m else (s, None)


def gstin_checksum_ok(g: str) -> bool:
    if not g or len(g) != 15:
        return False
    total = 0
    for i, ch in enumerate(g[:14]):
        if ch not in _GSTIN_CHARS:
            return False
        p = _GSTIN_CHARS.index(ch) * (2 if i % 2 else 1)
        total += p // 36 + p % 36
    return _GSTIN_CHARS[(36 - total % 36) % 36] == g[14]


def state_code(state, default=None):
    if state is None:
        return default
    s = str(state).strip()
    if re.fullmatch(r"\d{1,2}", s):
        return s.zfill(2)
    m = re.match(r"^(\d{2})\b", s)
    if m:
        return m[1]
    return STATE_CODES.get(re.sub(r"\s+", " ", s.lower().replace("&", "and")), default)


def uqc_from_uom(uom, default="OTH"):
    """'NOS-NUMBERS' -> 'NOS', 'Kgs' -> 'KGS'."""
    if not uom:
        return default
    return str(uom).split("-")[0].strip().upper() or default


def clean_num(x):
    """Floats that are whole numbers become ints so the JSON reads like the portal's."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def fy_quarter(year: int, month: int) -> tuple[int, int]:
    """Indian FY quarter: returns (fy_start_year, quarter 1..4)."""
    fy = year if month >= 4 else year - 1
    return fy, ((month - 4) % 12) // 3 + 1


def quarter_months(fy: int, q: int) -> list[tuple[int, int]]:
    out = []
    for i in range(3):
        m = 4 + (q - 1) * 3 + i
        out.append((fy + (m - 1) // 12, (m - 1) % 12 + 1))
    return out
