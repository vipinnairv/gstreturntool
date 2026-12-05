"""Per-client settings. The browser keeps them in localStorage (keyed by GSTIN);
the command line takes them from defaults plus options."""
from __future__ import annotations

from .workbook import LAYOUT_MONTHLY

# HSN descriptions as the GST offline tool fills them; edit / extend in Settings.
HSN_DESC = {
    "0709": "OTHER VEGETABLES, FRESH OR CHILLED",
    "07119090": "OTHER",
    "10019910": "wheat",
    "11010000": "WHEAT OR MESLIN FLOUR",
    "11023000": "CEREAL FLOURS OTHER THAN THAT OF WHEAT OR MESLIN RICE FLOUR",
    "17049090": "OTHER",
    "19059010": "PASTRIES AND CAKES",
    "20019000": "OTHER",
    "21069099": "OTHER",
}

# The original client: its workbook carries no GSTIN, so this is the fallback.
NKS = {
    "name": "New Kerala Store", "gstin": "24AKCPK5543Q1ZT", "version": "GST3.2.2",
    "style": "classic", "frequency": "month", "prefix": "NKS", "hsn": "0709", "uqc": "KGS",
}

STYLES = {
    "classic": "Full layout (all nil rows, 12 document types, gt / cur_gt)",
    "compact": "Offline tool layout (only filled sections, csamt, doc_typ)",
}


def default_profile(layout, gstin=None, name=None):
    if layout == LAYOUT_MONTHLY:
        p = dict(NKS)
        if gstin:
            p["gstin"] = gstin
        if name:
            p["name"] = name
    else:
        p = {"name": name or "", "gstin": gstin or "", "version": "GST3.2.4", "style": "compact",
             "frequency": "quarter", "prefix": "", "hsn": "", "uqc": "NOS"}
    p["hsn_desc"] = dict(HSN_DESC)
    p["layout"] = layout
    return p
