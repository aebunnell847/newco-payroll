// Plain-English overview: Missouri 2027 withholding, checked against the
// Department of Revenue's "2027 Missouri Withholding Tax Formula" worked
// example and its annual rate table's bracket edges.

const { expect } = require("chai");
const { computeStateWithholdingCents } = require("../src/regulatory/state");
const mo = require("../src/regulatory/state/mo");

const at = (wagesCents, payPeriodsPerYear, form = null) =>
  mo.compute({ taxYear: 2027, wagesCents, payPeriodsPerYear, form, payDate: "2027-01-15" });

describe("Missouri 2027 (Withholding Tax Formula, 12/2026)", () => {
  it("formula example: $35,000 a year, married spouse works -> $679.83 a year, $57 a month", () => {
    const year = at(35_000_00, 1, { filingStatus: "single" });
    expect(year.lines.taxableAnnualCents).to.equal(18_400_00);
    expect(year.lines.annualTaxCents).to.be.closeTo(679_83, 0.5);
    expect(at(Math.round(35_000_00 / 12), 12, { filingStatus: "single" }).stateCents).to.equal(57_00);
  });

  it("annual table: 0% to $1,392, then 2.0% .. 4.7% in $1,392 steps", () => {
    expect(mo.TABLES[2027].annualRates).to.deep.equal([
      [0, 0],
      [1_392_00, 200],
      [2_784_00, 250],
      [4_176_00, 300],
      [5_568_00, 350],
      [6_960_00, 400],
      [8_352_00, 450],
      [9_744_00, 470],
    ]);
  });

  it("bracket boundaries: $0 tax at $1,392 taxable; $273.00 at the $9,744 top edge (full brackets rounded to the dollar, as the example does); 4.7% above it", () => {
    const tax = (taxableCents) => at(16_600_00 + taxableCents, 1, { filingStatus: "single" }).lines.annualTaxCents;
    expect(tax(1_392_00)).to.equal(0);
    expect(tax(1_392_00 + 100_00)).to.equal(2_00);
    // 28 + 35 + 42 + 49 + 56 + 63 (the unrounded sum would be $271.44).
    expect(tax(9_744_00)).to.equal(273_00);
    expect(tax(9_744_00 + 100_00)).to.equal(273_00 + 4_70);
  });

  it("standard deductions: $16,600 single / married spouse works / MFS, $33,200 spouse doesn't work, $24,925 head of household", () => {
    expect(at(16_600_00, 1, { filingStatus: "single" }).lines.taxableAnnualCents).to.equal(0);
    expect(at(33_200_00, 1, { filingStatus: "marriedSpouseDoesNotWork" }).lines.taxableAnnualCents).to.equal(0);
    expect(at(24_925_00, 1, { filingStatus: "headOfHousehold" }).lines.taxableAnnualCents).to.equal(0);
    expect(at(24_925_00, 1, { filingStatus: "single" }).lines.taxableAnnualCents).to.equal(8_325_00);
  });

  it("Form 4282 wage-bracket rows: monthly $3,300-$3,330 -> $75 single, $43 head of household, $12 spouse doesn't work", () => {
    const mid = 3_315_00;
    expect(at(mid, 12, { filingStatus: "single" }).stateCents).to.equal(75_00);
    expect(at(mid, 12, { filingStatus: "headOfHousehold" }).stateCents).to.equal(43_00);
    expect(at(mid, 12, { filingStatus: "marriedSpouseDoesNotWork" }).stateCents).to.equal(12_00);
  });

  it("no MO W-4: single rate; line 2 additional and line 3 reduced withholding still apply", () => {
    const none = at(Math.round(35_000_00 / 12), 12);
    expect(none.formBasis).to.equal("none-on-file-single");
    expect(none.stateCents).to.equal(57_00);
    expect(at(Math.round(35_000_00 / 12), 12, { filingStatus: "single", additionalWithholdingCents: 10_00 }).stateCents).to.equal(67_00);
    expect(at(3_000_00, 12, { filingStatus: "single", reducedWithholdingCents: 10_00 }).stateCents).to.equal(10_00);
  });

  it("cites the 2027 formula, Form 4282 (Rev. 12-2026) and MO W-4 (Rev. 12-2026)", () => {
    const s = mo.TABLES[2027].sources.join("\n");
    expect(s).to.include("Withholding%20Formula_2027.pdf");
    expect(s).to.include("4282_2027.pdf");
    expect(s).to.include("MO W-4 (Rev. 12-2026)");
  });

  it("leaves 2026 unchanged", () => {
    expect(mo.TABLES[2026].standardDeductionCents).to.deep.equal({
      single: 16_100_00,
      marriedSpouseDoesNotWork: 32_200_00,
      headOfHousehold: 24_150_00,
    });
    expect(mo.TABLES[2026].annualRates.map((r) => r[0])).to.deep.equal([0, 1_348_00, 2_696_00, 4_044_00, 5_392_00, 6_740_00, 8_088_00, 9_436_00]);
  });

  it("dispatches 2027 through computeStateWithholdingCents; 2028 throws", () => {
    const args = { state: "MO", grossPayCents: 2_916_67, federalTaxableWagesCents: 2_916_67, payPeriodsPerYear: 12, form: { filingStatus: "single" } };
    expect(computeStateWithholdingCents({ ...args, taxYear: 2027 }).stateCents).to.equal(57_00);
    expect(() => computeStateWithholdingCents({ ...args, taxYear: 2028 })).to.throw(/no sourced Missouri withholding for tax year 2028/);
  });
});
