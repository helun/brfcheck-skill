"""Tests for skills/brf-check/scripts/render_report.py."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "skills" / "brf-check" / "scripts"
RENDER_SCRIPT = SCRIPTS_DIR / "render_report.py"

sys.path.insert(0, str(SCRIPTS_DIR))
import brf_calc  # noqa: E402
import render_report  # noqa: E402

from test_brf_calc import make_base_report  # noqa: E402


class TestRenderReport(unittest.TestCase):
    def make_rich_calc_and_notes(self) -> tuple[dict, dict]:
        report = make_base_report()
        report["financialYears"][0]["balanceSheet"]["equityLiabilities"]["longTermLiabilities"]["bankLoans"] = 13_180_000
        # 13 180 000 / 2500 = 5 272 kr/m²
        report["multiYearOverview"][0]["interestRateSensitivity"] = 9.3
        report["financialYears"][0]["incomeStatement"]["oneOffItems"] = [
            {"description": "Försäkringsersättning", "amount": 400_000}
        ]
        report["maintenanceAndInvestments"] = {"hasMaintenancePlan": True, "maintenancePlanUntil": None}
        report["financialYears"][0]["cashFlowStatement"] = {
            "operatingActivities": {"totalOperatingCashFlow": 650_000},
            "investingActivities": {"totalInvestingCashFlow": -200_000},
            "financingActivities": {
                "newLoans": 0,
                "loanRepayment": -1_600_000,
                "extraordinaryLoanRepayment": -1_400_000,
                "extraordinaryLoanRepaymentNote": "Engångsamortering efter lokalförsäljning",
                "totalFinancingCashFlow": -1_600_000,
            },
            "netCashFlow": -1_150_000,
            "openingBalance": 1_450_000,
            "closingBalance": 300_000,
        }
        report["financialYears"][0]["debtSchedule"] = {"debtInFiveYears": 12_180_000}

        calc = brf_calc.rate_report(report)
        notes = {
            "verdict": "Stabil förening med låg belåning, men underhållsplanens slutår saknas och sparandet drivs av en engångspost.",
            "biggestRisk": "Utan försäkringsersättningen faller sparandet till 196 kr/m², under kravgränsen 300 kr/m².",
            "strengths": ["S1", "S2", "S3", "S4", "S5 (ska klippas)"],
            "warnings": ["W1", "W2", "W3", "W4", "W5 (ska klippas)"],
            "questions": [
                "Vilket slutår täcker föreningens underhållsplan?",
                "Planeras avgiftshöjningar nu när engångsposten försvinner?",
                "Har fasaden från 1995 enstegstätad puts?",
            ],
        }
        return calc, notes

    def test_single_report_structure_order_formatting_and_caps(self) -> None:
        calc, notes = self.make_rich_calc_and_notes()
        html_out = render_report.render_single_report(calc, notes)

        # Standalone: zero external URLs in tags/CSS
        self.assertNotRegex(html_out, r'(href|src)=["\']https?://')
        self.assertNotRegex(html_out, r"url\(['\"]?https?://")
        self.assertIn("@media print", html_out)
        self.assertIn("prefers-color-scheme: dark", html_out)

        # Swedish number formatting (NBSP grouping & comma decimals)
        self.assertIn("5\u00a0272\u00a0kr/m²", html_out)
        self.assertIn("9,3\u00a0%", html_out)
        self.assertIn("2,4\u00a0mån", html_out)

        # Max 4 strengths and max 4 warnings enforced
        self.assertIn("S4", html_out)
        self.assertNotIn("S5 (ska klippas)", html_out)
        self.assertIn("W4", html_out)
        self.assertNotIn("W5 (ska klippas)", html_out)

        # Hypothetical grade shown when maintenance plan end year is missing
        self.assertIn("Plan finns, slutår anges inte", html_out)
        self.assertIn("höjs betyget till A+", html_out)

        # Exact 9-section order
        markers = [
            "Brf Exempel 1",
            "Största risken",
            "Årsavgift/m²",
            "Sparande och belåning mot kravgräns",
            "De sex betygskriterierna",
            "Kassaflöde och amortering",
            "Styrkor och varningar",
            "Frågor till mäklare eller styrelse",
            "Föreningen i korthet",
            "Denna analys är AI-genererad",
        ]
        positions = [html_out.index(m) for m in markers]
        self.assertEqual(positions, sorted(positions), f"Sections out of order: {list(zip(markers, positions))}")

        # Status always has inline SVG icon + text
        self.assertIn('class="badge badge--ok"><svg', html_out)
        self.assertIn("<span>Uppfyllt</span>", html_out)
        self.assertIn('class="badge badge--fail"><svg', html_out)
        self.assertIn("<span>Ej uppfyllt</span>", html_out)

    def test_cash_flow_section_omitted_when_absent(self) -> None:
        report = make_base_report()
        calc = brf_calc.rate_report(report)
        html_out = render_report.render_single_report(calc, {"verdict": "En kort slutsats."})
        self.assertNotIn("Kassaflöde och amortering", html_out)
        self.assertIn("Ej redovisad", html_out)

    def test_strict_html_escaping_on_untrusted_pdf_content(self) -> None:
        calc, notes = self.make_rich_calc_and_notes()
        xss = '<script>alert("xss")</script><img src=x onerror="evil()">'
        calc["cooperativeName"] = f"Brf {xss}"
        notes["verdict"] = f"Slutsats {xss}"
        notes["biggestRisk"] = f"Risk {xss}"
        notes["questions"] = [f"Fråga {xss}"]

        html_out = render_report.render_single_report(calc, notes)
        self.assertNotIn("<script>", html_out)
        self.assertNotIn("<img src=x", html_out)
        self.assertIn("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;", html_out)

    def test_comparison_mode_cli(self) -> None:
        calc1, notes1 = self.make_rich_calc_and_notes()
        report2 = make_base_report()
        report2["organizationInfo"]["cooperativeName"] = "Brf Tryggheten 2"
        report2["organizationInfo"]["organizationNumber"] = "769600-0002"
        calc2 = brf_calc.rate_report(report2)
        notes2 = {
            "verdict": "Mycket stark ekonomi som uppfyller samtliga sex kriterier.",
            "biggestRisk": "Kontrollera enstegstätad fasad med tanke på byggår 1995.",
            "questions": ["Är fasaden besiktigad för fukt?"],
        }

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "c1.json").write_text(json.dumps(calc1), encoding="utf-8")
            (p / "n1.json").write_text(json.dumps(notes1), encoding="utf-8")
            (p / "c2.json").write_text(json.dumps(calc2), encoding="utf-8")
            (p / "n2.json").write_text(json.dumps(notes2), encoding="utf-8")
            out_file = p / "compare.html"

            subprocess.run(
                [
                    sys.executable,
                    str(RENDER_SCRIPT),
                    "compare",
                    "--pair",
                    str(p / "c1.json"),
                    str(p / "n1.json"),
                    "--pair",
                    str(p / "c2.json"),
                    str(p / "n2.json"),
                    "-o",
                    str(out_file),
                ],
                check=True,
            )
            html_out = out_file.read_text(encoding="utf-8")
            self.assertIn("Brf Exempel 1", html_out)
            self.assertIn("Brf Tryggheten 2", html_out)
            self.assertIn("Sida vid sida", html_out)
            self.assertNotRegex(html_out, r'(href|src)=["\']https?://')


if __name__ == "__main__":
    unittest.main()
