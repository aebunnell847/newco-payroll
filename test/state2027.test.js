// Plain-English overview: 2027 state withholding, each state checked
// against its own 2027 publication's worked examples or printed tables.

const { expect } = require("chai");
const { computeStateWithholdingCents } = require("../src/regulatory/state");
const mn = require("../src/regulatory/state/mn");

const at = (m, wagesCents, payPeriodsPerYear, form = null, extra = {}) =>
  m.compute({ taxYear: 2027, wagesCents, payPeriodsPerYear, form, payDate: "2027-01-08", ...extra });

const chain = (rows, tolCents = 1) => {
  for (let i = 2; i < rows.length; i++) {
    const [o0, b0, r0] = rows[i - 1];
    expect(Math.abs(b0 + ((rows[i][0] - o0) * r0) / 10_000 - rows[i][1])).to.be.at.most(tolCents);
  }
};

// Printed rows of the 2027 booklet's wage-bracket tables (pages 16-33), from
// tools/state/generate_mn.py's "samples": [status, payroll periods, wage
// evaluated (cents; an ordinary row's midpoint, a "PERCENT OF THE EXCESS
// OVER" or "and over" row's start), printed whole-dollar amounts for 0-10
// allowances]. The generator checks all 908 printed rows; these are three
// ordinary rows from each table plus every wide row.
const MN_2027_PRINTED = [
  ["single", 360, 5400, [2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["single", 360, 9000, [4, 3, 2, 2, 1, 0, 0, 0, 0, 0, 0]],
  ["single", 360, 12600, [6, 5, 4, 4, 3, 2, 1, 0, 0, 0, 0]],
  ["single", 360, 16000, [9, 8, 7, 5, 5, 4, 3, 2, 1, 0, 0]],
  ["single", 360, 32700, [20, 19, 18, 17, 16, 15, 14, 13, 12, 11, 10]],
  ["single", 360, 59600, [41, 40, 39, 37, 36, 35, 34, 33, 31, 30, 29]],
  ["single", 52, 38500, [16, 10, 4, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["single", 52, 66500, [31, 25, 19, 14, 8, 2, 0, 0, 0, 0, 0]],
  ["single", 52, 94500, [48, 41, 34, 29, 23, 17, 12, 6, 0, 0, 0]],
  ["single", 52, 122000, [67, 60, 53, 46, 38, 32, 26, 21, 15, 9, 4]],
  ["single", 52, 226500, [138, 131, 124, 117, 109, 102, 95, 88, 81, 73, 66]],
  ["single", 52, 412600, [284, 276, 268, 259, 251, 243, 234, 226, 218, 210, 201]],
  ["single", 26, 77000, [31, 20, 9, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["single", 26, 133000, [61, 50, 39, 27, 16, 5, 0, 0, 0, 0, 0]],
  ["single", 26, 189000, [97, 82, 69, 57, 46, 35, 23, 12, 1, 0, 0]],
  ["single", 26, 244000, [134, 120, 105, 91, 77, 64, 53, 41, 30, 19, 7]],
  ["single", 26, 453000, [276, 262, 248, 233, 219, 204, 190, 176, 161, 147, 132]],
  ["single", 26, 825200, [568, 552, 535, 519, 502, 485, 469, 452, 436, 419, 402]],
  ["single", 24, 79000, [32, 19, 7, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["single", 24, 135000, [62, 49, 37, 25, 12, 0, 0, 0, 0, 0, 0]],
  ["single", 24, 191000, [96, 80, 67, 55, 42, 30, 18, 6, 0, 0, 0]],
  ["single", 24, 246000, [133, 117, 102, 86, 72, 60, 47, 35, 23, 11, 0]],
  ["single", 24, 490800, [299, 284, 268, 253, 237, 221, 206, 190, 175, 159, 144]],
  ["single", 24, 893900, [616, 598, 580, 562, 544, 526, 508, 490, 472, 454, 436]],
  ["single", 12, 136000, [51, 27, 2, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["single", 12, 248000, [111, 87, 62, 38, 13, 0, 0, 0, 0, 0, 0]],
  ["single", 12, 360000, [176, 147, 122, 98, 73, 49, 24, 0, 0, 0, 0]],
  ["single", 12, 474000, [254, 222, 191, 160, 134, 110, 85, 61, 36, 12, 0]],
  ["single", 12, 981500, [599, 567, 536, 505, 474, 443, 412, 380, 349, 318, 287]],
  ["single", 12, 1787800, [1232, 1196, 1160, 1124, 1088, 1052, 1016, 980, 944, 908, 872]],
  ["married", 360, 8200, [2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["married", 360, 11000, [4, 3, 2, 1, 0, 0, 0, 0, 0, 0, 0]],
  ["married", 360, 13800, [5, 4, 4, 3, 2, 1, 0, 0, 0, 0, 0]],
  ["married", 360, 16800, [7, 6, 5, 4, 3, 3, 2, 1, 0, 0, 0]],
  ["married", 360, 59700, [36, 35, 34, 33, 32, 31, 29, 28, 27, 26, 25]],
  ["married", 360, 101100, [68, 67, 66, 65, 63, 62, 61, 60, 59, 57, 56]],
  ["married", 52, 56500, [15, 9, 3, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["married", 52, 80500, [28, 22, 16, 11, 5, 0, 0, 0, 0, 0, 0]],
  ["married", 52, 103500, [40, 34, 29, 23, 17, 12, 6, 0, 0, 0, 0]],
  ["married", 52, 127000, [53, 47, 41, 35, 30, 24, 18, 13, 7, 1, 0]],
  ["married", 52, 413200, [247, 240, 233, 226, 218, 211, 204, 197, 190, 182, 175]],
  ["married", 52, 700000, [472, 464, 456, 447, 439, 431, 423, 414, 406, 398, 389]],
  ["married", 26, 113000, [29, 18, 7, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["married", 26, 161000, [55, 44, 32, 21, 10, 0, 0, 0, 0, 0, 0]],
  ["married", 26, 207000, [80, 68, 57, 46, 34, 23, 12, 0, 0, 0, 0]],
  ["married", 26, 254000, [105, 94, 82, 71, 60, 48, 37, 26, 14, 3, 0]],
  ["married", 26, 826300, [494, 480, 466, 451, 437, 422, 408, 394, 379, 365, 351]],
  ["married", 26, 1400000, [945, 928, 911, 895, 878, 862, 845, 828, 812, 795, 779]],
  ["married", 24, 119000, [30, 18, 5, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["married", 24, 165000, [55, 42, 30, 18, 6, 0, 0, 0, 0, 0, 0]],
  ["married", 24, 211000, [79, 67, 55, 42, 30, 18, 6, 0, 0, 0, 0]],
  ["married", 24, 256000, [103, 91, 79, 67, 54, 42, 30, 17, 5, 0, 0]],
  ["married", 24, 895200, [536, 520, 504, 489, 473, 458, 442, 426, 411, 395, 380]],
  ["married", 24, 1516600, [1023, 1005, 987, 969, 951, 933, 915, 897, 879, 861, 843]],
  ["married", 12, 230000, [56, 31, 7, 0, 0, 0, 0, 0, 0, 0, 0]],
  ["married", 12, 318000, [103, 78, 54, 29, 5, 0, 0, 0, 0, 0, 0]],
  ["married", 12, 406000, [150, 125, 101, 76, 52, 27, 3, 0, 0, 0, 0]],
  ["married", 12, 492000, [196, 171, 147, 122, 98, 73, 49, 24, 0, 0, 0]],
  ["married", 12, 1790400, [1071, 1040, 1009, 978, 946, 915, 884, 853, 822, 791, 759]],
  ["married", 12, 3033300, [2047, 2011, 1975, 1939, 1903, 1867, 1831, 1795, 1759, 1723, 1687]],
];

describe("2027: Minnesota (2027 booklet Rev. 12/26, computer formula)", () => {
  it("each chart row's 'Add' follows from the row below", () => {
    chain(mn.TABLES[2027].charts.single);
    chain(mn.TABLES[2027].charts.married);
  });
  it("$5,500 per allowance; daily payroll annualizes by 360", () => {
    expect(mn.TABLES[2027].allowanceCents).to.equal(5_500_00);
    expect(at(mn, 300_00, 260).lines.P).to.equal(360);
  });
  it("reproduces the booklet's printed wage-bracket amounts (daily single row printed under a stale '$577' header uses $596)", () => {
    for (const [status, P, wageCents, printed] of MN_2027_PRINTED) {
      // The tables round the period tax to the dollar in one step; rounding
      // the cent-rounded stateCents again could differ at $x.495-$x.5.
      const got = printed.map((_, allowances) => {
        const { lines } = at(mn, wageCents, P === 360 ? 260 : P, { filingStatus: status, allowances });
        return Math.round(lines.annualTaxCents / lines.P / 100);
      });
      expect(got, `${status} ${P} at ${wageCents}`).to.deep.equal(printed);
    }
  });
  it("$1,500 weekly, single, 1 allowance: ($78,000 - $5,500 - $39,190) x 6.8% + $1,839.87, / 52", () => {
    const expected = Math.round((1_839_87 + (72_500_00 - 39_190_00) * 0.068) / 52);
    expect(at(mn, 1_500_00, 52, { filingStatus: "single", allowances: 1 }).stateCents).to.equal(expected);
  });
  it("no W-4MN: single, zero allowances", () => {
    const r = at(mn, 1_500_00, 52);
    expect(r.formBasis).to.equal("none-on-file-single-zero");
    expect(r.stateCents).to.equal(at(mn, 1_500_00, 52, { filingStatus: "single", allowances: 0 }).stateCents);
  });
  it("wage basis carried over: pre-tax 401(k) is excluded (2027 booklet doesn't restate it; flagged)", () => {
    const r = computeStateWithholdingCents({
      state: "MN", taxYear: 2027, grossPayCents: 1_600_00, federalTaxableWagesCents: 1_500_00, payPeriodsPerYear: 52,
      form: { filingStatus: "single", allowances: 1 }, payDate: "2027-01-08",
    });
    expect(r.stateCents).to.equal(at(mn, 1_500_00, 52, { filingStatus: "single", allowances: 1 }).stateCents);
  });
  it("2026 figures are unchanged, and 2028 still throws rather than falling back", () => {
    expect(mn.years).to.deep.equal([2025, 2026, 2027]);
    expect(mn.TABLES[2026].allowanceCents).to.equal(5_300_00);
    expect(() =>
      computeStateWithholdingCents({ state: "MN", taxYear: 2028, grossPayCents: 1_000_00, payPeriodsPerYear: 52 })
    ).to.throw(/no sourced Minnesota withholding for tax year 2028/);
  });
});
