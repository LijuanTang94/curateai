<!-- Build: pandoc report/REPORT_DRAFT.md -s -V papersize=a4 -V geometry:margin=1in -V fontsize=11pt -H report/pdf_header.tex -o report.tex, then tectonic report.tex. Must stay at 2 pages. -->

# Can an Agent Reproduce a Hand-Curated Scientific Database? Field-Level Agreement Between an LLM Agent and DrugAge

## Team members

Lijuan Tang, Yuemeng Zheng. Code and data: <https://github.com/LijuanTang94/curateai>

## Contributions

**Lijuan Tang**: research question and design; data pipeline; the single-call pipeline and the tool-using agent; all dev and test runs; scoring rules, baselines, controls and probes; the annotation guide and web bench; annotation; report and slides.

**Yuemeng Zheng**: design and code review (found the dev truncation, the asymmetric time budgets and the unsandboxed Python tool); clean-checkout reproduction fixes; run-behaviour, cost and sensitivity analyses and the accuracy–cost figure; annotation, including the rules adopted as guide 9b.10–16 and the scorer and DrugAge issues found while labeling; report and slides.

Both authors used Claude Code as a working assistant; details are in the README.

## Problem

DrugAge [1] is a hand-curated database of lifespan-extending compounds: experts read each paper and record the compound, species, strain, dose, sex and percent change in average and maximum lifespan. Automating it assumes an agent that finds the right passage reports the right value, yet a language model's wrong numbers look as precise as its right ones. We ask:

> On 150 randomly sampled DrugAge entries with open-access source papers, how much lower is an LLM's agreement with the curated database on quantitative lifespan fields than on categorical fields, and does a tool-using agent that navigates the paper itself narrow or widen that gap compared with reading the full text at once?

**Setup.** 150 test entries from 97 open-access papers, drawn at random (DrugAge 2024-11, seed 7380, at most 3 per paper), plus 30 dev entries for tuning. The agent sees only the paper and its supplements. All use Claude Sonnet 5: **FT0** reads the full text in one call, **FT** adds Python and a submit tool, and **NAV** gets only the paper ID plus tools to list, open and search sections (FT, NAV: 40 tool calls, 600 s per paper). Numbers must quote their evidence; a check returns unmatched ones once.

**Scoring.** Of the seven fields, we compare the clearest of each kind: compound and species (names) against average and maximum lifespan (numbers); this choice was fixed before the test (dose mixes number and unit, sex is mostly unrecorded, 96 of 150 test entries, and strain names vary). Each field is scored on the agent's rows matching the entry's other fields, so a wrong dose scores as wrong and fields needing the dose to find their row as not found. Numbers have a 0.5-point tolerance. When the agent lists several values, its own main experiment is scored, chosen without the answer. 25 entries (17%) match another entry of their paper on every field, so any matching value counts. Rules (`EVAL_RULES.md`; reasons in `PROJECT_LOG.md`) were frozen before scoring the test set once.

## Accomplishments

**The asymmetry holds; we found no clear evidence that tools narrowed it** (Table 1). In every condition, numeric fields (average and maximum lifespan, n = 214) were 22–25 points below categorical fields (compound and species, n = 300): FT0 60% vs 85%, difference −24.9 points (95% paired bootstrap CI −33.0 to −17.4). NAV and FT showed no clear difference (numeric −3.3, −11.8 to +4.5); we did not test the difference between gaps.

**Timeouts explain much of the tool agents' lower scores.** FT0 scored higher than FT (numeric −10.7, −18.8 to −3.8), but FT and NAV timed out on 10 and 11 papers (25 and 28 entries). On the 84 papers all three finished, numbers were 62%, 60%, 57%. Budgets differed (FT0 1,800 s per call; FT, NAV 600 s per run), so FT0 vs FT compares pipelines, not Python alone.

| Field | FT0 | FT | NAV | regex |
|--------------------|--------------|--------------|--------------|----------|
| Compound | 93% | 80% | 77% | – |
| Species | 76% | 62% | 59% | 37% |
| Dosage | 75% | 61% | 58% | 35% |
| Sex / strain | 76% / 72% | 62% / 58% | 59% / 57% | 37% / 0% |
| Avg lifespan (n = 149) | 58% (47–68) | 46% (36–57) | 45% (35–56) | 2% |
| Max lifespan (n = 65) | 65% (49–79) | 55% (39–72) | 48% (31–65) | 0% |

: Agreement with DrugAge, 150 test entries (primary scoring; paper-bootstrap 95% CI).

**Answers depend strongly on the paper given.** With the wrong paper, FT0 scored 0% on all fields. With numbers masked, 1 of 4,390 FT0 rows gave a lifespan number. With gold edited, FT and NAV never gave the original (0/9) and followed it in 15/16 completed runs.

**Passing the evidence check is not the same as being right.** A third of first submissions were sent back; most fixed rows passed by changing the quote, not the number (FT 83 of 121, NAV 120 of 157). Numbers that disagreed with DrugAge were close (median 2–3 points), and half or more stated no uncertainty.

**Why the numbers disagree: a hand check against the papers.** Scores alone cannot separate agent errors from DrugAge's recording or our scorer, so after scoring we went back to the papers. Of 642 lifespan values the agent matched 331 and did not find 224 (91 timeouts, 116 failed our matching, 16 not in the input, 1 omitted). Both annotators independently labelled the other 87 (59 a different number, 28 "not reported") and 12 given where DrugAge has none, following a written guide after a practice round on dev (κ before discussion 0.64 category, 0.56 fault). Of these 99, 4 were clearly the agent's error (3 reporting, 1 computing); DrugAge's recording explained 42 (14 unstated averages over replicates), our scoring rules 25 (9 similar names merged, 7 another experiment picked, 6 truncated past tolerance, 3 ng/mL), the paper itself 3; 25 could not be assigned (12 with a missing or truncated supplement). The 99 exclude matched and not-found values, so 4 of 99 is not an error rate. An audit of 20 answers scored correct confirmed all 20.

**Exploratory checks after the frozen scoring shrink the gap but do not remove it.** For FT0, a 10-point tolerance gives −16.9 (−23.6 to −10.7); counting cells traced to DrugAge's recording or our scorer, −19.2 (−27.0 to −12.1; −15.5 if any replicate counts, both one-sided); scoring both sides leniently, −16.7 (−24.3 to −10.0). Names mostly measure finding the experiment (a found entry's species is right by design); found entries' numbers were ~80% right.

**Limitations.** We measure agreement with DrugAge, not correctness. Some numbers were never in the input (missing or truncated supplements, tables garbled in PDF conversion, values only in figures). The evidence check ignores sign and omissions. Python was not sandboxed, though none of its 527 calls touched the repository, gold data or network. One model; FT0 ran once. Across three FT and NAV runs, 3.1% of field outcomes differed (9.5% counting timeouts).

## Significance

For automated curation, numeric fields agree least with a curated database, and quietly: close and rarely flagged. That is not the agent erring most on numbers. Agreement with DrugAge, correctness against the paper and agent error differ: against the papers, the agent clearly caused 4 of 99 numeric disagreements. Numbers still trail names by 15 to 19 points after exploratory corrections, with no clear evidence tools narrowed it.

**Next steps.** Sandbox the Python tool; check each row against its experiment, sign and full dose; add survival-curve figures and richer search; go beyond open access (58% vs 46% *C. elegans*).

```{=latex}
\footnotesize
```

**Reference.** [1] Barardo D, et al. The DrugAge database of aging-related drugs. *Aging Cell* 2017;16:594–597.
