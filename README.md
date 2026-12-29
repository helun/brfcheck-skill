# BRF Check Skill

An open AI agent skill, deterministic Python calculator, and standalone HTML report generator for analyzing Swedish housing cooperative (*bostadsrättsförening* / BRF) annual reports (*årsredovisningar*) directly in **Claude**, **ChatGPT**, **Google Gemini**, and any `SKILL.md`-compatible agent.

Website & install guide: **[https://brfcheck.se](https://brfcheck.se)**

## What It Does

- Evaluates a BRF's PDF *årsredovisning* against **Swedbank's and Sparbankerna's 6 criteria** and assigns a grade from **A+ to C** (with exact zero-dependency calculations in `brf_calc.py`).
- Handles Swedish BRF accounting traps: mixed `kr`/`tkr` tables, short-term vs long-term credit-institution loans, one-off items (*engångsposter*) vs recurring savings, missing maintenance-plan end years, extraordinary amortization, and mandatory fee reconciliation.
- Computes **cash-flow risk metrics** (*operativt kassaflöde/m²*, *likviditetsreserv i månader*, *amorteringsgrad*, *nyupplåningsgrad*) without altering the Swedbank grade.
- Generates a self-contained, A4 print-ready **HTML report** (single BRF or side-by-side comparison) with light/dark mode and strict HTML escaping via `render_report.py`.
- Offers an optional **personal mortgage & rate stress-test follow-up** (+1 % and +2 % interest rate scenarios) using Sweden's mortgage rules in force from April 1, 2026 (90 % LTV cap, removed debt-to-income surcharge, 2 % above 70 % LTV, 1 % above 50 % up to 70 % LTV).

## Install

### Agent Skills CLI (Claude Code, Antigravity, Codex, Gemini CLI, Cursor)

```bash
npx skills add helun/brfcheck-skill
```

### Claude Code Plugin

```text
/plugin marketplace add helun/brfcheck-skill
/plugin install brf-check@brfcheck
```

### Claude.ai / Claude Desktop / Cowork (One-Click Official Directory)

Install directly from the **[Claude Plugin Directory](https://claude.ai/customize/plugins/id/b91a71ec-ef2e-4708-835e-b1642a0cf228%40anthropic-plugin-directory)**.

*(Want the bundled Python calculator and standalone A4 HTML report generator in Claude.ai / Claude Desktop? Download `brf-check-skill.zip` from [brfcheck.se](https://brfcheck.se/#installera) and upload it under **Customize → Skills**.)*

### Gemini CLI Extension

```bash
gemini extensions install https://github.com/helun/brfcheck-skill
```

### ChatGPT (Projects) & Google Gemini (Gems)

Copy the instructions from [`standalone-prompt.md`](./standalone-prompt.md) (kept under 8 000 characters) or from [brfcheck.se](https://brfcheck.se/#installera) and paste them into a ChatGPT Project or Gemini Gem.

## Repository Contents (v1.2.0)

```text
skills/brf-check/
├── SKILL.md                          # Canonical Agent Skill (agentskills.io)
├── assets/
│   └── report-template.html          # Standalone A4-printable HTML report template
├── scripts/
│   ├── brf_calc.py                   # Zero-dependency Python 3 rating & mortgage calculator
│   └── render_report.py              # Zero-dependency Python 3 HTML report renderer
└── references/
    ├── swedbank-criteria.md          # Detailed criteria, edge cases, Swedish glossary
    └── report-schema.json            # JSON input schema for brf_calc.py
standalone-prompt.md                  # Condensed <8 000-char prompt for ChatGPT / Gemini / any chat
plugin.json                           # Antigravity plugin manifest
gemini-extension.json                 # Gemini CLI extension manifest
.claude-plugin/                       # Claude Code & Claude Directory plugin manifests
.codex-plugin/                        # OpenAI ChatGPT & Codex plugin manifest
assets/logo.svg & assets/logo.png     # Plugin logos
test/                                 # Zero-dependency Python unittest suite + real BRF fixtures
LICENSE                               # MIT License
```

## Data Handling & Privacy

BRF Check runs entirely inside your chosen AI environment using local Python standard-library scripts (`brf_calc.py` and `render_report.py`). It makes **no network requests**, requires **no API keys or accounts**, and never sends your uploaded PDF annual reports to BRF Check servers.

## Running Tests

Requires Python 3 (standard library only, no packages to install):

```bash
python3 -m unittest discover -s test -v
```

## Disclaimer

BRF Check is an open analytical aid for reading Swedish BRF annual reports. AI models can misread PDF tables or omit notes. Always verify figures directly against the association's official *årsredovisning* and consult the board or broker before making a purchase decision.
