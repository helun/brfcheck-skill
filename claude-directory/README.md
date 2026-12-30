# BRF Check

BRF Check analyzes Swedish housing cooperative (*bostadsrättsförening* / BRF) annual reports (*årsredovisningar*) directly inside Claude, turning a complex financial PDF into a clear, structured Swedish decision report before you bid on an apartment.

## Install

Install directly from the Claude Directory, or in Claude Code with one step:

```text
/plugin install brf-check --marketplace helun/brfcheck-skill
```

## What BRF Check Evaluates

- **Swedbank and Sparbankerna 6-criteria rating (A+ to C):** Land ownership (*friköpt mark* vs *tomträtt*), K3 accounting (*komponentavskrivning*), annual savings per square meter (threshold 300 kr/m²), 40-year maintenance plan coverage (distinguishing missing plan, plan without stated end year plus hypothetical grade, and plan with end year), debt per square meter residential area (threshold 10 000 kr/m²), and positive accumulated 3-year result.
- **Deterministic MCP calculations:** Connects to the open, stateless BRF Check MCP server (`https://mcp.brfcheck.se/mcp`) offering three strictly read-only tools (`rate_brf`, `compare_brfs`, and `calculate_mortgage`) so grades, KPIs, adjusted savings, and stress tests are computed without LLM rounding errors.
- **One-off item and savings analysis:** Separates recurring operating strength from one-off income or expenses (such as insurance payouts or premise sales) and warns if adjusted savings crosses the 300 kr/m² benchmark.
- **Cash-flow and amortization signals:** Computes operating cash flow per square meter, liquidity reserve in months, extraordinary one-off repayments, planned annual amortization from 5-year debt notes, and mandatory fee reconciliation (base fee plus broadband, electricity, water, and heating supplements).
- **Swedish building and red-flag checks:** Highlights planned fee increases, upcoming major renovations, short-term loan maturity concentration, *oäkta förening* status, *enstegstätad fasad* (1990–2009), and radon checks (1929–1977).
- **Side-by-side comparison and mortgage stress test:** Compares two or more associations in a single table and optionally calculates personal monthly housing cost and +1 % / +2 % interest-rate stress tests under Sweden's mortgage rules effective April 1, 2026 (90 % LTV cap, no debt-to-income surcharge, 2 % above 70 % LTV, 1 % above 50 % up to 70 % LTV).

## How to Use

Attach one or more Swedish BRF annual report PDFs in Claude and ask for a BRF Check analysis or comparison. Follow up with your target purchase price, monthly fee, down payment, and interest rate for a personal monthly cost stress test.

## Data Handling and Privacy

This community plugin (v2.0.0) contains only Markdown instructions, reference files, a static logo image, and a connection to the stateless calculation MCP server at `https://mcp.brfcheck.se/mcp`. Your uploaded PDF documents stay inside Claude and are never sent to BRF Check. Only extracted numeric figures are passed to the MCP server for immediate calculation and discarded after the response. No account, API key, cookies, or database storage are used.

For the full methodology, Swedish glossary, and additional formats, visit [brfcheck.se](https://brfcheck.se).

## Disclaimer

Analyses are AI-generated from the document you attach and serve as a structured checklist rather than financial or legal advice. Always verify key figures directly against the association's official *årsredovisning* and confirm open questions with the broker or board before signing.
