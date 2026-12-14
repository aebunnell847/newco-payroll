// Plain-English overview: Rhode Island 2027 withholding, checked against the
// Division of Taxation's 2027 Withholding Tax Booklet (Updated as of
// 12/11/2026): its p. 9 worked example and exemption table, and its p. 10
// percentage-method tables, which add a fourth 6.99% bracket for the 1%
// High-Income Surtax on income over $1,000,000 (section 12). The tables come
// from tools/state/generate_ri.py.

const { expect } = require("chai");
const { computeStateWithholdingCents } = require("../src/regulatory/state");
const ri = require("../src/regulatory/state/ri");

const at = (wagesCents, payPeriodsPerYear, form = null, taxYear = 2027) =>
  ri.compute({ taxYear, wagesCents, payPeriodsPerYear, form, payDate: `${taxYear}-01-08` });

const PER_YEAR = { weekly: 52, biweekly: 26, semimonthly: 24, monthly: 12, quarterly: 4, semiannual: 2, annual: 1, daily: 260 };

describe("Rhode Island 2027 (2027 Withholding Tax Booklet, 1% High-Income Surtax)", () => {
  it("p. 9 example: $2,195 weekly, 1 exemption -> $2,175.77 subject -> $61.09 + $25.97 = $87.06", () => {
    const r = at(2_195_00, 52, { exemptions: 1 });
    expect(r.lines.exemptionEachCents).to.equal(19_23);
    expect(r.lines.subjectCents).to.equal(2_175_77);
    expect(r.stateCents).to.equal(87_06);
  });

  it("reproduces every printed p. 9 exemption amount and wage cutoff ($1,000 / $300,350 a year)", () => {
    const t = ri.TABLES[2027];
    expect(t.annualExemptionCents).to.equal(1_000_00);
    expect(t.annualExemptionCutoffCents).to.equal(300_350_00);
    const e = (n) => ri.exemptionFor(t, n);
    const periods = [52, 26, 24, 12, 4, 2, 1, 260];
    expect(periods.map((n) => e(n).amountCents)).to.deep.equal([19_23, 38_46, 41_67, 83_33, 250_00, 500_00, 1_000_00, 3_85]);
    expect(periods.map((n) => e(n).cutoffCents)).to.deep.equal(
      [5_775_96, 11_551_92, 12_514_58, 25_029_17, 75_087_50, 150_175_00, 300_350_00, 1_155_19]
    );
  });

  it("exemptions are worth $0 above the cutoff, and still count at it", () => {
    expect(at(5_775_96, 52, { exemptions: 2 }).lines.exemptionEachCents).to.equal(19_23);
    expect(at(5_775_97, 52, { exemptions: 2 }).lines.exemptionEachCents).to.equal(0);
  });

  it("p. 10 annual table: $84,700 / $3,176.25 + 4.75% / $192,550 / $8,299.13 + 5.99% / $1,000,000 / $56,665.39 + 6.99%", () => {
    expect(ri.TABLES[2027].rateTables.annual).to.deep.equal([
      [0, 0, 375],
      [84_700_00, 3_176_25, 475],
      [192_550_00, 8_299_13, 599],
      [1_000_000_00, 56_665_39, 699],
    ]);
  });

  it("every period has four brackets; each base follows from the one below; edges are the annual edges / periods", () => {
    const annual = ri.TABLES[2027].rateTables.annual;
    for (const [p, rows] of Object.entries(ri.TABLES[2027].rateTables)) {
      expect(rows.map((r) => r[2]), p).to.deep.equal([375, 475, 599, 699]);
      for (let i = 1; i < rows.length; i++) {
        const [o0, b0, r0] = rows[i - 1];
        expect(Math.abs(b0 + ((rows[i][0] - o0) * r0) / 10_000 - rows[i][1]), `${p} row ${i}`).to.be.at.most(1);
        expect(Math.abs(rows[i][0] - annual[i][0] / PER_YEAR[p]), `${p} edge ${i}`).to.be.at.most(50);
      }
    }
  });

  it("p. 10 weekly row: over $19,231 -> $1,089.74 + 6.99% (surtax bracket)", () => {
    // $25,000 weekly, 0 exemptions: $1,089.74 + 6.99% x $5,769 = $1,492.99.
    expect(at(25_000_00, 52, { exemptions: 0 }).stateCents).to.equal(1_492_99);
    // At the edge the 5.99% and 6.99% rows meet: $159.61 + 5.99% x $15,528.
    expect(at(19_231_00, 52, { exemptions: 0 }).stateCents).to.equal(1_089_74);
  });

  it("annual payroll over $1M: $56,665.39 + 6.99% of the excess; 1 point above the 2026-style 5.99%", () => {
    const r = at(1_200_000_00, 1, { exemptions: 1 });
    expect(r.lines.exemptionEachCents).to.equal(0); // over the $300,350 cutoff
    expect(r.stateCents).to.equal(56_665_39 + 13_980_00);
    const without = 8_299_13 + Math.round((1_200_000_00 - 192_550_00) * 0.0599);
    expect(r.stateCents - without).to.be.closeTo(2_000_00, 1); // 1% of the $200,000 over $1M
  });

  it("no RI W-4: zero exemptions (booklet silent; flagged)", () => {
    const r = at(2_195_00, 52);
    expect(r.formBasis).to.equal("none-on-file-zero-exemptions");
    expect(r.stateCents).to.equal(at(2_195_00, 52, { exemptions: 0 }).stateCents);
  });

  it("resolves through computeStateWithholdingCents on federal income-tax wages (pre-tax 401(k) excluded)", () => {
    const r = computeStateWithholdingCents({
      state: "RI", taxYear: 2027, grossPayCents: 2_400_00, federalTaxableWagesCents: 2_195_00, payPeriodsPerYear: 52,
      form: { exemptions: 1 }, payDate: "2027-01-08",
    });
    expect(r.stateCents).to.equal(87_06);
  });

  it("2026 is unchanged ($87.57, three brackets) and 2028 still throws rather than falling back", () => {
    expect(ri.years).to.deep.equal([2025, 2026, 2027]);
    expect(at(2_195_00, 52, { exemptions: 1 }, 2026).stateCents).to.equal(87_57);
    expect(ri.TABLES[2026].rateTables.weekly).to.have.length(3);
    expect(ri.TABLES[2027].sources[0]).to.include("2026-12/2027%20Withholding%20Tax%20Booklet.pdf");
    expect(() =>
      computeStateWithholdingCents({ state: "RI", taxYear: 2028, grossPayCents: 1_000_00, payPeriodsPerYear: 52 })
    ).to.throw(/Rhode Island withholding for tax year 2028/);
  });
});
