"""Regenerate Rhode Island's percentage-method figures in src/regulatory/state/ri.js.

Reads the Division of Taxation's "Rhode Island Employer's Income Tax
Withholding Tables" booklet and prints, as JSON:
  - "effective" and "tables": the "Tables for Percentage Method of
    Withholding" (Tables 1-8, all filing statuses; printed two per row) as
    {period: [[overCents, baseCents, rateBasisPoints], ...]};
  - "annualExemptionCents" / "annualExemptionCutoffCents": the "Annually"
    line of the withholding exemption table (one exemption, and the annual
    wages above which it is $0);
  - "example": the percentage-method example's wages, exemption, exemptions
    claimed and "Total to be withheld";
  - "supplementalRateBp": "The supplemental withholding rate is X%" (null
    when the booklet doesn't state it; not used by ri.js, which combines
    supplemental pay with regular pay).
Never hand-typed.

Shape checks: the rates are 3.75% / 4.75% / 5.99%, plus 6.99% from the 2027
booklet on (the 1% High-Income Surtax on taxable income over $1,000,000,
which must then be described in the booklet and start at $1,000,000 a year);
edges ascend; each row's base follows from the row below (within a cent);
and every period's edges are the annual edges / periods (within 50 cents:
most periods print edges rounded to the dollar).

    pip install pypdf==5.1.0
    curl -o ri.pdf "https://tax.ri.gov/sites/g/files/xkgbur541/files/2026-12/2027%20Withholding%20Tax%20Booklet.pdf"
    python generate_ri.py ri.pdf > ri.json

Editions run: 2025 (.../files/2024-12/2025%20Withholding%20Tax%20Booklet_0.pdf),
2026 (.../files/2025-12/2026%20Withholding%20Tax%20Booklet.pdf) and 2027 (the
URL above). The 2025 and 2026 "effective" and "tables" output is unchanged
from the three-bracket version of this script.
"""
import json
import re
import sys

from pypdf import PdfReader

sys.stdout.reconfigure(encoding="utf-8")
pages = [p.extract_text(extraction_mode="layout") for p in PdfReader(sys.argv[1]).pages]
text = "\n".join(re.sub(r"[ \t]+", " ", p) for p in pages)
flat = re.sub(r"\s+", " ", text)
page = next(p for p in pages if "TABLES FOR PERCENTAGE METHOD OF WITHHOLDING" in p)
eff = re.search(r"WAGES PAID ON OR AFTER ([A-Z]+ \d+, \d{4})", page)
assert eff, "no effective date"

PERIODS = {
    "WEEKLY": "weekly",
    "BIWEEKLY": "biweekly",
    "SEMIMONTHLY": "semimonthly",
    "MONTHLY": "monthly",
    "QUARTERLY": "quarterly",
    "SEMIANNUAL": "semiannual",
    "ANNUAL": "annual",
    "DAILY OR MISC": "daily",
}
PER_YEAR = {"weekly": 52, "biweekly": 26, "semimonthly": 24, "monthly": 12, "quarterly": 4,
            "semiannual": 2, "annual": 1, "daily": 260}
HEAD = re.compile(r"TABLE \d+ - (DAILY OR MISC|SEMIMONTHLY|SEMIANNUAL|BIWEEKLY|QUARTERLY|MONTHLY|ANNUAL|WEEKLY) PAYROLL PERIOD")
NUM = r"[\d,]+(?:\.\d\d)?"
ROW = re.compile(rf"\$?\s*({NUM})\s+(?:\$?\s*{NUM}|…+)\s+\$?\s*({NUM})\s+PLUS\s+(\d+\.\d+)%\s+\$?\s*({NUM})")


def cents(s):
    s = s.replace(",", "").replace("$", "").strip()
    whole, _, frac = s.partition(".")
    return int(whole) * 100 + int((frac + "00")[:2])


tables = {}
current = []
for line in page.splitlines():
    line = re.sub(r"[ \t]+", " ", line)
    heads = HEAD.findall(line)
    if heads:
        current = [PERIODS[h] for h in heads]
        for p in current:
            tables[p] = []
        continue
    rows = ROW.findall(line)
    if not rows or not current:
        continue
    assert len(rows) == len(current), (current, line)
    for period, (over, base, rate, excess) in zip(current, rows):
        assert cents(over) == cents(excess), (period, line)
        tables[period].append([cents(over), cents(base), round(float(rate) * 100)])

assert sorted(tables) == sorted(PERIODS.values()), sorted(tables)
surtax = any(699 in [r[2] for r in rows] for rows in tables.values())
RATES = [375, 475, 599, 699] if surtax else [375, 475, 599]
for p, rows in tables.items():
    assert [r[2] for r in rows] == RATES, (p, rows)
    assert rows[0][:2] == [0, 0], (p, rows)
    assert all(a[0] < b[0] for a, b in zip(rows, rows[1:])), (p, rows)
    for (o0, b0, r0), (o1, b1, _) in zip(rows, rows[1:]):
        assert abs(b0 + (o1 - o0) * r0 / 10_000 - b1) <= 1, (p, o1, b1)  # each base follows from below
annual = tables["annual"]
for p, rows in tables.items():
    for (o, _, _), (oa, _, _) in zip(rows, annual):
        assert abs(o - oa / PER_YEAR[p]) <= 50, (p, o, oa)  # period edge = annual edge / periods

if surtax:
    assert "HIGH-INCOME SURTAX" in flat, "6.99% bracket but no High-Income Surtax section"
    assert re.search(r"one percent \(1%\) imposed on Rhode Island taxable income over one million dollars "
                     r"\(\$1,000,000\)", flat), "surtax wording"
    assert annual[3][0] == 1_000_000_00, annual

# Withholding exemption amounts: only the "Annually" line reads cleanly in
# every edition (some other lines extract with their figures interleaved);
# the tests reproduce the per-period amounts printed on the other lines.
ann = re.search(r"^\s*Annually.*$", text, re.M).group(0)
amts = [cents(a) for a in re.findall(r"\$\s*([\d,]+\.\d\d)", ann)]
assert len(amts) == 3 and amts[2] == 0, ann
exemption, cutoff = amts[:2]
assert exemption == 1_000_00, ann

ex = re.search(
    r"paid \$([\d,]+\.\d\d).*?claiming \w+ \((\d+)\) exemption.*?Amount of one \(1\) exemption \$ ?([\d,]+\.\d\d)"
    r".*?Total to be withheld \$ ?([\d,]+\.\d\d)", flat)
assert ex, "no example"
example = {"wagesCents": cents(ex.group(1)), "exemptions": int(ex.group(2)),
           "exemptionCents": cents(ex.group(3)), "totalCents": cents(ex.group(4))}
sup = re.search(r"supplemental withholding rate is (\d+\.\d+)%", flat, re.I)

print(json.dumps({"effective": eff.group(1), "tables": tables,
                  "annualExemptionCents": exemption, "annualExemptionCutoffCents": cutoff,
                  "example": example,
                  "supplementalRateBp": round(float(sup.group(1)) * 100) if sup else None}))
