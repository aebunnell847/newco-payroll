"""Regenerate Minnesota's computer-formula figures in src/regulatory/state/mn.js.

Reads the Minnesota "Income Tax Withholding Instruction Booklet and Tax
Tables" and prints, as JSON:
  - the Computer Formula's constants (page 34): the per-allowance amount,
    the daily payroll periods, and the step-5 charts as
    [overCents, baseCents, rateBp] rows (a [0, 0, 0] row first);
  - a check of that formula against every row of the booklet's wage-bracket
    tables (pages 16-33), and a sample of the printed rows it reproduces
    (for the tests).
Never hand-typed.

    pip install pypdf==5.1.0
    curl -o mn.pdf https://www.revenue.state.mn.us/sites/default/files/2026-12/wh-inst-27.pdf
    python generate_mn.py mn.pdf > mn.json

Print defects in the booklet are normalized here and noted on stderr every
run.
"""
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal

from pypdf import PdfReader

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")


def note(msg):
    print(f"NOTE: {msg}", file=sys.stderr)


def squash(s):
    return re.sub(r"[ \t]+", " ", s)


# Some continuation table pages draw their headers and first row in a
# two-byte font whose extracted text interleaves control characters and maps
# 0-9 to U+00EC..U+00F5 and "," to "U"; map them back.
DIGITS = str.maketrans({chr(0xEC + i): str(i) for i in range(10)})
raw = [p.extract_text(extraction_mode="layout") for p in PdfReader(sys.argv[1]).pages]
raw = [re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", p).translate(DIGITS) for p in raw]
raw = [re.sub(r"(\d)U(\d{3})", r"\1,\2", p) for p in raw]
pages = [squash(p) for p in raw]
text = "\n".join(pages)

YEAR = int(re.search(r"^\s*(\d{4}) Minnesota", text).group(1))
assert re.search(rf"Start using this booklet Jan\. 1, {YEAR}", text), "edition start date"
REV = re.search(r"Rev\. (\d+/\d+)", text).group(1)


def cents(s):
    s = s.replace(",", "").replace("$", "")
    whole, _, frac = s.partition(".")
    return int(whole) * 100 + int((frac + "00")[:2])


# ---- Computer Formula (page 34) ---------------------------------------------
formula = next(p for p in pages if "Computer Formula" in p and "Chart for Step 5" in p)
m = re.search(r"supersedes any formulas before Jan\. 1, (\d{4})", formula.replace("\n", " "))
assert m, "supersedes wording"
if int(m.group(1)) != YEAR:
    note(f"page 34 still says the formula 'supersedes any formulas before Jan. 1, {m.group(1)}' "
         f"(stale from the prior edition); the cover says 'Start using this booklet Jan. 1, {YEAR}'")
allowance = cents(re.search(r"withholding allowances by \$([\d,]+)", formula).group(1))
periods = {k: int(v) for v, k in re.findall(
    r"(\d+) if you pay (by the day|by the week|every two weeks|twice a month|once a month|annually)", formula)}
assert periods == {"by the day": 360, "by the week": 52, "every two weeks": 26, "twice a month": 24,
                   "once a month": 12, "annually": 1}, periods

NUM = r"[\d,]+(?:\.\d\d)?"
CHART_ROW = re.compile(rf"^ ?({NUM}) (?:{NUM}|—) ({NUM}) (\d+\.\d\d)%(?: ({NUM}))?\s*$")
charts = {}
status = None
for line in formula.splitlines():
    s = re.search(r"If the employee is (single|married)", line)
    if s:
        status = s.group(1)
        charts[status] = [[0, 0, 0]]
        continue
    r = CHART_ROW.match(line)
    if r and status:
        over, sub, rate, add = r.groups()
        assert over == sub, line
        charts[status].append([cents(over), cents(add or "0"), round(float(rate) * 100)])
for s in ("single", "married"):
    rows = charts[s]
    assert [r[2] for r in rows] == [0, 535, 680, 785, 985], (s, rows)
    assert rows[1][1] == 0, (s, rows)
    assert all(a[0] < b[0] for a, b in zip(rows, rows[1:])), (s, rows)
    for (o0, b0, r0), (o1, b1, _) in zip(rows[1:], rows[2:]):
        assert abs(b0 + (o1 - o0) * r0 / 10_000 - b1) <= 1, (s, o1, b1)  # each "Add" follows from below


def annual_tax(step4, rows):
    row = rows[0]
    for r in rows:
        if step4 > r[0]:
            row = r
    return row[1] + max(0, step4 - row[0]) * row[2] / 10_000


def formula_dollars(wage_cents, n, status, allowances):
    step4 = wage_cents * n - allowances * allowance
    tax = annual_tax(step4, charts[status]) / n if step4 > 0 else 0
    return int((Decimal(str(tax)) / 100).quantize(Decimal(1), ROUND_HALF_UP))


# ---- Wage-bracket tables (pages 16-33) --------------------------------------
TITLE = re.compile(r"^ ?(Single|Married) employees paid (every day|once a week|every two weeks|twice a month|once a month)")
N = {"every day": 360, "once a week": 52, "every two weeks": 26, "twice a month": 24, "once a month": 12}
WNUM = r"\d{1,3}(?:,\d{3})*"
WROW = re.compile(rf"(?<![\d,])({WNUM}) +({WNUM}|and over)((?: +{WNUM}){{11}})(?![\d,])")
WIDE = re.compile(r"(\d+\.\d\d)(?:%| PERCENT) OF THE EXCESS OVER \$([\d,]+)")

table_rows = []  # (status, n, lo, hi or None, wide, [11 amounts], page)
page_rows = {}
copies = []
for i, page in enumerate(raw):
    lines = page.splitlines()
    t = next((TITLE.match(squash(l)) for l in lines[:3] if TITLE.match(squash(l))), None)
    if not t:
        continue
    status, n = t.group(1).lower(), N[t.group(2)]
    # Some pages also carry an invisible copy of the page before, drawn off
    # the page's left edge; layout extraction puts it in the left-hand
    # columns. Where a line holds two tables, the visible one is the
    # right-hand one: keep only matches from its column on.
    found = [([(m.start(), ("row", m.groups())) for m in WROW.finditer(l)],
              [(m.start(), ("wide", m.groups())) for m in WIDE.finditer(l)]) for l in lines]
    two = [(ms[0][0], ms[-1][0]) for ms, ws in found if len(ms) > 1]
    two += [(ws[0][0], ws[-1][0]) for ms, ws in found if len(ws) > 1]
    cut = (max(a for a, b in two) + min(b for a, b in two)) // 2 if two else 0
    if two:
        copies.append(i + 1)
    rows = [g for ms, ws in found for col, g in sorted(ms + ws) if col >= cut]
    page_rows[i + 1] = (status, n, rows)
    is_wide = False
    for kind, v in rows:
        if kind == "wide":
            is_wide = True
            continue
        lo, hi, amts = v
        table_rows.append((status, n, cents(lo), None if hi == "and over" else cents(hi), is_wide,
                           [cents(a) // 100 for a in amts.split()], i + 1))
        is_wide = False
if copies:
    note(f"pages {copies} also hold an invisible off-page copy of the page before; only the visible table is read")

# Normalize printed defects, noting each one.
fixed = []
for k, (status, n, lo, hi, wide, amts, pg) in enumerate(table_rows):
    if hi is not None and hi <= lo:
        nxt = table_rows[k + 1]
        assert nxt[0] == status and nxt[1] == n and nxt[2] > lo, (status, n, lo, hi)
        note(f"page {pg} ({status}, {n} periods): row printed 'at least ${lo // 100:,} but less than "
             f"${hi // 100:,}'; read as 'less than ${nxt[2] // 100:,}' (the next row's start)")
        hi = nxt[2]
    fixed.append((status, n, lo, hi, wide, amts, pg))
table_rows = fixed

for status in ("single", "married"):
    for n in N.values():
        rows = [r for r in table_rows if r[0] == status and r[1] == n]
        assert rows, (status, n)
        assert rows[0][2] == 0 and rows[-1][3] is None, (status, n, rows[0][:4], rows[-1][:4])
        assert all(a[3] == b[2] for a, b in zip(rows, rows[1:])), (status, n)  # contiguous
        assert all(r[3] is not None for r in rows[:-1]), (status, n)
        widths = [r[4] for r in rows]
        assert widths[-3:] == [True, True, True], (status, n)  # 6.80 / 7.85 / 9.85 rows

# Wide-row headers: "X% OF THE EXCESS OVER $Y" should name the row's own start.
for pg, (status, n, rows) in page_rows.items():
    for (k1, v1), (k2, v2) in zip(rows, rows[1:]):
        if k1 == "wide" and k2 == "row" and cents(v1[1]) != cents(v2[0]):
            note(f"page {pg} ({status}, {n} periods): header says 'EXCESS OVER ${v1[1]}' but the row and "
                 f"its amounts start at ${v2[0]}; the row is used (the header looks stale from the prior edition)")

# Check the formula against every printed row: ordinary rows at the bracket
# midpoint, wide ("OF THE EXCESS OVER") and "and over" rows at their start.
checked = matched = 0
mismatches = []
for status, n, lo, hi, wide, amts, pg in table_rows:
    at = lo if (wide or hi is None) else (lo + hi) // 2
    got = [formula_dollars(at, n, status, a) for a in range(11)]
    checked += 1
    if got == amts:
        matched += 1
    else:
        mismatches.append({"page": pg, "status": status, "periods": n, "atLeastCents": lo,
                           "lessThanCents": hi, "wide": wide, "printed": amts, "formula": got})

# Test sample: every table's wide rows, plus three ordinary rows spread
# through it, as [status, periods, wageCents evaluated, printed amounts 0-10].
samples = []
for status in ("single", "married"):
    for n in N.values():
        rows = [r for r in table_rows if r[0] == status and r[1] == n]
        plain = [r for r in rows if not r[4]]
        for r in [plain[len(plain) * k // 4] for k in (1, 2, 3)] + [r for r in rows if r[4]]:
            _, _, lo, hi, wide, amts, _ = r
            samples.append([status, n, lo if (wide or hi is None) else (lo + hi) // 2, amts])

note(f"formula reproduces {matched} of {checked} printed wage-bracket rows "
     f"({sum(not m['wide'] for m in mismatches)} of the {len(mismatches)} others are ordinary rows)")
for m in mismatches:
    note(f"  differs: page {m['page']} {m['status']} {m['periods']} at least ${m['atLeastCents'] // 100:,}"
         f"{' (wide row)' if m['wide'] else ''}: printed {m['printed']} formula {m['formula']}")

print(json.dumps({
    "taxYear": YEAR,
    "revision": REV,
    "allowanceCents": allowance,
    "dailyPeriods": periods["by the day"],
    "charts": charts,
    "wageBracketCheck": {"rows": checked, "matched": matched, "mismatches": mismatches},
    "samples": samples,
}))
