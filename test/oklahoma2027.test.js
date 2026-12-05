// Plain-English overview: Oklahoma 2027 withholding, checked against the
// Oklahoma Tax Commission's Packet OW-2 (Revised 11-2026, "Effective Date:
// January 1, 2027"): its p. 7 worked example, its percentage tables (which
// tools/state/generate_ok.py reproduces byte-for-byte from the 2027 PDF, the
// same JSON as the 2026 packet), and its $1,000-per-allowance table.

const { expect } = require("chai");
const { computeStateWithholdingCents } = require("../src/regulatory/state");
const ok = require("../src/regulatory/state/ok");

const at = (wagesCents, payPeriodsPerYear, form = null) =>
  ok.compute({ taxYear: 2027, wagesCents, payPeriodsPerYear, form, payDate: "2027-01-15" });

// Each row's base follows from the bracket below it, within 3 cents: edges are
// printed rounded to the dollar, bases to the cent (largest gap: 2.5 cents).
const chain = (rows) => {
  for (let i = 1; i < rows.length; i++) {
    const [o0, b0, r0] = rows[i - 1];
    expect(Math.abs(b0 + ((rows[i][0] - o0) * r0) / 10_000 - rows[i][1]), `row ${i}`).to.be.at.most(3);
  }
};

describe("Oklahoma 2027 (Packet OW-2, Revised 11-2026)", () => {
  it("p. 7 example: $1,825.00 semimonthly, married, 2 allowances -> $36.67, rounded to $37.00", () => {
    const r = at(1_825_00, 24, { filingStatus: "married", allowances: 2 });
    expect(r.lines.netCents).to.equal(1_741_66); // $1,825.00 - 2 x $41.67
    expect(r.lines.taxCents).to.be.closeTo(36_67, 0.5); // $9.10 + 4.5% x $612.66
    expect(r.stateCents).to.equal(37_00);
  });

  it("annual tables: $10,100 / $11,250 / $13,550 single, $20,200 / $22,500 / $27,100 married; 0, 2.5, 3.5, 4.5%", () => {
    const t = ok.TABLES[2027].percentageTables.annual;
    expect(t.single).to.deep.equal([[0, 0, 0], [10_100_00, 0, 250], [11_250_00, 28_75, 350], [13_550_00, 109_25, 450]]);
    expect(t.married).to.deep.equal([[0, 0, 0], [20_200_00, 0, 250], [22_500_00, 57_50, 350], [27_100_00, 218_50, 450]]);
  });

  it("semi-monthly table (the example's): married over $1,129 -> $9.10 + 4.5%", () => {
    const t = ok.TABLES[2027].percentageTables.semimonthly;
    expect(t.married.at(-1)).to.deep.equal([1_129_00, 9_10, 450]);
    expect(t.single.map((r) => r[0])).to.deep.equal([0, 421_00, 469_00, 565_00]);
  });

  it("all eight periods, single and married; every base follows from the bracket below (within 3 cents)", () => {
    const t = ok.TABLES[2027].percentageTables;
    expect(Object.keys(t).sort()).to.deep.equal(["annual", "biweekly", "daily", "monthly", "quarterly", "semiannual", "semimonthly", "weekly"]);
    for (const by of Object.values(t)) {
      expect(Object.keys(by).sort()).to.deep.equal(["married", "single"]);
      for (const rows of Object.values(by)) {
        expect(rows.map((r) => r[2])).to.deep.equal([0, 250, 350, 450]);
        chain(rows);
      }
    }
  });

  it("allowance: $1,000 a year / periods ($41.67 semi-monthly, $3.85 daily)", () => {
    const a = ok.TABLES[2027].allowanceCents;
    expect(a.annual).to.equal(1_000_00);
    expect(a.semimonthly).to.equal(41_67);
    expect(a.daily).to.equal(3_85);
  });

  it("the 2027 packet's generated tables equal 2026's (generate_ok.py output is byte-identical)", () => {
    expect(ok.TABLES[2027].percentageTables).to.deep.equal(ok.TABLES[2026].percentageTables);
    expect(ok.TABLES[2027].allowanceCents).to.deep.equal(ok.TABLES[2026].allowanceCents);
  });

  it("rounds to the nearest dollar; no OK-W-4: single, no allowances; married-but-single uses the single table", () => {
    const none = at(1_825_00, 24);
    expect(none.formBasis).to.equal("none-on-file-single-zero");
    expect(none.lines.status).to.equal("single");
    expect(none.lines.netCents).to.equal(1_825_00);
    // $4.55 + 4.5% x ($1,825 - $565) = $61.25 -> $61.
    expect(none.stateCents).to.equal(61_00);
    expect(at(1_825_00, 24, { filingStatus: "marriedWithholdAtSingle", allowances: 0 }).stateCents).to.equal(61_00);
    expect(at(1_825_00, 24, { filingStatus: "married", allowances: 2, additionalWithholdingCents: 5_00 }).stateCents).to.equal(42_00);
  });

  it("cites the 2027 packet and the OAC 710:90 rule", () => {
    const s = ok.TABLES[2027].sources.join("\n");
    expect(s).to.include("WHTables-2027.pdf");
    expect(s).to.include("Revised 11-2026");
    expect(s).to.include("Chapter90-Withholding-2026.pdf");
  });

  it("dispatches 2027 through computeStateWithholdingCents; 2028 throws", () => {
    const args = { state: "OK", grossPayCents: 1_825_00, federalTaxableWagesCents: 1_825_00, payPeriodsPerYear: 24, form: { filingStatus: "married", allowances: 2 } };
    expect(computeStateWithholdingCents({ ...args, taxYear: 2027 }).stateCents).to.equal(37_00);
    expect(() => computeStateWithholdingCents({ ...args, taxYear: 2028 })).to.throw(/no sourced Oklahoma withholding for tax year 2028/);
  });
});
