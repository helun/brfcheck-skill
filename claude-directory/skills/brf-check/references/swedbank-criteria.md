# Swedbank & Sparbankerna Criteria, Swedish Mortgage Law (2026), Edge Cases & Glossary

Reference companion for `SKILL.md`. Load when checking edge cases, citing Swedish mortgage law, explaining BRF financial concepts, or resolving ambiguous annual report structures.

## 1. The 6 Swedbank & Sparbankerna Rating Criteria

BRF Check's rating model is based on Swedbank's and Sparbankerna's public checklist for buying a *bostadsrätt*, the same fundamental checks Swedish banks use when assessing a förening's finances.

| # | Criterion | Pass Threshold | Why It Matters |
|---|---|---|---|
| 1 | **Friköpt mark** | No *tomträtt* (`hasGroundlease = false`) | If the förening leases the land (*tomträtt*), the *tomträttsavgäld* is renegotiated every 10–20 years and can jump sharply, forcing higher member fees. |
| 2 | **Redovisning enligt K3** | `accountingRuleset = "K3"` | K3 (*komponentavskrivning*) depreciates roof, facade, pipes, etc. over their actual lifespans, giving a realistic view of future maintenance. K2 uses flat long depreciation periods (up to 100 years) that can mask major upcoming maintenance costs. |
| 3 | **Sparande** | `>= 300 kr/m²` (stated value) | Measures how much the förening sets aside annually for future renovations (`(resultat + avskrivningar + planerat underhåll) / totalyta`). Below 200–300 kr/m², major renovations tend to require fee shocks or new loans. |
| 4 | **Underhållsplan** | Covers `>= reportYear + 40` | A documented long-term plan (40+ years ahead from the report year) prevents sudden financial surprises when roofs, facades, elevators, or pipes reach end of life. |
| 5 | **Belåning** | `<= 10 000 kr/m²` living area | High debt per m² *bostadsrättsyta* makes member fees vulnerable to rising interest rates. |
| 6 | **Positivt 3-årsresultat** | Sum of latest 3 years' *resultat efter finansiella poster* `> 0` | Persistent losses indicate fees are set too low relative to costs and depreciation, building up future fee-increase pressure. Requires at least 3 years in *flerårsöversikt*. |

### Grade Tiers (Unchanged)

| Grade | Label (Swedish) | Requirements |
|---|---|---|
| **A+** | Utmärkt ekonomi | All 6 criteria + debt `<= 6 000 kr/m²` + *belåningsgrad* `<= 20 %` + non-negative *balanserat resultat* (`>= 0`) |
| **A** | Mycket bra ekonomi | All 6 criteria |
| **B+** | Bra ekonomi | At least 3 of 6 criteria + debt `<= 10 000 kr/m²` + *sparande* `>= 250 kr/m²` + *belåningsgrad* `<= 25 %` |
| **B** | Godkänd ekonomi | At least 3 of 6 criteria |
| **C** | Svag ekonomi | Fewer than 3 of 6 criteria |

---

## 2. Cash-Flow Metrics & Risk Thresholds

Cash-flow metrics are **never** part of the A+–C grade, but they frequently expose liquidity problems that accounting profit hides.

| Metric | Formula | Bra | OK | Svagt | Dåligt / Kritiskt |
|---|---|---|---|---|---|
| **Operativt kassaflöde/m²** | `totalOperatingCashFlow / residentialAreaSqm` | `> 200 kr/m²` | `0–200 kr/m²` | `-200–0 kr/m²` | `< -200 kr/m²` (negative factor) |
| **Likviditetsreserv** | `closingBalance / (totalOperatingExpenses / 12)` | `> 6 mån` | `3–6 mån` | `1–3 mån` | `< 1 mån` (negative factor) |
| **Likvida medel/m²** | `closingBalance / residentialAreaSqm` | Context-dependent | — | — | Very low cash buffer |
| **Amorteringsgrad** | `abs(loanRepayment) / totalDebt * 100` | `> 2 %` | `1–2 %` | `0,5–1 %` | `< 0,5 %` (negative factor when debt > 0) |
| **Nyupplåningsgrad** | `(newLoans - abs(loanRepayment)) / totalDebt * 100` | `< 0 %` (shrinking debt) | `0–5 %` | — | `> 5 %` (negative factor: growing debt) |

---

## 3. Swedish Mortgage Rules (Gäller från 1 april 2026)

Source: **Prop. 2025/26:119** (*Utveckling av makrotillsynsområdet*), riksdagsbeslut 4 mars 2026 (bet. 2025/26:FiU36), **lag om begränsning av bostadskrediter**, ikraftträdande **1 april 2026** (ersatte Finansinspektionens tidigare föreskrifter om bolånetak och amorteringskrav).

| Rule | Effective from 2026-04-01 | Notes |
|---|---|---|
| **Bolånetak vid köp** | **90 %** av marknadsvärdet | Minst **10 % kontantinsats** (sänkt från tidigare 15 % / 85 % bolånetak). |
| **Bolånetak vid tilläggslån** | **80 %** av marknadsvärdet | Gäller vid utökning av befintligt bolån (t.ex. renovering). Omvärdering får normalt göras högst vart femte år. |
| **Skärpt amorteringskrav (skuldkvot)** | **Avskaffat** | Tidigare +1 % extra amortering vid bolån över 4,5× bruttoårsinkomst gäller inte längre. |
| **Grundamorteringskrav (belåningsgrad)** | **> 70 %**: 2 %/år · **> 50 % t.o.m. 70 %**: 1 %/år · **<= 50 %**: 0 % | Exakta gränser: vid exakt 70,0 % gäller 1 % (inte 2 %), vid exakt 50,0 % gäller 0 % (inte 1 %). |

Always print the effective date (**gäller från 1 april 2026**) when presenting personal mortgage calculations.

---

## 4. Common Swedish BRF Edge Cases

- **Engångsposter (*oneOffItems*) och sparande/m²:**
  - Beräkna resultat utan engångsposter: `resultat - sum(engångsposter)` (där positiva belopp är engångsintäkter som försäkringsersättning, lokalförsäljning eller vindsförsäljning, och negativa belopp är engångskostnader som skadestånd eller större engångsnedskrivning).
  - Beräkna sparande/m² både med och utan engångsposter enligt standardformeln: `(resultat + avskrivningar + planerat underhåll) / totalyta`.
  - Jämför med rapportens angivna `sparande/kvm` — vissa föreningar rensar redan bort engångsposter och andra inte. Betyget bygger alltid på rapportens angivna värde, men visa det justerade värdet bredvid och varna tydligt om justerat sparande hamnar på andra sidan 300-gränsen.
- **Underhållsplan utan angivet slutår:**
  - Skilj tydligt mellan tre lägen: *"Plan saknas"*, *"Plan finns, slutår anges inte"*, och *"Till år X"*.
  - Båda de två första ger *Ej uppfyllt* för kriterium 4, men när bara slutåret saknas ska rapporten alltid visa vilket betyg föreningen skulle få om planen täcker minst `rapportår + 40`.
- **Engångsamorteringar och skuld om fem år:**
  - En stor engångsamortering (t.ex. efter försäljning av en lokal eller hyresrätt, eller när årets amorteringsgrad överstiger ~10 %) snedvrider årets amorteringsgrad uppåt. Markera den tydligt och visa den löpande amorteringen separat om den går att räkna ut.
  - När lånenoten anger skulden som förfaller senare än fem år / beräknad skuld om fem år (`debtInFiveYears`), beräkna och visa planerad årlig amortering: `(totalDebt - debtInFiveYears) / 5` samt motsvarande procent av total skuld.
- **Årsavgifter och obligatoriska tillägg (`annualMemberFees`):**
  - Många föreningar redovisar *årsavgift bostäder* på en rad och obligatoriska tillägg (*bredband/TV*, *IMD el/vatten/värme*) på egna rader i *Not: Nettoomsättning*. Summera alla obligatoriska avgifter i `annualMemberFees` och stäm av `annualMemberFees / residentialAreaSqm` mot rapportens angivna `årsavgift/m²`. Varna om de avviker med mer än 5 %.
- **Newly built föreningar (*nyproduktion*):** Often receive **C** or **B** because initial debt exceeds 10 000 kr/m² and 3 years of history may not exist yet. Explain this context fairly: maintenance needs are near zero for the first 10–20 years, but interest-rate sensitivity is real.
- **K2 föreningar without *kassaflödesanalys*:** Omit cash-flow metrics and section 6 rather than printing zeros.
- **All loans classified as *kortfristiga skulder*:** Always include short-term credit-institution loans in total debt AND flag the refinancing / interest-rate reset risk.
- **First year of operations:** `openingBalance = 0` and large financing inflows from *insatser* / initial loans. Note that ratios are not comparable to mature föreningar.

---

## 5. Begrepp (Swedish Financial Glossary)

- **Belåning per kvm bostadsyta:** Hur mycket skuld föreningen har per kvadratmeter bostadsyta. Ju lägre belåning, desto mindre påverkas avgifterna av ränteförändringar.
- **Belåningsgrad (föreningens):** Hur stor del av föreningens bokförda tillgångar (främst fastigheten) som är finansierad med lån. Lägre belåningsgrad ger större buffert.
- **Sparande per kvm:** Hur mycket föreningen sparar per kvadratmeter totalyta (`(resultat + avskrivningar + planerat underhåll) / totalyta`) för att klara framtida underhåll utan stora avgiftshöjningar eller nya lån. Riktmärke: minst 200–300 kr/m².
- **Operativt kassaflöde per kvm:** Föreningens faktiska kassaflöde från den löpande verksamheten per kvadratmeter bostadsyta, utan redovisningsmässiga avskrivningar.
- **Likviditetsreserv:** Hur många månaders driftskostnader föreningen kan täcka med sina likvida medel (kassa och bank). Under 1 månad innebär mycket små marginaler.
- **Amorteringsgrad:** Hur stor andel av den totala skulden som föreningen amorterar per år. En välskött belånad förening bör ofta ligga på 1–2 % eller högre i löpande takt.
- **Räntekänslighet:** Visar hur mycket avgifterna behöver höjas (i procent) om räntan på föreningens lån stiger med 1 procentenhet (`total skuld / totala årsavgifter`).
- **K2 / K3-redovisning:** K3 (*komponentavskrivning*) delar upp byggnaden i delar (tak, fasad, stammar osv.) som skrivs av efter sin verkliga livslängd. K2 använder generella långa avskrivningstider (upp till 100 år), vilket kan dölja framtida underhållsbehov.
- **Tomträtt:** Föreningen äger byggnaden men hyr marken av kommunen eller staten mot en årlig *tomträttsavgäld*, som omförhandlas vanligtvis vart 10:e eller 20:e år och kan höjas kraftigt.
- **Årsavgift i procent:** Hur stor andel av föreningens intäkter som kommer från medlemmarnas avgifter. Hyresintäkter från lokaler kan hålla avgiften nere, men skapar vakansrisk.
- **Årsavgift per kvm:** Gör det enkelt att jämföra avgiftsnivån mellan föreningar. Ska spegla totala obligatoriska avgifter inklusive tillägg för bredband, el, vatten och värme.
- **Äkta / oäkta förening:** En äkta BRF använder minst 60 % av fastighetens värde/yta för bostadsrätter till privatpersoner. I en oäkta förening beskattas kapitalvinst vid försäljning med 25 % utan möjlighet till uppskov, och medlemmar kan även få årlig förmånsbeskattning.
- **Enstegstätad fasad:** Riskkonstruktion (vanlig ca 1990–2009) utan luftspalt bakom putsen, där inträngande fukt kan orsaka dolda fukt- och mögelskador.
- **Radon:** Osynlig radioaktiv gas från mark eller byggmaterial som blåbetong (vanlig 1930–1970-talen). Rekommenderat gränsvärde i Sverige är 200 Bq/m³.
