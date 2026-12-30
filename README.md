# BRF Check Skill & MCP Plugin

An open AI agent skill and stateless remote MCP calculator for analyzing Swedish housing cooperative (*bostadsrättsförening* / BRF) annual reports (*årsredovisningar*) directly in **Claude**, **ChatGPT**, **Google Gemini**, and any `SKILL.md`- or MCP-compatible agent.

- Website & install guide: **[https://brfcheck.se](https://brfcheck.se)**
- Public stateless MCP endpoint (Streamable HTTP, no auth required): `https://mcp.brfcheck.se/mcp`

## What It Does

- Evaluates a BRF's PDF *årsredovisning* against **Swedbank's and Sparbankerna's 6 criteria** and assigns a deterministic grade from **A+ to C** via the `rate_brf` MCP tool (with exact inline fallback formulas when no MCP server is attached).
- Handles Swedish BRF accounting traps: mixed `kr`/`tkr` tables, short-term vs long-term credit-institution loans, one-off items (*engångsposter*) vs recurring savings, missing maintenance-plan end years (including hypothetical grade), extraordinary amortization, and mandatory fee reconciliation.
- Computes **cash-flow risk metrics** (*operativt kassaflöde/m²*, *likviditetsreserv i månader*, *amorteringsgrad*, *nyupplåningsgrad*) without altering the Swedbank grade.
- Compares two or more föreningar side by side via `compare_brfs`.
- Offers an optional **personal mortgage & rate stress-test follow-up** via `calculate_mortgage` (+1 % and +2 % interest rate scenarios) using Sweden's mortgage rules in force from April 1, 2026 (90 % LTV cap, removed debt-to-income surcharge, 2 % above 70 % LTV, 1 % above 50 % up to 70 % LTV).

## Install

### Claude.ai / Claude Desktop / Cowork (One-Click Official Directory)

Install directly from the **[Claude Plugin Directory](https://claude.ai/customize/plugins/id/b91a71ec-ef2e-4708-835e-b1642a0cf228%40anthropic-plugin-directory)**.

### Agent Skills CLI (Claude Code, Antigravity, Codex, Gemini CLI, Cursor)

```bash
npx skills add helun/brfcheck-skill
```

### Claude Code Plugin

```text
/plugin install brf-check --marketplace helun/brfcheck-skill
```

### Gemini CLI Extension

```bash
gemini extensions install https://github.com/helun/brfcheck-skill
```

### Remote MCP Server (Any MCP Client)

Connect any Streamable HTTP MCP client directly with zero authentication:

```text
https://mcp.brfcheck.se/mcp
```

Tools exposed (all read-only, stateless, idempotent):
- `rate_brf` — Swedbank 6-criteria grade (A+ to C), KPIs, one-off savings check, amortization, fee reconciliation, routine checks, and warnings.
- `compare_brfs` — Side-by-side comparison of 2–10 Swedish BRFs.
- `calculate_mortgage` — Personal monthly housing cost, amortization under Swedish rules from April 1, 2026, and +1 % / +2 % stress-test scenarios.

### ChatGPT (Projects) & Google Gemini (Gems)

Copy the instructions from [`standalone-prompt.md`](./standalone-prompt.md) (kept under 8 000 characters) or from [brfcheck.se](https://brfcheck.se/#installera) and paste them into a ChatGPT Project or Gemini Gem.

## Repository Contents (v2.0.0)

```text
skills/brf-check/
├── SKILL.md                          # Canonical Agent Skill (agentskills.io)
└── references/
    ├── swedbank-criteria.md          # Detailed criteria, edge cases, Swedish glossary
    └── report-schema.json            # JSON input schema for rate_brf / compare_brfs
standalone-prompt.md                  # Condensed <8 000-char prompt for ChatGPT / Gemini / any chat
.mcp.json                             # Streamable HTTP MCP manifest (OpenAI & Claude Code)
mcp_config.json                       # Antigravity MCP config
plugin.json                           # Antigravity plugin manifest
gemini-extension.json                 # Gemini CLI extension manifest (with httpUrl MCP)
.claude-plugin/                       # Claude Code & Claude Directory plugin manifests
.codex-plugin/                        # OpenAI ChatGPT & Codex plugin manifest
claude-directory/                     # Self-contained Anthropic Claude Directory bundle
assets/logo.svg & assets/logo.png     # Plugin logos
test/fixtures/                        # Anonymized real Swedish BRF annual report JSON fixtures
LICENSE                               # MIT License
```

## Data Handling & Privacy

Your uploaded PDF annual reports stay inside your chosen AI service and are never uploaded to BRF Check. When the optional stateless MCP server (`https://mcp.brfcheck.se/mcp`) is connected, your AI client sends only extracted financial numbers over HTTPS to compute the grade and metrics; the server stores nothing, uses no database, requires no account or API key, and discards inputs immediately after responding.

## Disclaimer

BRF Check is an open analytical aid for reading Swedish BRF annual reports. AI models can misread PDF tables or omit notes. Always verify figures directly against the association's official *årsredovisning* and consult the board or broker before making a purchase decision.
