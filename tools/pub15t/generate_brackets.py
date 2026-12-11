"""Regenerate the Pub 15-T bracket tables in src/regulatory/federalWithholding.js.

Reads the IRS's own documents and prints the brackets as JSON
({year: {status: {standard, step2Checkbox}}}, each row
{overCents, baseCents, rateBp}), so the tables are never hand-typed.

    pip install pypdf==5.1.0
    curl -o p15t.html https://www.irs.gov/publications/p15t            # 2026 edition
    curl -o p15t-2025.pdf https://www.irs.gov/pub/irs-prior/p15t--2025.pdf
    curl -o p15t-2027.pdf https://www.irs.gov/pub/irs-pdf/p15t.pdf      # 2027 edition (Dec 2, 2026)
    python generate_brackets.py p15t.html p15t-2025.pdf p15t-2027.pdf > brackets.json

(After the IRS posts the 2028 edition, the 2027 one moves to
https://www.irs.gov/pub/irs-prior/p15t--2027.pdf.)

Compare its output with the arrays in federalWithholding.js; for a new
year, point it at that year's edition and add the year to the code.
"""
import sys, re, json
from html.parser import HTMLParser
import sys, re
from html.parser import HTMLParser
class P(HTMLParser):
    def __init__(s):
        super().__init__(); s.tables=[]; s.depth=0; s.row=None; s.cell=None; s.text=[]; s.cap=None
    def handle_starttag(s,t,a):
        if t=='table': s.depth+=1; s.tables.append([]) if s.depth==1 else None
        elif s.depth==1 and t=='tr': s.row=[]
        elif s.depth==1 and t in('td','th'): s.cell=[]
        elif t=='br' and s.cell is not None: s.cell.append(' ')
    def handle_endtag(s,t):
        if t=='table': s.depth-=1
        elif s.depth==1 and t in('td','th') and s.cell is not None: s.row.append(re.sub(r'\s+',' ',''.join(s.cell)).strip()); s.cell=None
        elif s.depth==1 and t=='tr' and s.row is not None: s.tables[-1].append(s.row); s.row=None
    def handle_data(s,d):
        if s.cell is not None: s.cell.append(d)
from pypdf import PdfReader

def cents(s):
    s = s.replace('$', '').replace(',', '').strip()
    if not s: return None
    d, _, c = s.partition('.')
    return int(d) * 100 + int((c + '00')[:2])

def pct_bp(s):
    return int(round(float(s.replace('%', '')) * 100))

def rows_to_sched(rows):
    """rows: list of 10-cell rows [A,B,C,D,E, A,B,C,D,E] -> (standard, checkbox)"""
    std, chk = [], []
    for r in rows:
        for out, cells in ((std, r[:5]), (chk, r[5:])):
            a, b, c, d, e = cells
            assert cents(a) == cents(e), (a, e)
            out.append({"overCents": cents(a), "baseCents": cents(c), "rateBp": pct_bp(d)})
    return std, chk

STATUSES = ["marriedFilingJointly", "single", "headOfHousehold"]

# ---- 2026 from the HTML edition
p = P(); p.feed(open(sys.argv[1], encoding='utf-8').read())
t = next(t for t in p.tables if any('Married Filing Jointly' in ' '.join(r) for r in t) and any('2026 Percentage Method Tables' in ' '.join(r) for r in t))
groups, cur = [], None
for r in t:
    joined = ' '.join(r)
    if r and r[0] in ('Married Filing Jointly', 'Single or Married Filing Separately', 'Head of Household'):
        cur = []; groups.append(cur); continue
    if cur is not None and len(r) == 10 and r[0].startswith('$'):
        cur.append(r)
y2026 = {}
for st, g in zip(STATUSES, groups):
    y2026[st] = dict(zip(("standard", "step2Checkbox"), rows_to_sched(g)))

# ---- PDF editions (2025, 2027)
def from_pdf(path, year):
    reader = PdfReader(path)
    texts = [pg.extract_text() or '' for pg in reader.pages]
    cover = texts[0]
    assert f'For use in {year}' in cover, f'{path} is not the {year} edition'
    if 'MUST be removed before printing' in cover:
        # The 2027 file at irs.gov/pub/irs-pdf carries the printer's proof
        # slug at the top of each page; it is page furniture, not table data.
        print(f'note: {year} PDF carries a typesetter proof slug on each page; ignored', file=sys.stderr)
    page = next(t for t in texts if f'{year} Percentage Method Tables for Automated' in t and 'Married Filing Jointly' in t)
    groups, cur = [], None
    for line in page.splitlines():
        line = line.strip()
        if line.startswith(('Married Filing Jointly', 'Single or Married Filing Separately', 'Head of Household')):
            cur = []; groups.append(cur); continue
        if cur is not None and line.startswith('$'):
            toks = line.split()
            # top bracket rows have no "But less than" cell: 8 tokens -> insert blanks
            if len(toks) == 8:
                toks = toks[:1] + [''] + toks[1:5] + [''] + toks[5:]
            assert len(toks) == 10, line
            cur.append(toks)
    assert len(groups) == 3, len(groups)
    out = {}
    for st, g in zip(STATUSES, groups):
        out[st] = dict(zip(("standard", "step2Checkbox"), rows_to_sched(g)))
    return out

y2025 = from_pdf(sys.argv[2], 2025)
y2027 = from_pdf(sys.argv[3], 2027) if len(sys.argv) > 3 else None

for y in filter(None, (y2025, y2026, y2027)):
    for st in STATUSES:
        for k in ("standard", "step2Checkbox"):
            rows = y[st][k]
            assert len(rows) == 8, (st, k, len(rows))
            assert [r["rateBp"] for r in rows] == [0, 1000, 1200, 2200, 2400, 3200, 3500, 3700], (st, k)
            assert all(a["overCents"] < b["overCents"] for a, b in zip(rows, rows[1:])), (st, k)
out = {"2025": y2025, "2026": y2026}
if y2027: out["2027"] = y2027
print(json.dumps(out))
