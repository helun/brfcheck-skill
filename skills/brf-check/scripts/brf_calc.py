#!/usr/bin/env python3
"""Deterministic BRF Check rating, KPI, and buyer mortgage calculator.

Zero external dependencies (Python 3 standard library only).

Subcommands:
  rate [path]   Read extracted annual report JSON (file or stdin) and compute
                normalized financial items, KPIs, Swedbank 6-criteria evaluation,
                A+ to C rating, one-off & savings analysis, maintenance-plan
                hypothetical grade, amortization analysis, fee reconciliation,
                assessment factors, and routine checks.
  cost          Compute Swedish buyer mortgage cost, LTV amortization requirement
                (lag om begränsning av bostadskrediter, prop. 2025/26:119,
                gäller från 1 april 2026), +1% / +2% interest rate scenarios
                (with optional BRF fee impact), and optional max purchase price.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any


MORTGAGE_RULES_EFFECTIVE_DATE = "2026-04-01"
MORTGAGE_RULES_SOURCE = (
    "Lag om begränsning av bostadskrediter (prop. 2025/26:119, bet. 2025/26:FiU36), "
    "gäller från 1 april 2026"
)


def js_round(value: float) -> int:
    """Match JavaScript Math.round() semantics (half toward +infinity)."""
    return math.floor(value + 0.5)


def round_to_decimals(value: float, decimals: int) -> float:
    factor = 10**decimals
    return js_round(value * factor) / factor


def fmt_sv_int(value: float) -> str:
    """Format an integer using Swedish space grouping (NBSP)."""
    rounded = js_round(value)
    sign = "-" if rounded < 0 else ""
    digits = f"{abs(rounded):,}".replace(",", "\u00a0")
    return f"{sign}{digits}"


def fmt_sv_num(value: float, decimals: int = 1) -> str:
    """Format a decimal number using Swedish comma decimal and NBSP grouping."""
    rounded = round_to_decimals(value, decimals)
    if float(rounded).is_integer():
        return fmt_sv_int(rounded)
    sign = "-" if rounded < 0 else ""
    whole_part, frac_part = f"{abs(rounded):.{decimals}f}".split(".")
    frac_part = frac_part.rstrip("0")
    whole_fmt = f"{int(whole_part):,}".replace(",", "\u00a0")
    return f"{sign}{whole_fmt},{frac_part}" if frac_part else f"{sign}{whole_fmt}"


def unit_multiplier(unit: str | None, fallback: str = "kr") -> int:
    resolved = (unit or fallback or "kr").strip().lower()
    return 1000 if resolved == "tkr" else 1


def resolve_total_debt(balance_sheet: dict[str, Any]) -> float:
    eq_liab = balance_sheet.get("equityLiabilities") or {}
    long_term = eq_liab.get("longTermLiabilities") or {}
    current = eq_liab.get("currentLiabilities") or {}
    bank_loans = long_term.get("bankLoans") or 0
    mortgage_loans = long_term.get("mortgageLoans") or 0
    short_loans = current.get("liabilitiesToCreditInstitutions") or 0
    return float(short_loans) + float(mortgage_loans) + float(bank_loans)


def resolve_three_year_result(
    multi_year: list[dict[str, Any]], report_unit: str
) -> float | None:
    if not multi_year or len(multi_year) < 3:
        return None
    recent_three = sorted(multi_year, key=lambda item: item.get("year", 0), reverse=True)[:3]
    total = 0.0
    for item in recent_three:
        munit = unit_multiplier(item.get("monetaryAmountUnit"), fallback=report_unit)
        total += float(item.get("resultAfterFinancialItems") or 0) * munit
    return total


def resolve_grade(
    owns_the_land: bool,
    uses_k3: bool,
    satisfies_cashflow: bool,
    satisfies_maintenance: bool,
    satisfies_basic_debt: bool,
    has_positive_3y: bool,
    satisfies_extended_debt: bool,
    satisfies_best_debt: bool,
) -> tuple[str, int]:
    a_criteria = [
        owns_the_land,
        uses_k3,
        satisfies_cashflow,
        satisfies_maintenance,
        satisfies_basic_debt,
        has_positive_3y,
    ]
    criteria_met = sum(1 for passed in a_criteria if passed)
    meets_a = criteria_met == 6
    meets_b = criteria_met >= 3

    if meets_a and satisfies_best_debt:
        return "A+", criteria_met
    if meets_a:
        return "A", criteria_met
    if meets_b and satisfies_extended_debt:
        return "B+", criteria_met
    if meets_b:
        return "B", criteria_met
    return "C", criteria_met


def mentioned_in(items: list[str], pattern: str) -> bool:
    regex = re.compile(pattern, re.IGNORECASE)
    return any(regex.search(item) for item in items)


def rate_report(report: dict[str, Any]) -> dict[str, Any]:
    report_unit = report.get("monetaryAmountUnit") or "kr"
    report_year = int(report["reportYear"])
    org = report.get("organizationInfo") or {}
    area = org.get("areaBreakdown") or {}
    residential_area = float(area.get("residentialAreaSqm") or 0)
    rental_area = float(area.get("rentalAreaSqm") or 0)
    commercial_area = float(area.get("commercialAreaSqm") or 0)
    garage_area = float(area.get("garageAreaSqm") or 0)
    total_area = float(area.get("totalAreaSqm") or 0)
    if total_area <= 0:
        total_area = residential_area + rental_area + commercial_area + garage_area

    maintenance = report.get("maintenanceAndInvestments") or {}
    findings: list[str] = list(report.get("thingsToConsider") or [])
    warnings: list[str] = []

    financial_years = sorted(
        report.get("financialYears") or [],
        key=lambda fy: fy.get("year", 0),
        reverse=True,
    )
    multi_year = sorted(
        report.get("multiYearOverview") or [],
        key=lambda row: row.get("year", 0),
        reverse=True,
    )

    total_debt = 0.0
    total_asset_value = 0.0
    member_fees = 0.0
    rent_income = 0.0
    parking_income = 0.0
    other_operating_income = 0.0
    interest_expenses = 0.0
    total_operating_expenses = 0.0
    depreciation = 0.0
    planned_maintenance_cost = 0.0
    result_after_financial: float | None = None
    retained_earnings = 0.0

    operating_cash_flow: float | None = None
    investing_cash_flow: float | None = None
    financing_cash_flow: float | None = None
    opening_liquid_funds: float | None = None
    closing_liquid_funds: float | None = None
    net_cash_flow: float | None = None
    loan_repayment: float | None = None
    new_loans: float | None = None

    one_off_items_kr: list[dict[str, Any]] = []
    extraordinary_amortization_kr: float | None = None
    extraordinary_amortization_note: str | None = None
    debt_in_five_years_kr: float | None = None
    planned_annual_amortization_explicit_kr: float | None = None

    if financial_years:
        fy = financial_years[0]
        fy_munit = unit_multiplier(fy.get("monetaryAmountUnit"), fallback=report_unit)
        income = fy.get("incomeStatement") or {}
        revenue = income.get("operatingRevenue") or {}
        expenses = income.get("operatingExpenses") or {}
        fin = income.get("financialItems") or {}
        balance = fy.get("balanceSheet") or {}

        total_debt = resolve_total_debt(balance) * fy_munit
        total_asset_value = float((balance.get("assets") or {}).get("totalAssets") or 0) * fy_munit
        member_fees = float(revenue.get("annualMemberFees") or 0) * fy_munit
        rent_income = float(revenue.get("rentIncome") or 0) * fy_munit
        parking_income = float(revenue.get("parkingIncome") or 0) * fy_munit
        other_operating_income = float(revenue.get("otherOperatingIncome") or 0) * fy_munit
        interest_expenses = abs(float(fin.get("interestExpenses") or 0)) * fy_munit
        total_operating_expenses = abs(float(expenses.get("totalOperatingExpenses") or 0)) * fy_munit
        depreciation = abs(float(expenses.get("depreciationTangibleAssets") or 0)) * fy_munit
        planned_maintenance_cost = abs(
            float(
                expenses.get("plannedMaintenanceCost")
                or income.get("plannedMaintenanceCost")
                or report.get("plannedMaintenanceCost")
                or 0
            )
        ) * fy_munit
        if income.get("incomeAfterFinancialItems") is not None:
            result_after_financial = float(income["incomeAfterFinancialItems"]) * fy_munit
        elif income.get("netIncome") is not None:
            result_after_financial = float(income["netIncome"]) * fy_munit

        retained_earnings = (
            float(((balance.get("equityLiabilities") or {}).get("equity") or {}).get("retainedEarnings") or 0)
            * fy_munit
        )

        # One-off items (accept on incomeStatement, fy, or top-level report)
        raw_one_offs = (
            income.get("oneOffItems")
            or fy.get("oneOffItems")
            or report.get("oneOffItems")
            or []
        )
        for item in raw_one_offs:
            if not isinstance(item, dict):
                continue
            item_munit = unit_multiplier(item.get("monetaryAmountUnit"), fallback=fy.get("monetaryAmountUnit") or report_unit)
            amt_kr = float(item.get("amount") or 0) * item_munit
            one_off_items_kr.append(
                {
                    "description": str(item.get("description") or "Engångspost"),
                    "amountKr": js_round(amt_kr),
                }
            )

        total_rev = member_fees + rent_income + parking_income + other_operating_income
        if not one_off_items_kr and total_rev > 0 and (other_operating_income / total_rev) > 0.10:
            warnings.append(
                "Övriga rörelseintäkter utgör över 10 % av de totala intäkterna, kontrollera om engångsposter "
                "(t.ex. försäkringsersättning eller försäljning) ingår och bör läggas in i oneOffItems."
            )

        cash_flow = fy.get("cashFlowStatement")
        if cash_flow:
            cf_munit = unit_multiplier(
                cash_flow.get("monetaryAmountUnit") or fy.get("monetaryAmountUnit"),
                fallback=report_unit,
            )
            op = cash_flow.get("operatingActivities") or {}
            inv = cash_flow.get("investingActivities") or {}
            fin_cf = cash_flow.get("financingActivities") or {}
            operating_cash_flow = float(op.get("totalOperatingCashFlow") or 0) * cf_munit
            if inv.get("totalInvestingCashFlow") is not None:
                investing_cash_flow = float(inv["totalInvestingCashFlow"]) * cf_munit
            if fin_cf.get("totalFinancingCashFlow") is not None:
                financing_cash_flow = float(fin_cf["totalFinancingCashFlow"]) * cf_munit
            if cash_flow.get("openingBalance") is not None:
                opening_liquid_funds = float(cash_flow["openingBalance"]) * cf_munit
            closing_liquid_funds = float(cash_flow.get("closingBalance") or 0) * cf_munit
            if cash_flow.get("netCashFlow") is not None:
                net_cash_flow = float(cash_flow["netCashFlow"]) * cf_munit
            loan_repayment = float(fin_cf.get("loanRepayment") or 0) * cf_munit
            new_loans = float(fin_cf.get("newLoans") or 0) * cf_munit

            if fin_cf.get("extraordinaryLoanRepayment") is not None:
                extraordinary_amortization_kr = abs(float(fin_cf["extraordinaryLoanRepayment"])) * cf_munit
            if fin_cf.get("extraordinaryLoanRepaymentNote"):
                extraordinary_amortization_note = str(fin_cf["extraordinaryLoanRepaymentNote"])

            if (
                cash_flow.get("netCashFlow") is not None
                and cash_flow.get("openingBalance") is not None
                and cash_flow.get("closingBalance") is not None
            ):
                expected_net = float(cash_flow["closingBalance"]) - float(cash_flow["openingBalance"])
                actual_net = float(cash_flow["netCashFlow"])
                if abs(expected_net - actual_net) > 2:
                    warnings.append(
                        f"Kassaflödesavstämning avviker: årets kassaflöde ({actual_net}) != "
                        f"utgående ({cash_flow['closingBalance']}) - ingående ({cash_flow['openingBalance']})."
                    )

        debt_schedule = fy.get("debtSchedule") or report.get("debtSchedule") or {}
        if debt_schedule:
            ds_munit = unit_multiplier(
                debt_schedule.get("monetaryAmountUnit") or fy.get("monetaryAmountUnit"),
                fallback=report_unit,
            )
            if debt_schedule.get("debtInFiveYears") is not None:
                debt_in_five_years_kr = float(debt_schedule["debtInFiveYears"]) * ds_munit
            if debt_schedule.get("plannedAnnualAmortization") is not None:
                planned_annual_amortization_explicit_kr = abs(float(debt_schedule["plannedAnnualAmortization"])) * ds_munit
            if extraordinary_amortization_kr is None and debt_schedule.get("extraordinaryAmortization") is not None:
                extraordinary_amortization_kr = abs(float(debt_schedule["extraordinaryAmortization"])) * ds_munit
            if not extraordinary_amortization_note and debt_schedule.get("extraordinaryAmortizationNote"):
                extraordinary_amortization_note = str(debt_schedule["extraordinaryAmortizationNote"])

    savings = 0.0
    annual_fee_per_sqm_reported = 0.0
    annual_fee_ratio = 0.0
    interest_rate_sensitivity_reported = 0.0
    energy_cost_per_sqm = 0.0
    debt_per_sqm_reported = 0.0

    if multi_year:
        latest = multi_year[0]
        savings = float(latest.get("savingsPerSqmTotalArea") or 0)
        annual_fee_per_sqm_reported = float(latest.get("annualFeePerSqmResidentialArea") or 0)
        annual_fee_ratio = float(latest.get("annualFeeRatioOfTotalIncome") or 0)
        interest_rate_sensitivity_reported = float(latest.get("interestRateSensitivity") or 0)
        energy_cost_per_sqm = float(latest.get("energyCostPerSqmTotalArea") or 0)
        debt_per_sqm_reported = float(
            latest.get("debtPerSqmResidentialArea")
            or latest.get("debtPerSqmResidentalArea")
            or 0
        )

    three_year_result = resolve_three_year_result(multi_year, report_unit)

    if residential_area <= 0:
        warnings.append("Bostadsrättsyta (residentialAreaSqm) saknas eller är 0, nyckeltal per m² kunde inte beräknas.")

    debt_per_sqm = (
        debt_per_sqm_reported
        if debt_per_sqm_reported > 0
        else (js_round(total_debt / residential_area) if residential_area > 0 else 0)
    )
    operating_expenses_per_sqm = (
        js_round(total_operating_expenses / residential_area) if residential_area > 0 else 0
    )
    annual_fee_per_sqm_calculated = (
        js_round(member_fees / residential_area)
        if residential_area > 0 and member_fees > 0
        else None
    )
    annual_fee_per_sqm = (
        annual_fee_per_sqm_calculated
        if annual_fee_per_sqm_calculated is not None
        else js_round(annual_fee_per_sqm_reported)
    )

    # 2e) Reconcile calculated annual fee/sqm vs reported annual fee/sqm
    fee_reconciliation: dict[str, Any] = {
        "calculatedPerSqm": annual_fee_per_sqm_calculated,
        "reportedPerSqm": js_round(annual_fee_per_sqm_reported) if annual_fee_per_sqm_reported > 0 else None,
        "discrepancyPct": None,
        "hasDiscrepancy": False,
    }
    if annual_fee_per_sqm_calculated is not None and annual_fee_per_sqm_reported > 0:
        diff_kr = abs(annual_fee_per_sqm_calculated - annual_fee_per_sqm_reported)
        diff_pct = round_to_decimals(diff_kr / annual_fee_per_sqm_reported * 100.0, 1)
        fee_reconciliation["discrepancyPct"] = diff_pct
        if diff_pct > 5.0 and diff_kr >= 25:
            fee_reconciliation["hasDiscrepancy"] = True
            warnings.append(
                f"Beräknad årsavgift ({fmt_sv_int(annual_fee_per_sqm_calculated)}\u00a0kr/m²) avviker med "
                f"{fmt_sv_num(diff_pct, 1)}\u00a0% från rapportens angivna årsavgift "
                f"({fmt_sv_int(annual_fee_per_sqm_reported)}\u00a0kr/m²). Kontrollera att annualMemberFees "
                f"inkluderar alla obligatoriska tillägg (t.ex. bredband, el, vatten och värme)."
            )

    debt_to_value_ratio = (
        round_to_decimals(total_debt / total_asset_value, 2) if total_asset_value > 0 else 0.0
    )
    calculated_sensitivity = (
        round_to_decimals(total_debt / member_fees, 2) if total_debt > 0 and member_fees > 0 else 0.0
    )
    interest_rate_sensitivity = (
        interest_rate_sensitivity_reported
        if interest_rate_sensitivity_reported > 0
        else calculated_sensitivity
    )

    metrics: dict[str, Any] = {
        "debtPerSqmLivingArea": debt_per_sqm,
        "savingsPerSqmLivingArea": savings,
        "operatingExpensesPerSqmLivingArea": operating_expenses_per_sqm,
        "annualFeePerSqmResidentialArea": annual_fee_per_sqm,
        "debtToValueRatio": debt_to_value_ratio,
        "annualFeesRatioOfTotalIncome": annual_fee_ratio,
        "interestRateSensitivity": interest_rate_sensitivity,
        "hasRentIncome": rent_income > 0,
        "energyCostPerSqm": energy_cost_per_sqm,
    }

    if operating_cash_flow is not None and residential_area > 0:
        metrics["operatingCashFlowPerSqm"] = js_round(operating_cash_flow / residential_area)
    if closing_liquid_funds is not None:
        if residential_area > 0:
            metrics["liquidFundsPerSqm"] = js_round(closing_liquid_funds / residential_area)
        if total_operating_expenses > 0:
            metrics["liquidityReserveMonths"] = round_to_decimals(
                closing_liquid_funds / (total_operating_expenses / 12.0), 1
            )
    if loan_repayment is not None and total_debt > 0:
        metrics["amortizationRate"] = round_to_decimals(abs(loan_repayment) / total_debt * 100.0, 2)
    if new_loans is not None and loan_repayment is not None and total_debt > 0:
        metrics["netBorrowingRate"] = round_to_decimals(
            (new_loans - abs(loan_repayment)) / total_debt * 100.0, 2
        )

    # 2a) One-off items & savings/m² calculation: (result + depreciation + planned maintenance) / totalAreaSqm
    one_off_total_kr = sum(item["amountKr"] for item in one_off_items_kr)
    result_without_one_offs: float | None = (
        (result_after_financial - one_off_total_kr) if result_after_financial is not None else None
    )
    savings_calc_with_one_offs: int | None = None
    savings_calc_without_one_offs: int | None = None
    if result_after_financial is not None and total_area > 0:
        savings_calc_with_one_offs = js_round(
            (result_after_financial + depreciation + planned_maintenance_cost) / total_area
        )
        savings_calc_without_one_offs = js_round(
            (result_without_one_offs + depreciation + planned_maintenance_cost) / total_area
        )

    reported_appears_adjusted: bool | None = None
    savings_adjustment_note: str | None = None
    crosses_300_threshold = False

    if one_off_items_kr and one_off_total_kr != 0 and savings_calc_without_one_offs is not None and savings_calc_with_one_offs is not None:
        diff_without = abs(savings - savings_calc_without_one_offs)
        diff_with = abs(savings - savings_calc_with_one_offs)
        gap = abs(savings_calc_with_one_offs - savings_calc_without_one_offs)

        if gap >= 5 and diff_without <= 25 and diff_without < diff_with:
            reported_appears_adjusted = True
            savings_adjustment_note = (
                f"Angivet sparande ({fmt_sv_int(savings)}\u00a0kr/m²) ligger nära det beräknade värdet utan "
                f"engångsposter ({fmt_sv_int(savings_calc_without_one_offs)}\u00a0kr/m²) och ser redan ut att vara justerat."
            )
        elif gap >= 5 and diff_with <= 25 and diff_with < diff_without:
            reported_appears_adjusted = False
            savings_adjustment_note = (
                f"Angivet sparande ({fmt_sv_int(savings)}\u00a0kr/m²) ser ut att inkludera engångsposter. "
                f"Utan engångsposter blir sparandet {fmt_sv_int(savings_calc_without_one_offs)}\u00a0kr/m²."
            )
        else:
            reported_appears_adjusted = None
            savings_adjustment_note = (
                f"Beräknat sparande är {fmt_sv_int(savings_calc_with_one_offs)}\u00a0kr/m² med engångsposter "
                f"och {fmt_sv_int(savings_calc_without_one_offs)}\u00a0kr/m² utan engångsposter "
                f"(rapporten anger {fmt_sv_int(savings)}\u00a0kr/m²)."
            )

        crosses_300_threshold = (savings >= 300) != (savings_calc_without_one_offs >= 300)
        if crosses_300_threshold:
            if savings >= 300 and savings_calc_without_one_offs < 300:
                warnings.append(
                    f"Sparandet hamnar under 300\u00a0kr/m² utan engångsposter "
                    f"({fmt_sv_int(savings_calc_without_one_offs)}\u00a0kr/m² jämfört med angivna "
                    f"{fmt_sv_int(savings)}\u00a0kr/m²). Betyget bygger på angivet värde, men det underliggande sparandet är svagare."
                )
            else:
                warnings.append(
                    f"Utan engångsposter hamnar sparandet över 300\u00a0kr/m² "
                    f"({fmt_sv_int(savings_calc_without_one_offs)}\u00a0kr/m² jämfört med angivna "
                    f"{fmt_sv_int(savings)}\u00a0kr/m²). Betyget bygger fortsatt på rapportens angivna värde."
                )
        else:
            warnings.append(savings_adjustment_note)

        metrics["savingsPerSqmWithoutOneOffs"] = savings_calc_without_one_offs
        metrics["savingsPerSqmWithOneOffs"] = savings_calc_with_one_offs

    savings_analysis: dict[str, Any] = {
        "reportedPerSqm": savings,
        "calculatedWithOneOffsPerSqm": savings_calc_with_one_offs,
        "calculatedWithoutOneOffsPerSqm": savings_calc_without_one_offs,
        "resultWithOneOffs": js_round(result_after_financial) if result_after_financial is not None else None,
        "resultWithoutOneOffs": js_round(result_without_one_offs) if result_without_one_offs is not None else None,
        "depreciation": js_round(depreciation),
        "plannedMaintenanceCost": js_round(planned_maintenance_cost),
        "totalAreaSqm": total_area,
        "oneOffTotal": js_round(one_off_total_kr),
        "oneOffItems": one_off_items_kr,
        "reportedAppearsAdjusted": reported_appears_adjusted,
        "crosses300Threshold": crosses_300_threshold,
        "assessmentNote": savings_adjustment_note,
    }

    # 2c) Amortization analysis: large one-off amortizations + planned annual amortization from 5-year debt
    planned_annual_amortization_kr: float | None = planned_annual_amortization_explicit_kr
    planned_amortization_source: str | None = "explicit" if planned_annual_amortization_explicit_kr is not None else None
    if planned_annual_amortization_kr is None and debt_in_five_years_kr is not None and total_debt > 0:
        if 0 <= debt_in_five_years_kr <= total_debt:
            planned_annual_amortization_kr = (total_debt - debt_in_five_years_kr) / 5.0
            planned_amortization_source = "debt_in_five_years"

    planned_amortization_rate: float | None = (
        round_to_decimals(planned_annual_amortization_kr / total_debt * 100.0, 2)
        if planned_annual_amortization_kr is not None and total_debt > 0
        else None
    )
    if planned_annual_amortization_kr is not None:
        metrics["plannedAnnualAmortization"] = js_round(planned_annual_amortization_kr)
    if planned_amortization_rate is not None:
        metrics["plannedAmortizationRate"] = planned_amortization_rate

    actual_amort_abs = abs(loan_repayment) if loan_repayment is not None else None
    actual_amort_rate = metrics.get("amortizationRate")
    is_large_one_off_amort = False
    regular_amort_kr: float | None = None
    regular_amort_rate: float | None = None
    amortization_note: str | None = None

    if extraordinary_amortization_kr is not None and extraordinary_amortization_kr > 0:
        is_large_one_off_amort = True
        if actual_amort_abs is not None:
            regular_amort_kr = max(actual_amort_abs - extraordinary_amortization_kr, 0.0)
            if total_debt > 0:
                regular_amort_rate = round_to_decimals(regular_amort_kr / total_debt * 100.0, 2)
        reason = extraordinary_amortization_note or "Engångsamortering"
        amortization_note = (
            f"{reason} ({fmt_sv_int(extraordinary_amortization_kr)}\u00a0kr) höjer årets amorteringstakt "
            f"och speglar inte den löpande amorteringen."
        )
        warnings.append(amortization_note)
    elif actual_amort_rate is not None and actual_amort_rate > 10.0:
        is_large_one_off_amort = True
        amortization_note = (
            f"Årets amorteringstakt ({fmt_sv_num(actual_amort_rate, 2)}\u00a0%) är ovanligt hög och tyder på "
            f"en stor engångsamortering (t.ex. efter försäljning av lokal eller hyresrätt)."
        )
        warnings.append(amortization_note)

    amortization_analysis: dict[str, Any] = {
        "actualLoanRepayment": js_round(actual_amort_abs) if actual_amort_abs is not None else None,
        "actualAmortizationRate": actual_amort_rate,
        "isLargeOneOffAmortization": is_large_one_off_amort,
        "extraordinaryAmortization": js_round(extraordinary_amortization_kr) if extraordinary_amortization_kr is not None else None,
        "extraordinaryAmortizationNote": extraordinary_amortization_note,
        "regularAmortization": js_round(regular_amort_kr) if regular_amort_kr is not None else None,
        "regularAmortizationRate": regular_amort_rate,
        "debtInFiveYears": js_round(debt_in_five_years_kr) if debt_in_five_years_kr is not None else None,
        "plannedAnnualAmortization": js_round(planned_annual_amortization_kr) if planned_annual_amortization_kr is not None else None,
        "plannedAmortizationRate": planned_amortization_rate,
        "plannedAmortizationSource": planned_amortization_source,
        "note": amortization_note,
    }

    # Evaluate Swedbank & Sparbankerna criteria (rules unchanged!)
    ground_lease = org.get("groundLease") or {}
    owns_the_land = not bool(ground_lease.get("hasGroundlease", False))
    uses_k3 = str(org.get("accountingRuleset") or "").strip().upper() == "K3"
    satisfies_cashflow = savings >= 300

    # 2b) 3-state maintenance plan handling
    maintenance_until = maintenance.get("maintenancePlanUntil")
    has_maintenance_plan_flag = maintenance.get("hasMaintenancePlan")
    maintenance_cutoff = report_year + 40
    if maintenance_until is not None:
        maintenance_status = "plan_to_year"
        satisfies_maintenance = int(maintenance_until) >= maintenance_cutoff
        maintenance_value = f"Till {int(maintenance_until)}"
    elif has_maintenance_plan_flag is True:
        maintenance_status = "plan_exists_no_end_year"
        satisfies_maintenance = False
        maintenance_value = "Plan finns, slutår anges inte"
    else:
        maintenance_status = "no_plan"
        satisfies_maintenance = False
        maintenance_value = "Plan saknas"

    satisfies_basic_debt = debt_per_sqm <= 10_000
    satisfies_extended_debt = (
        satisfies_basic_debt and savings >= 250 and debt_to_value_ratio <= 0.25
    )
    satisfies_best_debt = (
        debt_per_sqm <= 6_000 and debt_to_value_ratio <= 0.20 and retained_earnings >= 0
    )
    has_positive_3y = (three_year_result or 0) > 0

    criterias = {
        "ownsTheLand": owns_the_land,
        "usesK3Ruleset": uses_k3,
        "satisfiesCashflowCriteria": satisfies_cashflow,
        "satisfiesMaintenancePlanCriteria": satisfies_maintenance,
        "satisfiesBasicDebtCriteria": satisfies_basic_debt,
        "satisfiesExtendedDebtCriteria": satisfies_extended_debt,
        "satisfiesBestDebtCriteria": satisfies_best_debt,
        "hasPositive3YearAccumulatedResult": has_positive_3y,
    }

    rating, criteria_met = resolve_grade(
        owns_the_land,
        uses_k3,
        satisfies_cashflow,
        satisfies_maintenance,
        satisfies_basic_debt,
        has_positive_3y,
        satisfies_extended_debt,
        satisfies_best_debt,
    )

    grade_if_maintenance_plan_sufficient: str | None = None
    maintenance_note: str | None = None
    if maintenance_status == "plan_exists_no_end_year":
        hypothetical_grade, _ = resolve_grade(
            owns_the_land,
            uses_k3,
            satisfies_cashflow,
            True,
            satisfies_basic_debt,
            has_positive_3y,
            satisfies_extended_debt,
            satisfies_best_debt,
        )
        grade_if_maintenance_plan_sufficient = hypothetical_grade
        if hypothetical_grade != rating:
            maintenance_note = (
                f"Om planen sträcker sig till minst {maintenance_cutoff} höjs betyget till {hypothetical_grade}."
            )
        else:
            maintenance_note = (
                f"Även om planen sträcker sig till minst {maintenance_cutoff} ligger betyget kvar på {hypothetical_grade}."
            )

    savings_criterion_note: str | None = None
    if one_off_items_kr and one_off_total_kr != 0 and savings_calc_without_one_offs is not None:
        savings_criterion_note = f"Utan engångsposter: {fmt_sv_int(savings_calc_without_one_offs)}\u00a0kr/m²"
        if reported_appears_adjusted is True:
            savings_criterion_note += " (angivet värde ser redan justerat ut)"
        elif crosses_300_threshold:
            savings_criterion_note += " (på andra sidan 300-gränsen)"

    criteria_table = [
        {
            "key": "ownsTheLand",
            "label": "Friköpt mark",
            "passed": owns_the_land,
            "value": "Friköpt" if owns_the_land else "Tomträtt",
            "requirement": "Ingen tomträtt",
        },
        {
            "key": "usesK3Ruleset",
            "label": "Redovisning enligt K3",
            "passed": uses_k3,
            "value": org.get("accountingRuleset") or "Uppgift saknas",
            "requirement": "K3",
        },
        {
            "key": "satisfiesCashflowCriteria",
            "label": "Sparande",
            "passed": satisfies_cashflow,
            "value": f"{fmt_sv_num(savings, 0)}\u00a0kr/m²",
            "requirement": "Minst 300\u00a0kr/m²",
            **({"note": savings_criterion_note} if savings_criterion_note else {}),
        },
        {
            "key": "satisfiesMaintenancePlanCriteria",
            "label": "Underhållsplan",
            "passed": satisfies_maintenance,
            "value": maintenance_value,
            "requirement": f"Minst till {maintenance_cutoff}",
            "statusKind": maintenance_status,
            **({"note": maintenance_note} if maintenance_note else {}),
        },
        {
            "key": "satisfiesBasicDebtCriteria",
            "label": "Belåning",
            "passed": satisfies_basic_debt,
            "value": f"{fmt_sv_int(debt_per_sqm)}\u00a0kr/m²",
            "requirement": "Högst 10\u00a0000\u00a0kr/m²",
        },
        {
            "key": "hasPositive3YearAccumulatedResult",
            "label": "Resultat senaste tre åren",
            "passed": has_positive_3y,
            "value": (
                "Uppgift saknas"
                if three_year_result is None
                else f"{fmt_sv_int(three_year_result)}\u00a0kr"
            ),
            "requirement": "Positivt",
        },
    ]

    # Assessment factors & routine checks
    positive_factors: list[dict[str, str]] = []
    negative_factors: list[dict[str, str]] = []
    routine_checks: list[str] = []
    highlight_metrics: list[str] = []

    building_year = int(org.get("buildingYear") or 0)
    if 1989 < building_year < 2010 and not mentioned_in(findings, r"enstegs"):
        routine_checks.append("Kontrollera om huset har enstegstätad fasad")
    if 1928 < building_year < 1978 and not mentioned_in(findings, r"radon"):
        routine_checks.append("Kontrollera husets radonmätning")
    if (
        not org.get("liabilityInsurance") or not org.get("fullValueInsurance")
    ) and not mentioned_in(findings, r"försäkr"):
        routine_checks.append("Kontrollera föreningens försäkringsskydd")
    if not owns_the_land and not mentioned_in(findings, r"tomträtt"):
        reneg_year = ground_lease.get("groundleaseRenegotiationYear")
        if reneg_year:
            routine_checks.append(
                f"Tomträttsavgälden omförhandlas {reneg_year}, kontrollera hur mycket avgiften kan påverkas"
            )
        else:
            routine_checks.append("Tomträtt: kontrollera när tomträttsavgälden omförhandlas nästa gång")
    if org.get("aktaForening") is False and not mentioned_in(findings, r"oäkta"):
        routine_checks.append(
            "Oäkta förening: kontrollera skattekonsekvenser (25 % skatt på vinst utan uppskov och eventuell förmånsbeskattning)"
        )

    if not satisfies_basic_debt:
        highlight_metrics.append("debtPerSqmLivingArea")
    elif satisfies_best_debt:
        if debt_per_sqm == 0:
            positive_factors.append({"description": "Skuldfri förening", "value": ""})
        else:
            positive_factors.append(
                {"description": "Mycket stabil ekonomisk situation", "value": f"{fmt_sv_int(debt_per_sqm)}\u00a0kr/m²"}
            )
    elif satisfies_extended_debt:
        positive_factors.append(
            {"description": "Stabil ekonomisk situation", "value": f"{fmt_sv_int(debt_per_sqm)}\u00a0kr/m²"}
        )

    if interest_rate_sensitivity > 10:
        negative_factors.append(
            {"description": "Hög räntekänslighet", "value": f"{fmt_sv_num(interest_rate_sensitivity, 1)}\u00a0%"}
        )
        highlight_metrics.append("interestRateSensitivity")
    if savings < 150:
        highlight_metrics.append("savingsPerSqmLivingArea")
    if crosses_300_threshold and savings >= 300 and savings_calc_without_one_offs is not None:
        negative_factors.append(
            {
                "description": "Sparandet faller under 300\u00a0kr/m² utan engångsposter",
                "value": f"{fmt_sv_int(savings_calc_without_one_offs)}\u00a0kr/m²",
            }
        )
        highlight_metrics.append("savingsPerSqmLivingArea")
    if metrics.get("liquidityReserveMonths") is not None and metrics["liquidityReserveMonths"] < 1:
        negative_factors.append(
            {
                "description": "Mycket låg likviditetsreserv",
                "value": f"{fmt_sv_num(metrics['liquidityReserveMonths'], 1)}\u00a0mån",
            }
        )
    if metrics.get("operatingCashFlowPerSqm") is not None and metrics["operatingCashFlowPerSqm"] < -200:
        negative_factors.append(
            {
                "description": "Negativt operativt kassaflöde",
                "value": f"{fmt_sv_int(metrics['operatingCashFlowPerSqm'])}\u00a0kr/m²",
            }
        )
        highlight_metrics.append("operatingCashFlowPerSqm")

    effective_amort_rate = (
        regular_amort_rate
        if regular_amort_rate is not None
        else (planned_amortization_rate if is_large_one_off_amort else actual_amort_rate)
    )
    if effective_amort_rate is not None and effective_amort_rate < 0.5 and total_debt > 0:
        label = (
            "Mycket låg löpande amorteringstakt"
            if is_large_one_off_amort
            else "Mycket låg amorteringstakt"
        )
        negative_factors.append(
            {"description": label, "value": f"{fmt_sv_num(effective_amort_rate, 2)}\u00a0%"}
        )

    if metrics.get("netBorrowingRate") is not None and metrics["netBorrowingRate"] > 5:
        negative_factors.append(
            {
                "description": "Ökande skuldsättning",
                "value": f"{fmt_sv_num(metrics['netBorrowingRate'], 1)}\u00a0%",
            }
        )
    if 0 < annual_fee_ratio < 90 and metrics["hasRentIncome"]:
        positive_factors.append({"description": "Hyresintäkter", "value": ""})
    if 0 < annual_fee_ratio < 80:
        highlight_metrics.append("annualFeesRatioOfTotalIncome")

    financial_items: dict[str, Any] = {
        "totalDebt": total_debt,
        "savings": savings,
        "memberFees": member_fees,
        "totalOperatingExpenses": total_operating_expenses,
        "depreciation": depreciation,
        "plannedMaintenanceCost": planned_maintenance_cost,
        "totalAssetValue": total_asset_value,
        "threeYearAccumulatedResult": three_year_result,
        "retainedEarnings": retained_earnings,
        "annualFeePerSqmResidentialArea": annual_fee_per_sqm_reported,
        "annualFeeRatioOfTotalIncome": annual_fee_ratio,
        "interestExpenses": interest_expenses,
        "interestRateSensitivity": interest_rate_sensitivity_reported,
        "energyCostPerSqm": energy_cost_per_sqm,
        "debtPerSqmResidentialArea": debt_per_sqm_reported,
    }
    if result_after_financial is not None:
        financial_items["resultAfterFinancialItems"] = result_after_financial
    if operating_cash_flow is not None:
        financial_items["operatingCashFlow"] = operating_cash_flow
    if investing_cash_flow is not None:
        financial_items["investingCashFlow"] = investing_cash_flow
    if financing_cash_flow is not None:
        financial_items["financingCashFlow"] = financing_cash_flow
    if opening_liquid_funds is not None:
        financial_items["openingLiquidFunds"] = opening_liquid_funds
    if closing_liquid_funds is not None:
        financial_items["closingLiquidFunds"] = closing_liquid_funds
    if net_cash_flow is not None:
        financial_items["netCashFlow"] = net_cash_flow
    if loan_repayment is not None:
        financial_items["loanRepayment"] = loan_repayment
    if new_loans is not None:
        financial_items["newLoans"] = new_loans

    organization_summary = {
        "cooperativeName": org.get("cooperativeName"),
        "organizationNumber": org.get("organizationNumber"),
        "buildingYear": building_year or None,
        "numberOfApartments": org.get("numberOfApartments"),
        "residentialAreaSqm": residential_area or None,
        "rentalAreaSqm": rental_area or None,
        "commercialAreaSqm": commercial_area or None,
        "totalAreaSqm": total_area or None,
        "aktaForening": org.get("aktaForening"),
        "hasGroundlease": bool(ground_lease.get("hasGroundlease", False)),
        "groundleaseRenegotiationYear": ground_lease.get("groundleaseRenegotiationYear"),
        "accountingRuleset": org.get("accountingRuleset"),
        "includedInFee": list((org.get("memberFees") or {}).get("includedInFee") or []),
        "garageSpaces": org.get("garageSpaces"),
        "electricCarChargingStations": org.get("electricCarChargingStations"),
        "fullValueInsurance": org.get("fullValueInsurance"),
        "liabilityInsurance": org.get("liabilityInsurance"),
    }

    return {
        "reportYear": report_year,
        "cooperativeName": org.get("cooperativeName"),
        "organizationNumber": org.get("organizationNumber"),
        "rating": rating,
        "criteriaMet": criteria_met,
        "criteriaTotal": 6,
        "criterias": criterias,
        "criteriaTable": criteria_table,
        "maintenancePlanStatus": maintenance_status,
        "maintenancePlanUntil": maintenance_until,
        "gradeIfMaintenancePlanSufficient": grade_if_maintenance_plan_sufficient,
        "savingsAnalysis": savings_analysis,
        "amortizationAnalysis": amortization_analysis,
        "feeReconciliation": fee_reconciliation,
        "organizationSummary": organization_summary,
        "financialItems": financial_items,
        "metrics": metrics,
        "positiveFactors": positive_factors,
        "negativeFactors": negative_factors,
        "thingsToConsider": findings,
        "routineChecks": routine_checks,
        "highlightMetrics": highlight_metrics,
        "warnings": warnings,
    }


def required_amortization(loan_to_value: float, loan: float) -> tuple[float, float]:
    """LTV amortization tiers under lag om begränsning av bostadskrediter (from 2026-04-01).

    > 70 % LTV: 2 %/year
    > 50 % up to and including 70 % LTV: 1 %/year
    <= 50 % LTV: 0 %/year
    No debt-to-income surcharge (abolished April 1, 2026, prop. 2025/26:119).
    """
    if loan_to_value > 0.70:
        pct = 0.02
    elif loan_to_value > 0.50:
        pct = 0.01
    else:
        pct = 0.0
    return pct * loan, pct


def calculate_max_price(
    max_monthly_cost: float, monthly_fee: float, interest_rate_pct: float, cash: float
) -> int:
    annual_max_cost = max_monthly_cost * 12.0
    annual_fee = monthly_fee * 12.0
    loan_cost_budget = annual_max_cost - annual_fee
    if loan_cost_budget < 0:
        return 0

    interest_rate = interest_rate_pct / 100.0
    hi_budget = loan_cost_budget
    lo_budget = 0.0
    price_within_budget = 0

    for _ in range(100):
        mid_budget = lo_budget + math.floor((hi_budget - lo_budget) / 2.0)
        max_loan = (mid_budget / interest_rate) if interest_rate > 0 else 0.0
        price = js_round(max_loan + cash)
        ltv = (max_loan / price) if price > 0 else 0.0
        req_amort, _ = required_amortization(ltv, max_loan)
        diff = js_round(req_amort + mid_budget - loan_cost_budget)
        if diff > 0:
            hi_budget = mid_budget
        elif hi_budget - lo_budget < 2:
            price_within_budget = max(price, price_within_budget)
            break
        else:
            price_within_budget = max(price, price_within_budget)
            lo_budget = mid_budget

    return price_within_budget


def calculate_cost(
    price: float,
    monthly_fee: float,
    cash: float,
    interest_rate: float,
    brf_sensitivity: float | None = None,
    max_monthly: float | None = None,
) -> dict[str, Any]:
    loan = max(price - cash, 0.0)
    ltv = (loan / price) if price > 0 else 0.0
    req_amort_annual, req_amort_pct = required_amortization(ltv, loan)
    monthly_amort = req_amort_annual / 12.0

    def scenario(delta_rate: float) -> dict[str, Any]:
        rate = interest_rate + delta_rate
        monthly_interest = (loan * (rate / 100.0) / 12.0) if loan > 0 else 0.0
        base_total = monthly_interest + monthly_amort + monthly_fee
        entry: dict[str, Any] = {
            "label": "Nuvarande ränta" if delta_rate == 0 else f"+{int(delta_rate)} % ränta",
            "interestRatePct": round_to_decimals(rate, 2),
            "monthlyInterest": js_round(monthly_interest),
            "monthlyAmortization": js_round(monthly_amort),
            "monthlyFee": js_round(monthly_fee),
            "totalMonthlyCost": js_round(base_total),
        }
        if brf_sensitivity is not None and delta_rate > 0:
            est_fee_increase = monthly_fee * (brf_sensitivity / 100.0) * delta_rate
            entry["estimatedBrfFeeIncrease"] = js_round(est_fee_increase)
            entry["totalWithEstimatedBrfFeeIncrease"] = js_round(base_total + est_fee_increase)
        return entry

    warnings: list[str] = []
    if ltv > 0.90:
        warnings.append(
            f"Belåningsgraden är {fmt_sv_num(ltv * 100, 1)}\u00a0%, i Sverige gäller bolånetak på 90\u00a0% vid köp "
            f"(minst 10\u00a0% kontantinsats enligt lag från 1 april 2026)."
        )

    result: dict[str, Any] = {
        "rulesEffectiveDate": MORTGAGE_RULES_EFFECTIVE_DATE,
        "rulesSource": MORTGAGE_RULES_SOURCE,
        "maxPurchaseLtvPct": 90.0,
        "minDownPaymentPct": 10.0,
        "price": js_round(price),
        "cash": js_round(cash),
        "loan": js_round(loan),
        "loanToValuePct": round_to_decimals(ltv * 100.0, 1),
        "requiredAmortizationPct": round_to_decimals(req_amort_pct * 100.0, 1),
        "scenarios": [scenario(0.0), scenario(1.0), scenario(2.0)],
        "warnings": warnings,
    }
    if cash > 0:
        result["maxPurchasePriceByLtvCap"] = js_round(cash / 0.10)
    if max_monthly is not None:
        result["maxMonthlyBudget"] = js_round(max_monthly)
        result["maxPurchasePrice"] = calculate_max_price(
            max_monthly, monthly_fee, interest_rate, cash
        )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BRF Check deterministic calculator")
    subparsers = parser.add_subparsers(dest="command", required=True)

    rate_parser = subparsers.add_parser("rate", help="Rate an extracted BRF annual report JSON")
    rate_parser.add_argument("input", nargs="?", help="Path to extracted JSON (reads stdin if omitted)")

    cost_parser = subparsers.add_parser("cost", help="Calculate buyer mortgage cost and stress test")
    cost_parser.add_argument("--price", type=float, required=True, help="Purchase price in SEK")
    cost_parser.add_argument("--fee", type=float, required=True, help="Monthly BRF fee in SEK")
    cost_parser.add_argument("--cash", type=float, required=True, help="Cash down payment in SEK")
    cost_parser.add_argument("--rate", type=float, required=True, help="Annual interest rate in percent (e.g. 3.25)")
    cost_parser.add_argument(
        "--sensitivity",
        type=float,
        default=None,
        help="Optional BRF interest rate sensitivity in percent (from annual report)",
    )
    cost_parser.add_argument(
        "--max-monthly",
        type=float,
        default=None,
        help="Optional max monthly housing budget in SEK to compute max purchase price",
    )

    args = parser.parse_args(argv)

    if args.command == "rate":
        raw = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
        data = json.loads(raw)
        output = rate_report(data)
    else:
        output = calculate_cost(
            price=args.price,
            monthly_fee=args.fee,
            cash=args.cash,
            interest_rate=args.rate,
            brf_sensitivity=args.sensitivity,
            max_monthly=args.max_monthly,
        )

    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
