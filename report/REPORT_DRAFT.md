<!-- Build: pandoc report/REPORT_DRAFT.md -s -V papersize=a4 -V geometry:margin=1in -V fontsize=11pt -H report/pdf_header.tex -o report.tex, then tectonic report.tex. Must stay at 2 pages. -->

# Can an Agent Reproduce a Hand-Curated Scientific Database? Field-Level Agreement Between an LLM Agent and DrugAge

## Team members

Lijuan Tang, Yuemeng Zheng. Code and data: <https://github.com/LijuanTang94/curateai>

## Contributions

**Lijuan Tang**: research question and design; data pipeline; the single-call pipeline and the tool-using agent; all dev and test runs; scoring rules, baselines, controls and probes; the annotation guide and web bench; annotation; report and slides.

**Yuemeng Zheng**: design and code review (found the dev truncation, the asymmetric time budgets and the unsandboxed Python tool); clean-checkout reproduction fixes; run-behaviour, cost and sensitivity analyses and the accuracy–cost figure; annotation, including the rules adopted as guide 9b.10–16 and the scorer and DrugAge issues found while labeling; report and slides.

Both authors used Claude Code as a working assistant; details are in the README.

## Problem

DrugAge [1] is a hand-curated database of lifespan-extending compounds: experts read each paper and record the compound, species, strain, dose, sex and percent change in average and maximum lifespan. Automating such curation assumes that an agent that finds the right passage reports the right value, yet a language model's wrong numbers look as precise as its right ones. We ask:

> On 150 randomly sampled DrugAge entries with open-access source papers, how much lower is an LLM's agreement with the curated database on quantitative lifespan fields than on categorical fields, and does a tool-using agent that navigates the paper itself narrow or widen that gap compared with reading the full text at once?

**Setup.** 150 test entries from 97 open-access papers, drawn at random (DrugAge 2024-11, seed 7380, at most 3 per paper), plus 30 dev entries for tuning. The agent sees only the paper and its supplements. All use Claude Sonnet 5: **FT0** reads the full text in one call, **FT** adds Python and a submit tool, and **NAV** gets only the paper ID plus tools to list, open and search sections (FT, NAV: 40 tool calls, 600 s per paper). Every number must quote its evidence; a check returns unmatched numbers once.

**Scoring.** Of the seven fields, we compare the clearest of each kind: compound and species (names) against average and maximum lifespan (numbers); dose mixes number and unit, sex is "unknown" in 96 of 150 entries, and strain names vary. Each field is scored on the agent's rows matching the entry's other fields, so a wrong dose scores as wrong and fields needing the dose to find their row as not found. Numbers have a 0.5-point tolerance. When the agent lists several values, its own main experiment is scored, chosen without the answer. 25 entries (17%) match another entry of the same paper on every recorded field, so any matching value counts. Rules (`EVAL_RULES.md`; reasons in `PROJECT_LOG.md`) were frozen before scoring the test set once.

## Accomplishments

**The asymmetry holds; navigating did not help** (Table 1). In every condition, numeric fields (average and maximum lifespan, n = 214) were 22–25 points below categorical fields (compound and species, n = 300): FT0 60% vs 85%, difference −24.9 points (95% paired bootstrap CI −33.0 to −17.4). NAV and FT did not differ (numeric −3.3, −11.8 to +4.5).

**The tool-using agents lost mainly to the time limit, not to reading.** FT0 scored higher than FT (numeric −10.7, −18.8 to −3.8), but FT and NAV timed out on 10 and 11 papers (25 and 28 entries, all not found). On the 84 papers all three finished, numbers were 62%, 60% and 57%. FT0 had no comparable time limit, so this compares pipelines, not the Python tool.

| Field | FT0 | FT | NAV | regex |
|--------------------|--------------|--------------|--------------|----------|
| Compound | 93% | 80% | 77% | – |
| Species | 76% | 62% | 59% | 37% |
| Dosage | 75% | 61% | 58% | 35% |
| Sex / strain | 76% / 72% | 62% / 58% | 59% / 57% | 37% / 0% |
| Avg lifespan (n = 149) | 58% (47–68) | 46% (36–57) | 45% (35–56) | 2% |
| Max lifespan (n = 65) | 65% (49–79) | 55% (39–72) | 48% (31–65) | 0% |

: Agreement with DrugAge, 150 test entries (primary scoring; paper-bootstrap 95% CI).

**Controls behave as they should.** Given the wrong paper, FT0 scored 0% on every field. With every number masked, 1 of 4,390 FT0 rows gave a lifespan number. With the gold number edited, FT and NAV never gave the original (0/9) and followed it in 15/16 completed runs.

**Passing the evidence check is not the same as being right.** About a third of first submissions were sent back, and most fixed rows passed by changing the quote, not the number (FT 83 of 121, NAV 120 of 157). Wrong numbers were close (median error 2–3 points), and half or more stated no uncertainty.

**Why the numbers disagree.** We read every miss and mismatch against the paper by hand. Of 642 lifespan values, the agent matched 331 and did not find 224 (91 timed out, 116 failed our matching, 16 not in the input, 1 omitted). Two annotators independently labelled the other 87 (59 a different number, 28 "not reported") and 12 given where DrugAge has none: 99 answers (κ 0.64 category, 0.56 fault, before discussion). Only 4 were the agent's error (3 reporting, 1 computing). The database accounted for 42, 14 of them unstated averages over replicates; our scoring rules for 25 (9 similar names merged, 7 another experiment picked, 6 truncated past tolerance, 3 ng/mL); the paper itself in 3; and 25 could not be assigned, 12 because the supplement was missing or truncated. An audit of 20 answers scored correct confirmed all 20.

**Exploratory checks after the frozen scoring shrink the gap but do not remove it.** For FT0, a 10-point tolerance gives −16.9 (−23.6 to −10.7); counting the numeric cells traced to DrugAge's recording or our scorer, −19.2 (−27.0 to −12.1; −15.5 if any replicate counts, both one-sided); scoring both sides as leniently as the categorical rule, −16.7 (−24.3 to −10.0). The categorical score mostly measures finding the experiment (a found entry's species is right by design); found entries' numbers were ~80% right.

**Limitations.** We measure agreement with DrugAge, not correctness. Some numbers were never in the input (missing or truncated supplements, tables garbled in PDF conversion, values only in figures). The evidence check ignores sign and cannot detect omissions. The Python tool was not isolated, though none of its 527 calls touched the repository, the gold data or the network. One model; FT0 ran once. Across three runs of FT and NAV, 3.1% of field outcomes differed at least once (95% CI 1.7–4.8%), 9.5% counting timeouts.

## Significance

For automated curation, the field that matters most is the one an agent gets wrong most often, with small, unflagged errors that would pass into a database unnoticed. Tools and navigation did not change that; the binding constraints were time and an evidence check that changing the quote can satisfy. Yet where the agent disagreed with DrugAge, the database's own recording explained 42 of 99 cases and the agent 4; correcting for that still leaves numbers 15 to 19 points behind names, which matters for anyone using DrugAge as ground truth.

**Next steps.** Sandbox the Python tool, and replace the heuristic check with one that matches each row to its experiment and checks sign and full dose. Give the agent the survival-curve figures and a richer search, and go beyond the open-access subset (58% vs 46% *C. elegans*).

```{=latex}
\footnotesize
```

**Reference.** [1] Barardo D, et al. The DrugAge database of aging-related drugs. *Aging Cell* 2017;16:594–597.
