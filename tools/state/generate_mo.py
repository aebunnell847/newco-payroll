"""Regenerate a Missouri tax year entry for TABLES in src/regulatory/state/mo.js.

Reads the Missouri Department of Revenue's "<year> Missouri Withholding Tax
Formula" PDF and prints, as JSON, the standard deductions and the annual
payroll period rate table in the shape mo.js uses:
{"taxYear", "standardDeductionCents": {single, marriedSpouseDoesNotWork,
headOfHousehold}, "annualRates": [[overCents, rateBasisPoints], ...]}.
The figures are never hand-typed.

On every run it checks the sheet's own shape and arithmetic:
- single, married spouse works and married filing separate share one
  deduction, and married spouse does not work is twice it;
- 8 annual brackets of equal width, rates 0% .. 4.7% ascending;
- the daily/weekly/bi-weekly/semi-monthly/monthly tables are the annual
  edges divided by 260/52/26/24/12, rounded to the dollar;
- the supplemental flat rate equals the top bracket rate;
- the worked example reproduces exactly (each full bracket's tax rounded
  to whole dollars, as the sheet prints it, then the top bracket's exact
  amount; per-period amount rounded to the nearest whole dollar).

Given Form 4282 (Employer's Tax Guide) as well, it re-derives every cell of
its "<year> MISSOURI INCOME TAX WITHHOLDING TABLE" pages (daily .. monthly;
single / head of household / married spouse does not work) from those
figures, using each row's midpoint, and fails on any mismatch. That needs
poppler's pdftotext on PATH.

    pip install pypdf==5.1.0
    curl -O "https://dor.mo.gov/forms/Withholding%20Formula_2027.pdf"
    curl -O "https://dor.mo.gov/forms/4282_2027.pdf"
    python generate_mo.py "Withholding Formula_2027.pdf" [4282_2027.pdf] > mo.json
"""
import json
import re
import subprocess
import sys
from decimal import ROUND_HALF_UP, Decimal

from pypdf import PdfReader

sys.stdout.reconfigure(encoding="utf-8")
text = "\n".join(p.extract_text() for p in PdfReader(sys.argv[1]).pages)
flat = re.sub(r"\s+", " ", text)


def cents(s):
    s = s.replace(",", "").replace(" ", "")
    whole, _, frac = s.partition(".")
    return int(whole) * 100 + int((frac + "00")[:2])


def note(msg):
    print("note: " + msg, file=sys.stderr)


title = re.search(r"(\d{4}) Missouri Withholding Tax Formula", flat)
assert title, "no title"
year = int(title.group(1))


def deduction(label):
    m = re.search(label + r"[^$]*?: \$([\d,]+)", flat)
    assert m, label
    return cents(m.group(1))


single = deduction(r"Single")
msw = deduction(r"Married and Spouse Works")
mfs = deduction(r"Married Filing Separate")
mnw = deduction(r"Married and Spouse Does Not Work")
hoh = deduction(r"Head of Household")
assert single == msw == mfs, (single, msw, mfs)
assert mnw == 2 * single, (mnw, single)
assert single < hoh < mnw, (single, hoh, mnw)

# Rates: the first "Rates" column on page 2.
rates_block = re.search(r"Rates((?:\s*\d+\.\d\d%){8})", text)
assert rates_block, "no rates column"
rates_bp = [round(Decimal(r) * 100) for r in re.findall(r"(\d+\.\d\d)%", rates_block.group(1))]
assert rates_bp == sorted(rates_bp) and rates_bp[0] == 0 and len(rates_bp) == 8, rates_bp

# Per-period tables: "Annual Payroll" plus Daily .. Monthly.
PERIODS = {"Daily": 260, "Weekly": 52, "Bi-Weekly": 26, "Semi-Monthly": 24, "Monthly": 12, "Annual": 1}
edges = {}
for name in PERIODS:
    m = re.search(
        r"(?<![-\w])" + name + r"\s+Payroll\s+\$ ?0\.00 to\s+\$ ?([\d,]+\.\d\d)((?:\s+[\d,]+\.\d\d to\s+[\d,]+\.\d\d){6})\s+([\d,]+\.\d\d) and over",
        text,
    )
    assert m, name
    tops = [cents(m.group(1))] + [cents(t) for t in re.findall(r"to\s+([\d,]+\.\d\d)", m.group(2))]
    lows = [cents(lo) for lo in re.findall(r"([\d,]+\.\d\d) to", m.group(2))] + [cents(m.group(3))]
    assert len(tops) == 7 and len(lows) == 7, (name, tops, lows)
    assert all(lo == top + 1 for lo, top in zip(lows, tops)), (name, tops, lows)
    edges[name] = [0] + tops

annual = edges["Annual"]
width = annual[1]
assert annual == [i * width for i in range(8)], annual
for name, periods in PERIODS.items():
    expect = [int((Decimal(e) / 100 / periods).quantize(Decimal(1), ROUND_HALF_UP)) * 100 for e in annual]
    assert edges[name] == expect, (name, edges[name], expect)

annual_rates = [[e, bp] for e, bp in zip(annual, rates_bp)]

supp = re.search(r"flat percentage rate of (\d+(?:\.\d+)?) percent", flat)
assert supp and round(Decimal(supp.group(1)) * 100) == rates_bp[-1], supp

# Worked example. The sheet prints the 4.5% line as "1,39200"; normalize it.
ex = flat[flat.index("Missouri Withholding Formula Example"):]
gross = cents(re.search(r"Annual Gross Taxable Income \$([\d,]+\.\d\d)", ex).group(1))
ex_ded = cents(re.search(r"Deduction \S ([\d,]+\.\d\d)", ex).group(1))
ex_taxable = cents(re.search(r"Income ([\d,]+\.\d\d)", ex).group(1))
lines = re.findall(r"\$? ?([\d,]+\.?\d\d) x (\d+\.\d)%? = \$? ?([\d,]+\.\d\d)", ex)
assert len(lines) == 7, lines
for i, (amt, _, _) in enumerate(lines):
    if "." not in amt:
        note(f"worked example line {i + 1} prints '{amt}' (missing decimal point); read as {amt[:-2]}.{amt[-2:]}")
fixed = [(cents(a if "." in a else a[:-2] + "." + a[-2:]), round(Decimal(r) * 100), cents(t)) for a, r, t in lines]
assert [f[0] for f in fixed] == [width] * 7, fixed
assert [f[1] for f in fixed] == rates_bp[:7], fixed
for amt, bp, tax in fixed:
    assert tax == round(Decimal(amt * bp) / 10_000 / 100) * 100, (amt, bp, tax)
full = sum(f[2] for f in fixed)
excess = cents(re.search(r"\$ ?([\d,]+\.\d\d) EXCESS", ex).group(1))
assert re.search(r"x 4\.70 ?%", ex), "no top-rate line"
m = re.search(r"\$ ?([\d,]+\.\d\d) \+ ([\d,]+\.\d\d)", ex)
top_tax = cents(m.group(1))
assert cents(m.group(2)) == full, (m.group(2), full)
total = cents(re.search(r"\$ ?([\d,]+\.\d\d) Annual Missouri Withholding", ex).group(1))
m = re.search(r"([\d,]+\.\d\d) \S (\d+) = \$([\d,]+\.\d\d) (\w+) Missouri Withholding", ex)
ex_periods, per_period = int(m.group(2)), cents(m.group(3))
assert ex_ded == single and gross - ex_ded == ex_taxable, (gross, ex_ded, ex_taxable)
assert excess == ex_taxable - annual[-1], (excess, ex_taxable)
assert top_tax == round(Decimal(excess * rates_bp[-1]) / 10_000), top_tax
assert total == full + top_tax, (total, full, top_tax)
assert cents(m.group(1)) == total
assert per_period == round(Decimal(total) / ex_periods / 100) * 100, per_period



def annual_tax(taxable):
    """Cents, as a Decimal: full brackets rounded to whole dollars, as in the example."""
    tax = Decimal(0)
    for i, (lo, bp) in enumerate(annual_rates):
        hi = annual_rates[i + 1][0] if i + 1 < len(annual_rates) else None
        if taxable <= lo:
            break
        top = taxable if hi is None else min(taxable, hi)
        part = Decimal(top - lo) * bp / 10_000
        tax += (part / 100).quantize(Decimal(1), ROUND_HALF_UP) * 100 if hi is not None and taxable >= hi else part
    return tax


assert annual_tax(ex_taxable).quantize(Decimal(1), ROUND_HALF_UP) == total, (annual_tax(ex_taxable), total)

guide_cells = 0
if len(sys.argv) > 2:
    raw = subprocess.run(["pdftotext", "-raw", sys.argv[2], "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    assert f"{year} MISSOURI INCOME TAX WITHHOLDING TABLE" in raw, "no wage-bracket tables for this year"
    GUIDE = {"DAILY": 260, "WEEKLY": 52, "BI-WEEKLY": 26, "SEMI-MONTHLY": 24, "MONTHLY": 12}
    deds = [single, hoh, mnw]
    periods, seen = None, set()
    for line in raw.splitlines():
        m = re.search(r"If the payroll is ([A-Z-]+):", line)
        if m:
            periods = GUIDE[m.group(1)]
            seen.add(periods)
            continue
        m = re.fullmatch(r"([\d,]+) ([\d,]+) (\d+) (\d+) (\d+)", line.strip())
        if periods is None or not m:
            continue
        lo, hi = cents(m.group(1)), cents(m.group(2))
        wage = (lo + hi) // 2
        for d, printed in zip(deds, m.group(3, 4, 5)):
            got = (annual_tax(max(0, wage * periods - d)) / periods / 100).quantize(Decimal(1), ROUND_HALF_UP)
            assert int(got) == int(printed), (periods, m.group(0), d, got)
            guide_cells += 1
    assert seen == set(GUIDE.values()), seen
    assert guide_cells > 1000, guide_cells
    note(f"Form 4282: all {guide_cells} wage-bracket cells reproduce from the formula")

print(json.dumps({
    "taxYear": year,
    "standardDeductionCents": {"single": single, "marriedSpouseDoesNotWork": mnw, "headOfHousehold": hoh},
    "annualRates": annual_rates,
    "supplementalRateBp": rates_bp[-1],
    "workedExample": {
        "filingStatus": "single",
        "annualWagesCents": gross,
        "taxableCents": ex_taxable,
        "annualTaxCents": total,
        "payPeriods": ex_periods,
        "perPeriodCents": per_period,
    },
}))
