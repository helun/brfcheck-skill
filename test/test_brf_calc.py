"""Unit and fixture parity tests for skills/brf-check/scripts/brf_calc.py."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / "skills" / "brf-check" / "scripts" / "brf_calc.py"
FIXTURES_DIR = ROOT / "test" / "fixtures"

sys.path.insert(0, str(SCRIPT_PATH.parent))
import brf_calc  # noqa: E402


SAMPLE_CASH_FLOW = {
    "operatingActivities": {
        "depreciationAdjustment": 5000,
        "otherNonCashItems": 0,
        "changesInWorkingCapital": -200,
        "totalOperatingCashFlow": -2500,
    },
    "investingActivities": {
        "acquisitionOfTangibleAssets": -1000,
        "totalInvestingCashFlow": -1000,
    },
    "financingActivities": {
        "newLoans": 5000,
        "loanRepayment": -3000,
        "totalFinancingCashFlow": 2000,
    },
    "netCashFlow": -1500,
    "openingBalance": 4000,
    "closingBalance": 2500,
}


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def make_base_report() -> dict:
    return {
        "reportYear": 2025,
        "monetaryAmountUnit": "kr",
        "organizationInfo": {
            "cooperativeName": "Brf Exempel 1",
            "organizationNumber": "769600-0001",
            "numberOfApartments": 40,
            "buildingYear": 1995,
            "areaBreakdown": {"residentialAreaSqm": 2500, "totalAreaSqm": 2600},
            "fullValueInsurance": True,
            "liabilityInsurance": True,
            "aktaForening": True,
            "groundLease": {"hasGroundlease": False},
            "accountingRuleset": "K3",
            "memberFees": {"includedInFee": ["värme", "vatten", "bredband"]},
        },
        "financialYears": [
            {
                "year": 2025,
                "incomeStatement": {
                    "operatingRevenue": {"annualMemberFees": 1_800_000, "rentIncome": 150_000},
                    "operatingExpenses": {
                        "depreciationTangibleAssets": 500_000,
                        "plannedMaintenanceCost": 180_000,
                        "totalOperatingExpenses": 1_500_000,
                    },
                    "incomeAfterFinancialItems": 230_000,
                    "netIncome": 230_000,
                },
                "balanceSheet": {
                    "assets": {"totalAssets": 100_000_000},
                    "equityLiabilities": {
                        "equity": {"retainedEarnings": 2_000_000},
                        "longTermLiabilities": {"bankLoans": 10_000_000},
                        "currentLiabilities": {"liabilitiesToCreditInstitutions": 0},
                    },
                },
            }
        ],
        "multiYearOverview": [
            {
                "year": 2025,
                "annualFeePerSqmResidentialArea": 720,
                "savingsPerSqmTotalArea": 350,
                "resultAfterFinancialItems": 230_000,
            },
            {"year": 2024, "savingsPerSqmTotalArea": 320, "resultAfterFinancialItems": 150_000},
            {"year": 2023, "savingsPerSqmTotalArea": 310, "resultAfterFinancialItems": 100_000},
        ],
        "maintenanceAndInvestments": {"hasMaintenancePlan": True, "maintenancePlanUntil": 2070},
        "thingsToConsider": [],
    }


class TestRealBrfFixtures(unittest.TestCase):
    """Verify exact parity with the original TypeScript ReportGenerator across real BRF PDFs."""

    EXPECTED = {
        "kalkonen_2023_report.json": {
            "rating": "B",
            "criteriaMet": 4,
            "debtPerSqmLivingArea": 2282,
            "savingsPerSqmLivingArea": 0,
            "operatingExpensesPerSqmLivingArea": 895,
            "annualFeePerSqmResidentialArea": 696,
            "debtToValueRatio": 0.82,
            "interestRateSensitivity": 3.28,
            "threeYearAccumulatedResult": -8605000,
        },
        "kettingen_1_2024_report.json": {
            "rating": "B",
            "criteriaMet": 3,
            "debtPerSqmLivingArea": 1999,
            "savingsPerSqmLivingArea": 21,
            "operatingExpensesPerSqmLivingArea": 829,
            "annualFeePerSqmResidentialArea": 622,
            "debtToValueRatio": 0.65,
            "interestRateSensitivity": 3,
            "threeYearAccumulatedResult": -728000,
        },
        "knallen_1_2023_report.json": {
            "rating": "C",
            "criteriaMet": 2,
            "debtPerSqmLivingArea": 8413,
            "savingsPerSqmLivingArea": 73,
            "operatingExpensesPerSqmLivingArea": 1488,
            "annualFeePerSqmResidentialArea": 722,
            "debtToValueRatio": 0.23,
            "interestRateSensitivity": 12,
        },
        "sjostadskanalen_2023_report.json": {
            "rating": "C",
            "criteriaMet": 1,
            "debtPerSqmLivingArea": 6333,
            "savingsPerSqmLivingArea": 200,
            "operatingExpensesPerSqmLivingArea": 1324,
            "annualFeePerSqmResidentialArea": 533,
            "debtToValueRatio": 0.1,
            "interestRateSensitivity": 11.03,
        },
        "vakteln_6_2023_report.json": {
            "rating": "C",
            "criteriaMet": 2,
            "debtPerSqmLivingArea": 13694,
            "savingsPerSqmLivingArea": -351,
            "operatingExpensesPerSqmLivingArea": 1492,
            "annualFeePerSqmResidentialArea": 471,
            "debtToValueRatio": 0.11,
            "interestRateSensitivity": 29.1,
        },
        "vattuormen_25_2023_report.json": {
            "rating": "B",
            "criteriaMet": 3,
            "debtPerSqmLivingArea": 1294,
            "savingsPerSqmLivingArea": 187,
            "operatingExpensesPerSqmLivingArea": 464,
            "annualFeePerSqmResidentialArea": 335,
            "debtToValueRatio": 0.56,
            "interestRateSensitivity": 3.86,
            "threeYearAccumulatedResult": 945151,
        },
    }

    def test_all_real_fixtures(self) -> None:
        for filename, expected in self.EXPECTED.items():
            with self.subTest(fixture=filename):
                result = brf_calc.rate_report(load_fixture(filename))
                self.assertEqual(result["rating"], expected["rating"])
                self.assertEqual(result["criteriaMet"], expected["criteriaMet"])
                metrics = result["metrics"]
                for key in (
                    "debtPerSqmLivingArea",
                    "savingsPerSqmLivingArea",
                    "operatingExpensesPerSqmLivingArea",
                    "annualFeePerSqmResidentialArea",
                    "debtToValueRatio",
                    "interestRateSensitivity",
                ):
                    self.assertEqual(metrics[key], expected[key], msg=f"{filename}.{key}")
                if "threeYearAccumulatedResult" in expected:
                    self.assertEqual(
                        result["financialItems"]["threeYearAccumulatedResult"],
                        expected["threeYearAccumulatedResult"],
                    )


class TestRatingTiersAndCashFlow(unittest.TestCase):
    def test_a_plus_rating_and_routine_check(self) -> None:
        report = make_base_report()
        res = brf_calc.rate_report(report)
        self.assertEqual(res["rating"], "A+")
        self.assertEqual(res["criteriaMet"], 6)
        self.assertIn("Kontrollera om huset har enstegstätad fasad", res["routineChecks"])

    def test_a_rating_when_debt_exceeds_best_tier(self) -> None:
        report = make_base_report()
        report["financialYears"][0]["balanceSheet"]["equityLiabilities"]["longTermLiabilities"]["bankLoans"] = 20_000_000
        res = brf_calc.rate_report(report)
        self.assertEqual(res["rating"], "A")

    def test_b_plus_rating(self) -> None:
        report = make_base_report()
        report["organizationInfo"]["accountingRuleset"] = "K2"
        report["maintenanceAndInvestments"]["maintenancePlanUntil"] = 2035
        res = brf_calc.rate_report(report)
        self.assertEqual(res["rating"], "B+")
        self.assertEqual(res["criteriaMet"], 4)

    def test_cash_flow_present_and_absent(self) -> None:
        report = load_fixture("kalkonen_2023_report.json")
        without_cf = brf_calc.rate_report(copy.deepcopy(report))
        self.assertNotIn("operatingCashFlowPerSqm", without_cf["metrics"])
        self.assertNotIn("liquidityReserveMonths", without_cf["metrics"])

        report["financialYears"][0]["cashFlowStatement"] = copy.deepcopy(SAMPLE_CASH_FLOW)
        with_cf = brf_calc.rate_report(report)
        self.assertEqual(with_cf["financialItems"]["operatingCashFlow"], -2_500_000)
        self.assertEqual(with_cf["metrics"]["operatingCashFlowPerSqm"], -107)
        self.assertEqual(with_cf["metrics"]["liquidFundsPerSqm"], 107)
        self.assertIsNotNone(with_cf["metrics"]["liquidityReserveMonths"])
        self.assertIsNotNone(with_cf["metrics"]["amortizationRate"])
        self.assertIsNotNone(with_cf["metrics"]["netBorrowingRate"])

    def test_zero_debt_and_zero_expenses_guards(self) -> None:
        report = load_fixture("kalkonen_2023_report.json")
        report["financialYears"][0]["cashFlowStatement"] = copy.deepcopy(SAMPLE_CASH_FLOW)
        report["financialYears"][0]["balanceSheet"]["equityLiabilities"]["currentLiabilities"][
            "liabilitiesToCreditInstitutions"
        ] = 0
        report["financialYears"][0]["incomeStatement"]["operatingExpenses"]["totalOperatingExpenses"] = 0
        res = brf_calc.rate_report(report)
        self.assertNotIn("amortizationRate", res["metrics"])
        self.assertNotIn("netBorrowingRate", res["metrics"])
        self.assertNotIn("liquidityReserveMonths", res["metrics"])
        self.assertIn("liquidFundsPerSqm", res["metrics"])


class TestNewCalculations(unittest.TestCase):
    def test_one_off_items_crosses_300_threshold_without_changing_grade(self) -> None:
        report = make_base_report()
        # (230k + 500k + 180k) / 2600 = 350 kr/m² with one-off
        # Remove +400k insurance payout -> (-170k + 500k + 180k) / 2600 = 196 kr/m² (< 300!)
        report["financialYears"][0]["incomeStatement"]["oneOffItems"] = [
            {"description": "Försäkringsersättning vattenskada", "amount": 400_000}
        ]
        res = brf_calc.rate_report(report)
        # Grade MUST remain A+ (uses reported savings 350)
        self.assertEqual(res["rating"], "A+")
        sa = res["savingsAnalysis"]
        self.assertEqual(sa["resultWithoutOneOffs"], -170_000)
        self.assertEqual(sa["calculatedWithOneOffsPerSqm"], 350)
        self.assertEqual(sa["calculatedWithoutOneOffsPerSqm"], 196)
        self.assertIs(sa["reportedAppearsAdjusted"], False)
        self.assertTrue(sa["crosses300Threshold"])
        self.assertTrue(any("under 300" in w for w in res["warnings"]))
        self.assertTrue(any("300" in f["description"] for f in res["negativeFactors"]))

    def test_one_off_items_already_adjusted_by_brf(self) -> None:
        report = make_base_report()
        report["financialYears"][0]["incomeStatement"]["oneOffItems"] = [
            {"description": "Lokalförsäljning", "amount": 400_000}
        ]
        # BRF already reported adjusted savings (196 kr/m²)
        report["multiYearOverview"][0]["savingsPerSqmTotalArea"] = 196
        res = brf_calc.rate_report(report)
        sa = res["savingsAnalysis"]
        self.assertIs(sa["reportedAppearsAdjusted"], True)
        self.assertFalse(sa["crosses300Threshold"])

    def test_one_off_negative_expense_lifts_adjusted_above_300(self) -> None:
        report = make_base_report()
        # Result -100k + 500k depr + 180k maint = 580k / 2600 = 223 kr/m²
        # One-off expense -350k -> without one-off result is +250k -> 930k / 2600 = 358 kr/m²
        report["financialYears"][0]["incomeStatement"]["incomeAfterFinancialItems"] = -100_000
        report["financialYears"][0]["incomeStatement"]["oneOffItems"] = [
            {"description": "Engångsskadestånd", "amount": -350_000}
        ]
        report["multiYearOverview"][0]["savingsPerSqmTotalArea"] = 223
        res = brf_calc.rate_report(report)
        sa = res["savingsAnalysis"]
        self.assertEqual(sa["resultWithoutOneOffs"], 250_000)
        self.assertEqual(sa["calculatedWithoutOneOffsPerSqm"], 358)
        self.assertTrue(sa["crosses300Threshold"])
        self.assertTrue(any("över 300" in w for w in res["warnings"]))

    def test_maintenance_plan_three_states_and_hypothetical_grade(self) -> None:
        # 1. Plan missing
        r_no_plan = make_base_report()
        r_no_plan["maintenanceAndInvestments"] = {"hasMaintenancePlan": False, "maintenancePlanUntil": None}
        res_no_plan = brf_calc.rate_report(r_no_plan)
        self.assertEqual(res_no_plan["maintenancePlanStatus"], "no_plan")
        self.assertEqual(res_no_plan["rating"], "B+")
        self.assertIsNone(res_no_plan["gradeIfMaintenancePlanSufficient"])
        maint_row = next(r for r in res_no_plan["criteriaTable"] if r["label"] == "Underhållsplan")
        self.assertEqual(maint_row["value"], "Plan saknas")
        self.assertFalse(maint_row["passed"])

        # 2. Plan exists, no end year -> fails, shows hypothetical A+
        r_no_end = make_base_report()
        r_no_end["maintenanceAndInvestments"] = {"hasMaintenancePlan": True, "maintenancePlanUntil": None}
        res_no_end = brf_calc.rate_report(r_no_end)
        self.assertEqual(res_no_end["maintenancePlanStatus"], "plan_exists_no_end_year")
        self.assertEqual(res_no_end["rating"], "B+")
        self.assertEqual(res_no_end["gradeIfMaintenancePlanSufficient"], "A+")
        maint_row2 = next(r for r in res_no_end["criteriaTable"] if r["label"] == "Underhållsplan")
        self.assertEqual(maint_row2["value"], "Plan finns, slutår anges inte")
        self.assertIn("A+", maint_row2["note"])

        # 3. Plan to year -> passes
        r_ok = make_base_report()
        res_ok = brf_calc.rate_report(r_ok)
        self.assertEqual(res_ok["maintenancePlanStatus"], "plan_to_year")
        self.assertEqual(res_ok["rating"], "A+")

    def test_extraordinary_amortization_and_five_year_debt(self) -> None:
        report = make_base_report()
        # Total debt = 10M. Paid 2.1M total, of which 2.0M was from selling a commercial unit -> 100k regular (1%)
        # Debt in 5 years = 9.0M -> planned annual amortization = 200k/year (2%)
        report["financialYears"][0]["cashFlowStatement"] = {
            "operatingActivities": {"totalOperatingCashFlow": 900_000},
            "investingActivities": {"totalInvestingCashFlow": 2_000_000},
            "financingActivities": {
                "newLoans": 0,
                "loanRepayment": -2_100_000,
                "extraordinaryLoanRepayment": -2_000_000,
                "extraordinaryLoanRepaymentNote": "Engångsamortering efter försäljning av lokal",
                "totalFinancingCashFlow": -2_100_000,
            },
            "netCashFlow": 800_000,
            "openingBalance": 1_000_000,
            "closingBalance": 1_800_000,
        }
        report["financialYears"][0]["debtSchedule"] = {"debtInFiveYears": 9_000_000}
        res = brf_calc.rate_report(report)
        aa = res["amortizationAnalysis"]
        self.assertTrue(aa["isLargeOneOffAmortization"])
        self.assertEqual(aa["actualAmortizationRate"], 21.0)
        self.assertEqual(aa["extraordinaryAmortization"], 2_000_000)
        self.assertEqual(aa["regularAmortization"], 100_000)
        self.assertEqual(aa["regularAmortizationRate"], 1.0)
        self.assertEqual(aa["plannedAnnualAmortization"], 200_000)
        self.assertEqual(aa["plannedAmortizationRate"], 2.0)
        self.assertEqual(aa["plannedAmortizationSource"], "debt_in_five_years")
        self.assertTrue(any("försäljning av lokal" in w for w in res["warnings"]))

    def test_annual_fee_reconciliation_warning(self) -> None:
        report = make_base_report()
        # 1_800_000 / 2500 = 720 kr/m², but report states 850 kr/m² (15.3% diff — e.g. missing broadband/IMD)
        report["multiYearOverview"][0]["annualFeePerSqmResidentialArea"] = 850
        res = brf_calc.rate_report(report)
        self.assertTrue(res["feeReconciliation"]["hasDiscrepancy"])
        self.assertTrue(any("obligatoriska tillägg" in w for w in res["warnings"]))


class TestCostCalculator(unittest.TestCase):
    def test_april_2026_mortgage_rules_and_exact_boundaries(self) -> None:
        # Exact 50.0% LTV -> 0% amortization (NOT 1%)
        at_50 = brf_calc.calculate_cost(4_000_000, 3_500, 2_000_000, 3.0)
        self.assertEqual(at_50["loanToValuePct"], 50.0)
        self.assertEqual(at_50["requiredAmortizationPct"], 0.0)
        self.assertEqual(at_50["warnings"], [])
        self.assertEqual(at_50["rulesEffectiveDate"], "2026-04-01")
        self.assertIn("prop. 2025/26:119", at_50["rulesSource"])

        # Just above 50% -> 1%
        above_50 = brf_calc.calculate_cost(4_000_000, 3_500, 1_990_000, 3.0)
        self.assertEqual(above_50["requiredAmortizationPct"], 1.0)

        # Exact 70.0% LTV -> 1% amortization (NOT 2%)
        at_70 = brf_calc.calculate_cost(4_000_000, 3_500, 1_200_000, 3.0)
        self.assertEqual(at_70["loanToValuePct"], 70.0)
        self.assertEqual(at_70["requiredAmortizationPct"], 1.0)
        self.assertEqual(at_70["warnings"], [])

        # Just above 70% -> 2%
        above_70 = brf_calc.calculate_cost(4_000_000, 3_500, 1_190_000, 3.0)
        self.assertEqual(above_70["requiredAmortizationPct"], 2.0)

        # Exact 90.0% LTV (10% down payment) -> allowed since April 1, 2026
        at_90 = brf_calc.calculate_cost(4_000_000, 3_500, 400_000, 3.0)
        self.assertEqual(at_90["loanToValuePct"], 90.0)
        self.assertEqual(at_90["requiredAmortizationPct"], 2.0)
        self.assertEqual(at_90["warnings"], [])
        self.assertEqual(at_90["maxPurchasePriceByLtvCap"], 4_000_000)

        # Above 90% LTV -> warning
        above_90 = brf_calc.calculate_cost(4_000_000, 3_500, 300_000, 3.0)
        self.assertEqual(above_90["requiredAmortizationPct"], 2.0)
        self.assertEqual(len(above_90["warnings"]), 1)
        self.assertIn("90", above_90["warnings"][0])
        self.assertIn("1 april 2026", above_90["warnings"][0])

    def test_cli_rate_and_cost_subcommands(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "rate", str(FIXTURES_DIR / "kalkonen_2023_report.json")],
            check=True,
            capture_output=True,
            text=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["rating"], "B")

        cost_proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "cost",
                "--price",
                "4000000",
                "--fee",
                "4200",
                "--cash",
                "800000",
                "--rate",
                "3.25",
                "--sensitivity",
                "12",
                "--max-monthly",
                "18000",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        cost = json.loads(cost_proc.stdout)
        self.assertEqual(cost["loan"], 3_200_000)
        self.assertEqual(cost["loanToValuePct"], 80.0)
        self.assertEqual(cost["requiredAmortizationPct"], 2.0)
        self.assertEqual(len(cost["scenarios"]), 3)
        self.assertEqual(cost["scenarios"][1]["estimatedBrfFeeIncrease"], 504)
        self.assertGreater(cost["maxPurchasePrice"], 3_000_000)


if __name__ == "__main__":
    unittest.main()
