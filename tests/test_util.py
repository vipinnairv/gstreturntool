from gstr1.util import gstin_checksum_ok, parse_month_name, r2, split_invoice, state_code, tax, uqc_from_uom
from gstr1.workbook import period_by_key, previous_period


def test_gstin_checksum():
    assert gstin_checksum_ok("24AKCPK5543Q1ZT")
    assert not gstin_checksum_ok("24AKCPK5543Q1ZA")
    assert not gstin_checksum_ok("24AKCPK5543Q1Z")


def test_rounding_is_half_up():
    assert r2(823.225) == 823.23
    assert tax(32929, 5, 0.5) == 823.23
    assert tax(167340, 5, 0.5) == 4183.5


def test_parsing():
    assert split_invoice("NKS0924") == ("NKS", 924)
    assert split_invoice("2026-27/003") == ("2026-27/", 3)
    assert parse_month_name("Nov 26") == (2026, 11)
    assert parse_month_name("April 26") == (2026, 4)
    assert parse_month_name("4. Jul-2026") == (2026, 7)
    assert state_code("Gujarat") == "24"
    assert state_code("24 – Gujarat") == "24"
    assert uqc_from_uom("NOS-NUMBERS") == "NOS"


def test_periods():
    q2 = period_by_key("FY2026-Q2")
    assert q2["fp"] == "092026" and q2["months"] == [[2026, 7], [2026, 8], [2026, 9]]
    assert previous_period(q2)["key"] == "FY2026-Q1"
    assert previous_period(period_by_key("FY2026-Q1"))["key"] == "FY2025-Q4"
    assert previous_period(period_by_key("2027-01"))["key"] == "2026-12"
    assert period_by_key("FY2026-Q4")["fp"] == "032027"
