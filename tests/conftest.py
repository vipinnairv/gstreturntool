"""Real client workbooks and filed returns are NOT kept in the repo.
Point these environment variables at local copies to run the end-to-end tests:

  GSTR1_NKS_XLSX   GSTR1_NKS_FILED   (New Kerala Store workbook + filed Nov 2026 JSON)
  GSTR1_REG_XLSX   GSTR1_REG_FILED   (Sales Register workbook + filed Q2 (092026) JSON)
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def env_file(name):
    v = os.environ.get(name)
    if not v or not Path(v).exists():
        pytest.skip(f"set {name} to run this test")
    return Path(v)
