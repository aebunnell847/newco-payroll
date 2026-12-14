// Plain-English overview: Connecticut 2027 withholding, checked against DRS's
// TPG-211 "2027 Withholding Calculation Rules" (Rev. 12/26, "Effective
// January 1, 2027"), which says the 2027 rules and tables "are unchanged from
// 2026". tools/state/generate_ct.py prints identical Tables A-E for Rev. 12/25
// and Rev. 12/26, so 2027 must compute exactly what 2026 does.

const { expect } = require("chai");
const { computeStateWithholdingCents } = require("../src/regulatory/state");
const ct = require("../src/regulatory/state/ct");

const at = (taxYear, wagesCents, payPeriodsPerYear, form = null) =>
  ct.compute({ taxYear, wagesCents, payPeriodsPerYear, form, payDate: `${taxYear}-01-09` });

describe("Connecticut 2027 (TPG-211 Rev. 12/26, unchanged from 2026)", () => {
  it("2027 resolves through computeStateWithholdingCents, on federal income-tax wages (pre-tax 401(k) excluded)", () => {
    expect(ct.years).to.deep.equal([2025, 2026, 2027]);
    const r = computeStateWithholdingCents({
      state: "CT", taxYear: 2027, grossPayCents: 1_100_00, federalTaxableWagesCents: 1_000_00, payPeriodsPerYear: 52,
      form: { code: "A" }, payDate: "2027-01-08",
    });
    expect(r.wagesCents).to.equal(1_000_00);
    expect(r.stateCents).to.equal(at(2027, 1_000_00, 52, { code: "A" }).stateCents);
    expect(r.stateCents).to.be.above(0);
  });

  it("Tables A-E and the no-CT-W4 rate are the generated 2026 figures", () => {
    expect(ct.TABLES[2027].tables).to.deep.equal(ct.TABLES[2026].tables);
    expect(ct.TABLES[2027].noCertificateRateBp).to.equal(699);
  });

  it("matches 2026 for every code, every pay frequency, across the table edges", () => {
    const wages = [0, 1_00, 150_00, 230_77, 480_00, 700_00, 1_000_00, 2_300_00, 4_000_00, 9_615_38, 20_000_00, 1_200_000_00];
    for (const code of ["A", "B", "C", "D", "E", "F"]) {
      for (const P of [52, 26, 24, 12, 1]) {
        for (const w of wages) {
          const form = { code, additionalWithholdingCents: 5_00 };
          expect(at(2027, w, P, form), `${code} ${P} ${w}`).to.deep.equal(at(2026, w, P, form));
        }
      }
    }
    expect(at(2027, 1_000_00, 52)).to.deep.equal(at(2026, 1_000_00, 52));
  });

  it("Circular CT examples (worked from wage-bracket tables) are still within 50 cents below the exact rules", () => {
    const close = (got, printed) => {
      expect(got - printed).to.be.at.least(0);
      expect(got - printed).to.be.at.most(50);
    };
    close(at(2027, 700_00, 52, { code: "F" }).stateCents, 17_65);
    close(at(2027, 1_000_00, 52, { code: "A" }).stateCents, 39_97);
    close(at(2027, 2_300_00, 26, { code: "B" }).stateCents, 78_82);
  });

  it("$52,000 annual, code A: Table B $2,110 + Table C $25, x (1 - .02)", () => {
    const r = at(2027, 52_000_00, 1, { code: "A" });
    expect(r.lines).to.include({ exemptionCents: 0, initialCents: 2_110_00, addBackCents: 25_00, recaptureCents: 0, creditPct: 2 });
    expect(r.stateCents).to.equal(Math.round(2_135_00 * 0.98));
  });

  it("no CT-W4: 6.99% flat, no exemption", () => {
    const r = at(2027, 1_000_00, 52);
    expect(r.stateCents).to.equal(69_90);
    expect(r.formBasis).to.equal("none-on-file-6.99-percent");
  });

  it("cites TPG-211 Rev. 12/26; 2026 keeps Rev. 12/25", () => {
    expect(ct.TABLES[2027].sources[0]).to.include("Rev. 12/26").and.include("tpg-211_1226.pdf");
    expect(ct.TABLES[2026].sources[0]).to.include("Rev. 12/25");
  });

  it("2028 still throws rather than falling back", () => {
    expect(() =>
      computeStateWithholdingCents({ state: "CT", taxYear: 2028, grossPayCents: 1_000_00, payPeriodsPerYear: 52 })
    ).to.throw(/Connecticut withholding for tax year 2028/);
  });
});
