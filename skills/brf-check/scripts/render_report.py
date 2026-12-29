#!/usr/bin/env python3
"""Render standalone HTML reports from brf_calc.py JSON + short narrative JSON.

Zero external dependencies (Python 3 standard library only).
All dynamic text is strictly HTML-escaped before insertion into
assets/report-template.html — models should never hand-write HTML.

Usage:
  Single BRF report:
    python3 scripts/render_report.py single --calc calc.json --notes notes.json -o rapport.html
    python3 scripts/render_report.py calc.json notes.json -o rapport.html

  Side-by-side comparison (2+ BRFs):
    python3 scripts/render_report.py compare --input comparison.json -o jamforelse.html
    python3 scripts/render_report.py compare --pair c1.json n1.json --pair c2.json n2.json -o jamforelse.html
"""

from __future__ import annotations

import argparse
import html
import json
import math
import sys
from pathlib import Path
from typing import Any


TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "assets" / "report-template.html"

GRADE_META = {
    "A+": ("grade-a-plus", "Utmärkt ekonomi"),
    "A": ("grade-a", "Mycket bra ekonomi"),
    "B+": ("grade-b-plus", "Bra ekonomi"),
    "B": ("grade-b", "Godkänd ekonomi"),
    "C": ("grade-c", "Svag ekonomi"),
}

ICON_CHECK = (
    '<svg class="icon" viewBox="0 0 20 20" fill="none" stroke="currentColor" '
    'stroke-width="2.2" aria-hidden="true">'
    '<circle cx="10" cy="10" r="8"/><path stroke-linecap="round" stroke-linejoin="round" d="M6.5 10.2l2.3 2.3 4.7-4.8"/>'
    "</svg>"
)

ICON_CROSS = (
    '<svg class="icon" viewBox="0 0 20 20" fill="none" stroke="currentColor" '
    'stroke-width="2.2" aria-hidden="true">'
    '<circle cx="10" cy="10" r="8"/><path stroke-linecap="round" d="M7.2 7.2l5.6 5.6m0-5.6l-5.6 5.6"/>'
    "</svg>"
)

ICON_WARN = (
    '<svg class="icon" viewBox="0 0 20 20" fill="none" stroke="currentColor" '
    'stroke-width="2" aria-hidden="true">'
    '<path stroke-linecap="round" stroke-linejoin="round" d="M10 3L2.5 16.5h15L10 3z"/>'
    '<path stroke-linecap="round" d="M10 8.2v3.6"/><circle cx="10" cy="14.2" r="0.8" fill="currentColor" stroke="none"/>'
    "</svg>"
)

ICON_INFO = (
    '<svg class="icon" viewBox="0 0 20 20" fill="none" stroke="currentColor" '
    'stroke-width="2" aria-hidden="true">'
    '<circle cx="10" cy="10" r="8"/><path stroke-linecap="round" d="M10 9v4.5"/>'
    '<circle cx="10" cy="6.2" r="0.8" fill="currentColor" stroke="none"/>'
    "</svg>"
)

BRAND_LOGO_SVG = (
    '<svg width="18" height="18" viewBox="0 0 400 400" aria-hidden="true">'
    '<rect x="0" y="0" width="200" height="400" fill="#22c55e"/>'
    '<rect x="200" y="0" width="200" height="200" fill="#3b82f6"/>'
    '<rect x="200" y="200" width="200" height="200" fill="#f43f5e"/>'
    "</svg>"
)

DISCLAIMER_TEXT = (
    "Denna analys är AI-genererad utifrån föreningens årsredovisning och utgör inte finansiell rådgivning. "
    "Siffror och tolkningar kan innehålla fel, kontrollera alltid uppgifterna direkt mot årsredovisningen "
    "och mäklaren innan du fattar beslut."
)


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def js_round(value: float) -> int:
    return math.floor(value + 0.5)


def fmt_int(value: float | int | None, suffix: str = "") -> str:
    if value is None:
        return "Saknas"
    rounded = js_round(float(value))
    sign = "-" if rounded < 0 else ""
    digits = f"{abs(rounded):,}".replace(",", "\u00a0")
    return f"{sign}{digits}{suffix}"


def fmt_dec(value: float | int | None, decimals: int = 1, suffix: str = "") -> str:
    if value is None:
        return "Saknas"
    factor = 10**decimals
    rounded = js_round(float(value) * factor) / factor
    if float(rounded).is_integer():
        return fmt_int(rounded, suffix)
    sign = "-" if rounded < 0 else ""
    whole_s, frac_s = f"{abs(rounded):.{decimals}f}".split(".")
    frac_s = frac_s.rstrip("0")
    whole_fmt = f"{int(whole_s):,}".replace(",", "\u00a0")
    num = f"{sign}{whole_fmt},{frac_s}" if frac_s else f"{sign}{whole_fmt}"
    return f"{num}{suffix}"


def pick(mapping: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        val = mapping.get(key)
        if val is not None and val != "":
            return val
    return default


def badge_html(kind: str, label: str) -> str:
    if kind == "ok":
        icon, cls = ICON_CHECK, "badge--ok"
    elif kind == "fail":
        icon, cls = ICON_CROSS, "badge--fail"
    elif kind == "warn":
        icon, cls = ICON_WARN, "badge--warn"
    else:
        icon, cls = ICON_INFO, "badge--neutral"
    return f'<span class="badge {cls}">{icon}<span>{esc(label)}</span></span>'


def render_savings_gauge(calc: dict[str, Any]) -> str:
    metrics = calc.get("metrics") or {}
    sa = calc.get("savingsAnalysis") or {}
    reported = float(metrics.get("savingsPerSqmLivingArea") or 0)
    adjusted = sa.get("calculatedWithoutOneOffsPerSqm")
    has_one_offs = bool(sa.get("oneOffItems")) and (sa.get("oneOffTotal") or 0) != 0 and adjusted is not None
    crosses = bool(sa.get("crosses300Threshold"))
    passed = reported >= 300

    # Dynamic axis accommodating negative values cleanly
    vals = [0.0, 300.0, 600.0, reported]
    if has_one_offs:
        vals.append(float(adjusted))
    min_val = min(0.0, math.floor(min(vals) / 100.0) * 100.0)
    max_val = max(600.0, math.ceil(max(vals) / 100.0) * 100.0)
    span = max(max_val - min_val, 1.0)

    def pct(v: float) -> float:
        return max(0.0, min(100.0, (v - min_val) / span * 100.0))

    zero_p = pct(0.0)
    val_p = pct(reported)
    thresh_p = pct(300.0)
    left_p = min(zero_p, val_p)
    width_p = max(1.5, abs(val_p - zero_p))
    fill_cls = "gauge-fill--ok" if passed else ("gauge-fill--warn" if reported >= 150 else "gauge-fill--fail")

    adjusted_dot_html = ""
    if has_one_offs:
        adj_p = pct(float(adjusted))
        adjusted_dot_html = (
            f'<div class="gauge-dot-adjusted" style="left:{adj_p:.2f}%" '
            f'title="Utan engångsposter: {esc(fmt_int(adjusted, " kr/m²"))}"></div>'
        )

    reading_parts = [
        f'<span class="gauge-value">{esc(fmt_dec(reported, 0, "\u00a0kr/m²"))}</span>',
        badge_html("ok" if passed else "fail", "Uppfyllt" if passed else "Under kravgräns"),
    ]
    if has_one_offs:
        reading_parts.append(
            badge_html(
                "warn" if crosses else "neutral",
                f"Utan engångsposter: {fmt_int(adjusted, '\u00a0kr/m²')}",
            )
        )

    callout_html = ""
    if has_one_offs and sa.get("assessmentNote"):
        callout_cls = "gauge-callout--warn" if crosses else "gauge-callout--info"
        callout_icon = ICON_WARN if crosses else ICON_INFO
        extra = ""
        if crosses:
            if reported >= 300 and float(adjusted) < 300:
                extra = " Utan engångsposter hamnar sparandet under kravgränsen 300\u00a0kr/m²."
            else:
                extra = " Utan engångsposter hamnar sparandet över kravgränsen 300\u00a0kr/m²."
        callout_html = (
            f'<div class="gauge-callout {callout_cls}">{callout_icon}'
            f'<span>{esc(sa["assessmentNote"] + extra)}</span></div>'
        )

    label_p = max(14.0, min(86.0, thresh_p))
    return f"""
    <div class="gauge-item">
      <div class="gauge-top">
        <span class="gauge-title">Sparande per m²</span>
        <div class="gauge-reading">{"".join(reading_parts)}</div>
      </div>
      <div class="gauge-track-wrap">
        <span class="gauge-marker-label" style="left:{label_p:.2f}%">Krav: 300\u00a0kr/m²</span>
        <div class="gauge-track">
          <div class="gauge-fill {fill_cls}" style="left:{left_p:.2f}%;width:{width_p:.2f}%"></div>
          <div class="gauge-marker" style="left:{thresh_p:.2f}%"></div>
          {adjusted_dot_html}
        </div>
        <div class="gauge-axis">
          <span>{esc(fmt_int(min_val, "\u00a0kr/m²"))}</span>
          <span>{esc(fmt_int(max_val, "\u00a0kr/m²"))}</span>
        </div>
      </div>
      {callout_html}
    </div>"""


def render_debt_gauge(calc: dict[str, Any]) -> str:
    metrics = calc.get("metrics") or {}
    debt = float(metrics.get("debtPerSqmLivingArea") or 0)
    passed = debt <= 10_000

    max_val = max(16_000.0, math.ceil(debt / 2_000.0) * 2_000.0)
    val_p = max(1.0 if debt > 0 else 0.0, min(100.0, debt / max_val * 100.0))
    thresh_p = 10_000.0 / max_val * 100.0
    a_plus_p = 6_000.0 / max_val * 100.0
    fill_cls = "gauge-fill--ok" if debt <= 6_000 else ("gauge-fill--warn" if passed else "gauge-fill--fail")

    status_label = "Uppfyllt (låg)" if debt <= 6_000 else ("Uppfyllt" if passed else "Över kravgräns")
    status_kind = "ok" if passed else "fail"

    label_p = max(18.0, min(82.0, thresh_p))
    return f"""
    <div class="gauge-item">
      <div class="gauge-top">
        <span class="gauge-title">Belåning per m² bostadsyta</span>
        <div class="gauge-reading">
          <span class="gauge-value">{esc(fmt_int(debt, "\u00a0kr/m²"))}</span>
          {badge_html(status_kind, status_label)}
        </div>
      </div>
      <div class="gauge-track-wrap">
        <span class="gauge-marker-label" style="left:{label_p:.2f}%">Krav: max 10\u00a0000\u00a0kr/m²</span>
        <div class="gauge-track">
          <div class="gauge-fill {fill_cls}" style="left:0%;width:{val_p:.2f}%"></div>
          <div class="gauge-marker gauge-marker--secondary" style="left:{a_plus_p:.2f}%" title="A+-gräns: 6 000 kr/m²"></div>
          <div class="gauge-marker" style="left:{thresh_p:.2f}%"></div>
        </div>
        <div class="gauge-axis">
          <span>0\u00a0kr/m²</span>
          <span>A+-gräns 6\u00a0000\u00a0kr/m²</span>
          <span>{esc(fmt_int(max_val, "\u00a0kr/m²"))}</span>
        </div>
      </div>
    </div>"""


def render_cash_flow_section(calc: dict[str, Any]) -> str:
    metrics = calc.get("metrics") or {}
    fin = calc.get("financialItems") or {}
    amort = calc.get("amortizationAnalysis") or {}
    sa = calc.get("savingsAnalysis") or {}

    has_cf = any(
        metrics.get(k) is not None
        for k in (
            "operatingCashFlowPerSqm",
            "liquidityReserveMonths",
            "liquidFundsPerSqm",
            "amortizationRate",
            "netBorrowingRate",
        )
    )
    if not has_cf:
        return ""

    tiles: list[str] = []
    if metrics.get("operatingCashFlowPerSqm") is not None:
        ocf = metrics["operatingCashFlowPerSqm"]
        status = badge_html("fail", "Svagt") if ocf < -200 else (badge_html("ok", "Positivt") if ocf > 0 else badge_html("warn", "Negativt"))
        tiles.append(
            f'<div class="cf-tile"><div class="cf-label">Operativt kassaflöde/m²</div>'
            f'<div class="cf-val num">{esc(fmt_int(ocf, "\u00a0kr/m²"))}</div>'
            f'<div class="cf-sub">{status}</div></div>'
        )
    if metrics.get("liquidityReserveMonths") is not None:
        lrm = metrics["liquidityReserveMonths"]
        status = badge_html("fail", "Kritisk (< 1 mån)") if lrm < 1 else (badge_html("warn", "Låg") if lrm < 3 else badge_html("ok", "God"))
        tiles.append(
            f'<div class="cf-tile"><div class="cf-label">Likviditetsreserv</div>'
            f'<div class="cf-val num">{esc(fmt_dec(lrm, 1, "\u00a0mån"))}</div>'
            f'<div class="cf-sub">{status}</div></div>'
        )
    if metrics.get("liquidFundsPerSqm") is not None:
        closing = fin.get("closingLiquidFunds")
        sub = f"Utgående kassa: {fmt_int(closing, '\u00a0kr')}" if closing is not None else ""
        tiles.append(
            f'<div class="cf-tile"><div class="cf-label">Likvida medel/m²</div>'
            f'<div class="cf-val num">{esc(fmt_int(metrics["liquidFundsPerSqm"], "\u00a0kr/m²"))}</div>'
            f'<div class="cf-sub">{esc(sub)}</div></div>'
        )
    if metrics.get("amortizationRate") is not None:
        ar = metrics["amortizationRate"]
        if amort.get("isLargeOneOffAmortization"):
            status = badge_html("warn", "Engångsamortering")
        elif ar < 0.5:
            status = badge_html("fail", "Mycket låg (< 0,5 %)")
        elif ar >= 1.0:
            status = badge_html("ok", "Stabil")
        else:
            status = badge_html("warn", "Låg")
        tiles.append(
            f'<div class="cf-tile"><div class="cf-label">Amorteringsgrad</div>'
            f'<div class="cf-val num">{esc(fmt_dec(ar, 2, "\u00a0%"))}</div>'
            f'<div class="cf-sub">{status}</div></div>'
        )
    if amort.get("plannedAnnualAmortization") is not None:
        pa_rate = amort.get("plannedAmortizationRate")
        rate_str = f" ({fmt_dec(pa_rate, 2, '\u00a0%')})" if pa_rate is not None else ""
        src_note = (
            f"Baserat på skuld om 5 år ({fmt_int(amort['debtInFiveYears'], '\u00a0kr')})"
            if amort.get("plannedAmortizationSource") == "debt_in_five_years"
            and amort.get("debtInFiveYears") is not None
            else "Enligt rapportens lånenot"
        )
        tiles.append(
            f'<div class="cf-tile"><div class="cf-label">Planerad årlig amortering</div>'
            f'<div class="cf-val num">{esc(fmt_int(amort["plannedAnnualAmortization"], "\u00a0kr/år"))}{esc(rate_str)}</div>'
            f'<div class="cf-sub">{esc(src_note)}</div></div>'
        )
    if metrics.get("netBorrowingRate") is not None:
        nbr = metrics["netBorrowingRate"]
        status = badge_html("fail", "Ökande skuld") if nbr > 5 else (badge_html("ok", "Minskande skuld") if nbr < 0 else badge_html("neutral", "Oförändrad / måttlig"))
        tiles.append(
            f'<div class="cf-tile"><div class="cf-label">Nyupplåningsgrad</div>'
            f'<div class="cf-val num">{esc(fmt_dec(nbr, 1, "\u00a0%"))}</div>'
            f'<div class="cf-sub">{status}</div></div>'
        )

    callouts: list[str] = []
    if amort.get("note"):
        extra_reg = ""
        if amort.get("regularAmortizationRate") is not None:
            extra_reg = f" Löpande amortering utan engångsposten: {fmt_dec(amort['regularAmortizationRate'], 2, '\u00a0%')} ({fmt_int(amort['regularAmortization'], '\u00a0kr')})."
        callouts.append(
            f'<div class="gauge-callout gauge-callout--warn">{ICON_WARN}<span>{esc(amort["note"] + extra_reg)}</span></div>'
        )

    one_offs = sa.get("oneOffItems") or []
    if one_offs:
        items_str = ", ".join(
            f"{item['description']} ({'+' if item['amountKr'] > 0 else ''}{fmt_int(item['amountKr'], '\u00a0kr')})"
            for item in one_offs
        )
        res_with = sa.get("resultWithOneOffs")
        res_without = sa.get("resultWithoutOneOffs")
        res_note = (
            f"Resultat: {fmt_int(res_with, '\u00a0kr')} med engångsposter, "
            f"{fmt_int(res_without, '\u00a0kr')} utan engångsposter. Engångsposter: {items_str}."
        )
        callouts.append(
            f'<div class="gauge-callout gauge-callout--info">{ICON_INFO}<span>{esc(res_note)}</span></div>'
        )

    callouts_html = f'<div class="callout-list">{"".join(callouts)}</div>' if callouts else ""
    return f"""
  <section class="card">
    <h2 class="section-title">Kassaflöde och amortering</h2>
    <div class="cf-grid">{"".join(tiles)}</div>
    {callouts_html}
  </section>"""


def render_facts(calc: dict[str, Any], notes: dict[str, Any]) -> str:
    org = calc.get("organizationSummary") or {}
    facts: list[tuple[str, str]] = []

    if org.get("buildingYear"):
        facts.append(("Byggår", str(org["buildingYear"])))
    if org.get("numberOfApartments"):
        facts.append(("Antal lägenheter", fmt_int(org["numberOfApartments"])))
    if org.get("residentialAreaSqm"):
        facts.append(("Bostadsrättsyta", fmt_int(org["residentialAreaSqm"], "\u00a0m²")))
    if org.get("totalAreaSqm"):
        facts.append(("Totalyta", fmt_int(org["totalAreaSqm"], "\u00a0m²")))
    if org.get("commercialAreaSqm"):
        facts.append(("Lokalyta", fmt_int(org["commercialAreaSqm"], "\u00a0m²")))
    if org.get("aktaForening") is not None:
        facts.append(("Föreningstyp", "Äkta bostadsrättsförening" if org["aktaForening"] else "Oäkta förening"))
    if org.get("hasGroundlease") is not None:
        if org["hasGroundlease"]:
            reneg = f" (omförhandlas {org['groundleaseRenegotiationYear']})" if org.get("groundleaseRenegotiationYear") else ""
            facts.append(("Markägande", f"Tomträtt{reneg}"))
        else:
            facts.append(("Markägande", "Friköpt mark"))
    if org.get("accountingRuleset"):
        facts.append(("Redovisning", str(org["accountingRuleset"])))
    included = org.get("includedInFee") or []
    if included:
        facts.append(("Ingår i avgiften", ", ".join(str(x) for x in included)))
    if org.get("garageSpaces"):
        ev = f" ({org['electricCarChargingStations']} laddplatser)" if org.get("electricCarChargingStations") else ""
        facts.append(("Garage / parkering", f"{fmt_int(org['garageSpaces'])} platser{ev}"))

    extra_facts = pick(notes, "summaryFacts", "foreningen", "facts", default={})
    if isinstance(extra_facts, dict):
        for k, v in extra_facts.items():
            if v is not None and str(v).strip():
                facts.append((str(k), str(v)))

    items_html = "".join(
        f'<div class="fact-item"><dt>{esc(label)}</dt><dd>{esc(val)}</dd></div>'
        for label, val in facts
    )
    return f'<dl class="facts-grid">{items_html}</dl>'


def render_single_report(calc: dict[str, Any], notes: dict[str, Any]) -> str:
    name = calc.get("cooperativeName") or "Bostadsrättsförening"
    org_no = calc.get("organizationNumber") or "Okänt org.nr"
    year = calc.get("reportYear") or ""
    rating = calc.get("rating") or "B"
    criteria_met = calc.get("criteriaMet", 0)
    criteria_total = calc.get("criteriaTotal", 6)
    grade_cls, grade_desc = GRADE_META.get(rating, ("grade-b", ""))

    metrics = calc.get("metrics") or {}
    fee_rec = calc.get("feeReconciliation") or {}
    hyp_grade = calc.get("gradeIfMaintenancePlanSufficient")

    verdict = pick(notes, "verdict", "slutsats", default="")
    if not verdict:
        verdict = (
            f"Föreningen får betyg {rating} med {criteria_met} av {criteria_total} uppfyllda grundkriterier "
            f"enligt Swedbanks och Sparbankernas checklista."
        )

    biggest_risk = pick(notes, "biggestRisk", "storstaRisk", "störstaRisk", default="")
    if not biggest_risk:
        neg = calc.get("negativeFactors") or []
        warns = calc.get("warnings") or []
        if neg:
            first = neg[0]
            val = f" ({first['value']})" if first.get("value") else ""
            biggest_risk = f"{first['description']}{val}."
        elif warns:
            biggest_risk = warns[0]
        else:
            biggest_risk = "Inga enskilda akuta varningsflaggor kunde utläsas automatiskt, granska ändå underhållsplan och lånevillkor."

    raw_strengths = pick(notes, "strengths", "styrkor", default=None)
    if raw_strengths is None:
        raw_strengths = [
            f"{f['description']}{(' (' + f['value'] + ')') if f.get('value') else ''}"
            for f in (calc.get("positiveFactors") or [])
        ]
    strengths = [str(s) for s in raw_strengths if str(s).strip()][:4]

    raw_warnings = pick(notes, "warnings", "varningar", default=None)
    if raw_warnings is None:
        raw_warnings = [
            f"{f['description']}{(' (' + f['value'] + ')') if f.get('value') else ''}"
            for f in (calc.get("negativeFactors") or [])
        ]
    warnings_list = [str(w) for w in raw_warnings if str(w).strip()][:4]

    raw_questions = pick(notes, "questions", "fragor", "frågor", default=None)
    if raw_questions is None:
        raw_questions = list(calc.get("thingsToConsider") or []) + list(calc.get("routineChecks") or [])
    questions = [str(q) for q in raw_questions if str(q).strip()]

    # Section 1: Header
    hyp_note_html = ""
    if calc.get("maintenancePlanStatus") == "plan_exists_no_end_year" and hyp_grade:
        cutoff = int(year) + 40 if year else ""
        if hyp_grade != rating:
            hyp_text = f"Underhållsplan finns men slutår saknas: om planen når minst {cutoff} höjs betyget till {hyp_grade}."
        else:
            hyp_text = f"Underhållsplan finns men slutår saknas (även om planen når {cutoff} kvarstår betyg {hyp_grade})."
        hyp_note_html = f'<div class="hero-note">{ICON_INFO}<span>{esc(hyp_text)}</span></div>'

    section_1 = f"""
  <section class="card">
    <div class="brand-row">
      <span class="brand-mark">{BRAND_LOGO_SVG}<span>BRF Check</span></span>
      <span>Årsredovisning {esc(year)}</span>
    </div>
    <div class="hero">
      <div class="grade-box {grade_cls}">
        <div>
          <div class="grade-letter">{esc(rating)}</div>
          <div class="grade-label">{esc(grade_desc)}</div>
        </div>
        <div class="grade-criteria">{esc(criteria_met)} av {esc(criteria_total)} kriterier</div>
      </div>
      <div>
        <h1 class="hero-title">{esc(name)}</h1>
        <div class="hero-meta">
          <span>Org.nr {esc(org_no)}</span>
          <span>Räkenskapsår {esc(year)}</span>
        </div>
        <p class="hero-verdict">{esc(verdict)}</p>
        {hyp_note_html}
      </div>
    </div>
  </section>"""

    # Section 2: Biggest risk
    risk_cls = "risk-box risk-box--severe" if rating == "C" else "risk-box"
    section_2 = f"""
  <section class="{risk_cls}">
    <div class="risk-header">{ICON_WARN}<span>Största risken</span></div>
    <p class="risk-body">{esc(biggest_risk)}</p>
  </section>"""

    # Section 3: Four KPIs
    fee_val = fmt_int(metrics.get("annualFeePerSqmResidentialArea"), "\u00a0kr/m²")
    fee_sub = ""
    if fee_rec.get("hasDiscrepancy") and fee_rec.get("reportedPerSqm") is not None:
        fee_sub = f"Rapporten anger {fmt_int(fee_rec['reportedPerSqm'], '\u00a0kr/m²')} (avvikelse {fmt_dec(fee_rec['discrepancyPct'], 1, '\u00a0%')})"

    sens_val = fmt_dec(metrics.get("interestRateSensitivity"), 1, "\u00a0%")
    sens_sub = "Avgiftshöjning per +1 %-enhet ränta"

    liq = metrics.get("liquidityReserveMonths")
    liq_val = fmt_dec(liq, 1, "\u00a0mån") if liq is not None else "Ej redovisad"
    liq_sub = "Kassa i månaders driftkostnad" if liq is not None else "Kassaflödesanalys saknas"

    ltv_pct = (metrics.get("debtToValueRatio") or 0) * 100.0
    ltv_val = fmt_dec(ltv_pct, 0, "\u00a0%")
    ltv_sub = "Skulder av bokförda tillgångar"

    section_3 = f"""
  <section aria-label="Nyckeltal">
    <div class="kpi-grid">
      <div class="kpi-tile">
        <span class="kpi-label">Årsavgift/m²</span>
        <span class="kpi-value">{esc(fee_val)}</span>
        <span class="kpi-sub">{esc(fee_sub or "Per m² bostadsyta och år")}</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Räntekänslighet</span>
        <span class="kpi-value">{esc(sens_val)}</span>
        <span class="kpi-sub">{esc(sens_sub)}</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Likviditetsreserv</span>
        <span class="kpi-value">{esc(liq_val)}</span>
        <span class="kpi-sub">{esc(liq_sub)}</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Belåningsgrad</span>
        <span class="kpi-value">{esc(ltv_val)}</span>
        <span class="kpi-sub">{esc(ltv_sub)}</span>
      </div>
    </div>
  </section>"""

    # Section 4: Threshold gauges
    section_4 = f"""
  <section class="card">
    <h2 class="section-title">Sparande och belåning mot kravgräns</h2>
    <div class="gauge-stack">
      {render_savings_gauge(calc)}
      {render_debt_gauge(calc)}
    </div>
  </section>"""

    # Section 5: Six criteria table
    rows_html = []
    for row in calc.get("criteriaTable") or []:
        passed = bool(row.get("passed"))
        note_html = f'<div class="cell-note">{esc(row["note"])}</div>' if row.get("note") else ""
        status_html = badge_html("ok", "Uppfyllt") if passed else badge_html("fail", "Ej uppfyllt")
        rows_html.append(
            f"<tr>"
            f"<td><strong>{esc(row.get('label', ''))}</strong></td>"
            f'<td class="num">{esc(row.get("value", ""))}{note_html}</td>'
            f'<td class="num">{esc(row.get("requirement", ""))}</td>'
            f"<td>{status_html}</td>"
            f"</tr>"
        )

    section_5 = f"""
  <section class="card">
    <h2 class="section-title">De sex betygskriterierna (Swedbank och Sparbankerna)</h2>
    <div class="table-wrap">
      <table class="data-table criteria-table">
        <thead>
          <tr><th>Kriterium</th><th>Värde</th><th>Krav</th><th>Status</th></tr>
        </thead>
        <tbody>{"".join(rows_html)}</tbody>
      </table>
    </div>
  </section>"""

    # Section 6: Cash flow (only if cash flow statement present)
    section_6 = render_cash_flow_section(calc)

    # Section 7: Strengths & warnings (max 4 each)
    pos_html = (
        f'<ul class="factor-list factor-list--pos">'
        + "".join(f"<li>{ICON_CHECK}<span>{esc(item)}</span></li>" for item in strengths)
        + "</ul>"
        if strengths
        else '<p class="empty-muted">Inga särskilda styrkor noterade utöver kriterietabellen.</p>'
    )
    neg_html = (
        f'<ul class="factor-list factor-list--neg">'
        + "".join(f"<li>{ICON_WARN}<span>{esc(item)}</span></li>" for item in warnings_list)
        + "</ul>"
        if warnings_list
        else '<p class="empty-muted">Inga särskilda varningar utöver kriterietabellen.</p>'
    )
    section_7 = f"""
  <section class="card">
    <h2 class="section-title">Styrkor och varningar</h2>
    <div class="two-col">
      <div class="factor-col">
        <h3>{ICON_CHECK}<span>Styrkor</span></h3>
        {pos_html}
      </div>
      <div class="factor-col">
        <h3>{ICON_WARN}<span>Varningar</span></h3>
        {neg_html}
      </div>
    </div>
  </section>"""

    # Section 8: Numbered questions (most important first)
    questions_html = (
        '<ol class="question-list">'
        + "".join(f"<li><span>{esc(q)}</span></li>" for q in questions)
        + "</ol>"
        if questions
        else '<p class="empty-muted">Inga särskilda följdfrågor identifierades.</p>'
    )
    section_8 = f"""
  <section class="card">
    <h2 class="section-title">Frågor till mäklare eller styrelse</h2>
    {questions_html}
  </section>"""

    # Section 9: Facts & disclaimer
    section_9 = f"""
  <section class="card">
    <h2 class="section-title">Föreningen i korthet</h2>
    {render_facts(calc, notes)}
    <p class="disclaimer">{esc(DISCLAIMER_TEXT)}</p>
  </section>"""

    body = "\n".join(
        s for s in [section_1, section_2, section_3, section_4, section_5, section_6, section_7, section_8, section_9] if s
    )
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    return (
        template.replace("{{PAGE_TITLE}}", esc(f"{name} ({year}) — Betyg {rating} | BRF Check"))
        .replace("{{PAGE_CLASS}}", "")
        .replace("{{BODY_CONTENT}}", body)
    )


def render_comparison_report(
    items: list[dict[str, Any]],
    title: str = "Jämförelse av bostadsrättsföreningar",
    summary: str = "",
) -> str:
    cards_html: list[str] = []
    col_headers: list[str] = []

    for entry in items:
        calc = entry.get("calc") or {}
        notes = entry.get("notes") or {}
        name = calc.get("cooperativeName") or "Förening"
        year = calc.get("reportYear") or ""
        rating = calc.get("rating") or "B"
        met = calc.get("criteriaMet", 0)
        total = calc.get("criteriaTotal", 6)
        grade_cls, _ = GRADE_META.get(rating, ("grade-b", ""))
        risk = pick(notes, "biggestRisk", "storstaRisk", "störstaRisk", default="Ingen enskild risk angiven.")
        verdict = pick(notes, "verdict", "slutsats", default="")

        col_headers.append(f"<th>{esc(name)}<div style='font-weight:500;text-transform:none'>{esc(year)}</div></th>")
        cards_html.append(
            f"""
        <div class="compare-card">
          <div class="compare-card-head">
            <div class="grade-pill {grade_cls}">{esc(rating)}</div>
            <div>
              <div class="compare-card-name">{esc(name)}</div>
              <div class="compare-card-sub">{esc(met)} av {esc(total)} kriterier · År {esc(year)}</div>
            </div>
          </div>
          {f'<p style="font-size:0.86rem;color:var(--text-muted)">{esc(verdict)}</p>' if verdict else ''}
          <div class="compare-risk"><strong>Största risken:</strong> {esc(risk)}</div>
        </div>"""
        )

    def build_row(label: str, fn) -> str:
        cells = "".join(f'<td class="num">{fn(e.get("calc") or {}, e.get("notes") or {})}</td>' for e in items)
        return f"<tr><td>{esc(label)}</td>{cells}</tr>"

    def cell_grade(c: dict[str, Any], _n: dict[str, Any]) -> str:
        r = c.get("rating", "B")
        met = c.get("criteriaMet", 0)
        hyp = c.get("gradeIfMaintenancePlanSufficient")
        extra = f'<div class="cell-note">Med 40-årsplan: {esc(hyp)}</div>' if hyp and hyp != r else ""
        return f"<strong>{esc(r)}</strong> ({esc(met)}/6){extra}"

    def cell_savings(c: dict[str, Any], _n: dict[str, Any]) -> str:
        m = c.get("metrics") or {}
        sa = c.get("savingsAnalysis") or {}
        rep = m.get("savingsPerSqmLivingArea")
        ok = (rep or 0) >= 300
        adj = sa.get("calculatedWithoutOneOffsPerSqm")
        extra = ""
        if sa.get("oneOffItems") and (sa.get("oneOffTotal") or 0) != 0 and adj is not None:
            extra = f'<div class="cell-note">Utan engångsposter: {esc(fmt_int(adj, "\u00a0kr/m²"))}</div>'
        return f'{esc(fmt_dec(rep, 0, "\u00a0kr/m²"))}<div>{badge_html("ok" if ok else "fail", "Uppfyllt" if ok else "Under 300")}</div>{extra}'

    def cell_debt(c: dict[str, Any], _n: dict[str, Any]) -> str:
        d = (c.get("metrics") or {}).get("debtPerSqmLivingArea")
        ok = (d or 0) <= 10_000
        return f'{esc(fmt_int(d, "\u00a0kr/m²"))}<div>{badge_html("ok" if ok else "fail", "Uppfyllt" if ok else "Över 10 000")}</div>'

    def cell_maint(c: dict[str, Any], _n: dict[str, Any]) -> str:
        for row in c.get("criteriaTable") or []:
            if row.get("key") == "satisfiesMaintenancePlanCriteria" or row.get("label") == "Underhållsplan":
                ok = bool(row.get("passed"))
                return f'{esc(row.get("value", ""))}<div>{badge_html("ok" if ok else "fail", "Uppfyllt" if ok else "Ej uppfyllt")}</div>'
        return "Saknas"

    def cell_crit(key: str, label_fallback: str):
        def _inner(c: dict[str, Any], _n: dict[str, Any]) -> str:
            for row in c.get("criteriaTable") or []:
                if row.get("key") == key or row.get("label") == label_fallback:
                    ok = bool(row.get("passed"))
                    return f'{esc(row.get("value", ""))}<div>{badge_html("ok" if ok else "fail", "Uppfyllt" if ok else "Ej uppfyllt")}</div>'
            return "Uppgift saknas"
        return _inner

    def cell_amort(c: dict[str, Any], _n: dict[str, Any]) -> str:
        m = c.get("metrics") or {}
        a = c.get("amortizationAnalysis") or {}
        ar = m.get("amortizationRate")
        if ar is None:
            return "Ej redovisad"
        notes_parts: list[str] = []
        if a.get("isLargeOneOffAmortization"):
            notes_parts.append("Inkl. engångsamortering")
        if a.get("plannedAmortizationRate") is not None:
            notes_parts.append(f"Planerad: {fmt_dec(a['plannedAmortizationRate'], 2, '\u00a0%')}/år")
        extra = f'<div class="cell-note">{esc(" · ".join(notes_parts))}</div>' if notes_parts else ""
        return f'{esc(fmt_dec(ar, 2, "\u00a0%"))}{extra}'

    def cell_top_question(c: dict[str, Any], n: dict[str, Any]) -> str:
        qs = pick(n, "questions", "fragor", "frågor", default=None)
        if not qs:
            qs = list(c.get("thingsToConsider") or []) + list(c.get("routineChecks") or [])
        return esc(qs[0]) if qs else "—"

    rows = [
        build_row("Betyg", cell_grade),
        build_row("Årsavgift/m²", lambda c, _: esc(fmt_int((c.get("metrics") or {}).get("annualFeePerSqmResidentialArea"), "\u00a0kr/m²"))),
        build_row("Belåning/m²", cell_debt),
        build_row("Sparande/m²", cell_savings),
        build_row("Räntekänslighet", lambda c, _: esc(fmt_dec((c.get("metrics") or {}).get("interestRateSensitivity"), 1, "\u00a0%"))),
        build_row("Belåningsgrad", lambda c, _: esc(fmt_dec(((c.get("metrics") or {}).get("debtToValueRatio") or 0) * 100.0, 0, "\u00a0%"))),
        build_row("Likviditetsreserv", lambda c, _: esc(fmt_dec((c.get("metrics") or {}).get("liquidityReserveMonths"), 1, "\u00a0mån")) if (c.get("metrics") or {}).get("liquidityReserveMonths") is not None else "Ej redovisad"),
        build_row("Operativt kassaflöde/m²", lambda c, _: esc(fmt_int((c.get("metrics") or {}).get("operatingCashFlowPerSqm"), "\u00a0kr/m²")) if (c.get("metrics") or {}).get("operatingCashFlowPerSqm") is not None else "Ej redovisad"),
        build_row("Amorteringsgrad", cell_amort),
        build_row("Markägande", cell_crit("ownsTheLand", "Friköpt mark")),
        build_row("Redovisning", cell_crit("usesK3Ruleset", "Redovisning enligt K3")),
        build_row("Underhållsplan", cell_maint),
        build_row("Resultat senaste 3 åren", cell_crit("hasPositive3YearAccumulatedResult", "Resultat senaste tre åren")),
        build_row("Viktigaste fråga", cell_top_question),
    ]

    summary_html = f'<p class="hero-verdict">{esc(summary)}</p>' if summary else ""
    body = f"""
  <section class="card">
    <div class="brand-row">
      <span class="brand-mark">{BRAND_LOGO_SVG}<span>BRF Check</span></span>
      <span>Jämförelse ({len(items)} föreningar)</span>
    </div>
    <h1 class="hero-title">{esc(title)}</h1>
    {summary_html}
  </section>

  <section aria-label="Översikt">
    <div class="compare-cards">{"".join(cards_html)}</div>
  </section>

  <section class="card">
    <h2 class="section-title">Sida vid sida</h2>
    <div class="table-wrap">
      <table class="data-table compare-table">
        <thead>
          <tr><th>Nyckeltal / kriterium</th>{"".join(col_headers)}</tr>
        </thead>
        <tbody>{"".join(rows)}</tbody>
      </table>
    </div>
    <p class="disclaimer">{esc(DISCLAIMER_TEXT)}</p>
  </section>"""

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    return (
        template.replace("{{PAGE_TITLE}}", esc(f"{title} | BRF Check"))
        .replace("{{PAGE_CLASS}}", "page--compare")
        .replace("{{BODY_CONTENT}}", body)
    )


def load_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)

    # Shorthand compatibility: render_report.py calc.json [notes.json] [-o out.html]
    if raw_args and raw_args[0] not in ("single", "compare", "-h", "--help"):
        raw_args = ["single", *raw_args]

    parser = argparse.ArgumentParser(description="Render standalone BRF Check HTML report")
    subparsers = parser.add_subparsers(dest="mode", required=True)

    single = subparsers.add_parser("single", help="Render a single BRF report")
    single.add_argument("calc_pos", nargs="?", help="Path to brf_calc.py rate output JSON")
    single.add_argument("notes_pos", nargs="?", help="Optional path to narrative notes JSON")
    single.add_argument("--calc", dest="calc_opt", help="Path to brf_calc.py rate output JSON")
    single.add_argument("--notes", dest="notes_opt", help="Optional path to narrative notes JSON")
    single.add_argument("-o", "--output", help="Output HTML path (writes stdout if omitted)")

    comp = subparsers.add_parser("compare", help="Render a side-by-side comparison of 2+ BRFs")
    comp.add_argument("input_pos", nargs="?", help="Path to comparison JSON file")
    comp.add_argument("--input", dest="input_opt", help="Path to comparison JSON file")
    comp.add_argument(
        "--pair",
        action="append",
        nargs=2,
        metavar=("CALC_JSON", "NOTES_JSON"),
        help="Add a (calc.json, notes.json) pair to compare (repeat 2+ times)",
    )
    comp.add_argument("--title", default="Jämförelse av bostadsrättsföreningar")
    comp.add_argument("--summary", default="")
    comp.add_argument("-o", "--output", help="Output HTML path (writes stdout if omitted)")

    args = parser.parse_args(raw_args)

    if args.mode == "single":
        calc_path = args.calc_opt or args.calc_pos
        if not calc_path:
            parser.error("single mode requires a calc JSON path (--calc or positional)")
        notes_path = args.notes_opt or args.notes_pos
        calc = load_json(calc_path)
        notes = load_json(notes_path) if notes_path else {}
        html_out = render_single_report(calc, notes)
    else:
        input_path = args.input_opt or args.input_pos
        if input_path:
            payload = load_json(input_path)
            items = payload["items"] if isinstance(payload, dict) else payload
            title = payload.get("title", args.title) if isinstance(payload, dict) else args.title
            summary = payload.get("summary", args.summary) if isinstance(payload, dict) else args.summary
        elif args.pair:
            items = [{"calc": load_json(c), "notes": load_json(n)} for c, n in args.pair]
            title = args.title
            summary = args.summary
        else:
            parser.error("compare mode requires --input <comparison.json> or at least two --pair arguments")
        if len(items) < 2:
            parser.error("compare mode requires at least 2 föreningar")
        html_out = render_comparison_report(items, title=title, summary=summary)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(html_out, encoding="utf-8")
    else:
        sys.stdout.write(html_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
