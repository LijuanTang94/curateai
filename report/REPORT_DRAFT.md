<!--
报告初稿框架（2026-11-29）。参照老师的 PhenoAge 示例：先讲未经检验的假设；按阶段讲在哪里坏；报误差、代码工具使用率、沉默失败率、敏感性探针；负面结果照实写。最多 2 页，七节，按新评分表。
- 数字都来自 PROJECT_LOG 9z–9zd 和 analysis/，改数字前先核对来源
- [TBD] = 等标注结果或两人决定；定稿前全部清掉
- 正文目标约 900–1,000 词 + 表 1 + 图 1；超了先删 Accomplishments 里的次要指标
- 排版：A4、1 英寸边距、11 号字。`pandoc report/REPORT_DRAFT.md -s -V papersize=a4 -V geometry:margin=1in -V fontsize=11pt -H report/pdf_header.tex -o report.tex`，再用 tectonic 编译；改完要确认仍是两页
- 分工：Problem、主结果、对照、Significance 初稿 Lijuan；9.4/9.5 那段和 Next steps Yuemeng；Contributions 各写各的
-->

# Can an Agent Reproduce a Hand-Curated Scientific Database? Field-Level Agreement Between an LLM Agent and DrugAge

## Team members

Lijuan Tang, Yuemeng Zheng

## Contributions

<!-- 和 README 的分工表一致，交之前把"进行中"改掉 -->

**Lijuan Tang**: research question and design; data pipeline; the single-call pipeline and the tool-using agent; all dev and test runs; scoring rules, baselines, controls and probes; the annotation guide and web bench; annotation; report and slides.

**Yuemeng Zheng**: design and code review (found the dev truncation, the asymmetric time budgets and the unsandboxed Python tool); clean-checkout reproduction fixes; run-behaviour, cost and sensitivity analyses and the accuracy–cost figure; annotation, including the rules adopted as guide 9b.10–16 and the scorer and DrugAge issues found while labeling; report and slides.

Both authors used Claude Code as a working assistant; details are in the README.

## Problem

DrugAge is a hand-curated database of lifespan-extending compounds: experts read each paper and record the compound, species, strain, dose, sex and percent change in average and maximum lifespan. Automating such curation assumes that an agent that finds the right passage reports the right value, yet a language model's wrong numbers look as precise as its right ones. We ask:

> On 150 randomly sampled DrugAge entries with open-access source papers, how much lower is an LLM's agreement with the curated database on quantitative lifespan fields than on categorical fields, and does a tool-using agent that navigates the paper itself narrow or widen that gap compared with reading the full text at once?

**Setup.** 150 test entries from 97 open-access papers, drawn at random (DrugAge 2024-11, seed 7380, at most 3 per paper), plus 30 dev entries for tuning. The agent sees only the paper and its supplements. All use Claude Sonnet 5: **FT0** reads the full text in one call, **FT** adds Python and a submit tool, and **NAV** gets only the paper ID plus tools to list, open and search sections (FT, NAV: 40 tool calls, 600 s per paper). Every number must quote its evidence; a check returns unmatched numbers once.

**Scoring.** Each field is matched on the entry's other fields, so a wrong dose counts against the dose only; numbers have a tolerance of 0.5 points. When the agent lists several values, its own main experiment is scored, chosen without the answer. 25 entries (17%) share every recorded field with another entry from the same paper, so for these any matching value counts. All rules were frozen before the test set was scored once.

## Accomplishments

**The asymmetry holds; navigating did not help** (Table 1). In every condition, numeric fields (average and maximum lifespan, n = 214) were 22–25 points below categorical fields (compound and species, n = 300): FT0 60% vs 85%, difference −24.9 points (95% paired bootstrap CI −33.0 to −17.4). NAV and FT did not differ (numeric −3.3 points, −11.8 to +4.5).


**The tool-using agents lost mainly to the time limit, not to reading.** FT0 scored higher than FT (numeric −10.7, −18.8 to −3.8), but FT and NAV timed out on 10 and 11 papers, whose 25 and 28 entries count as not found. On the 84 papers all three finished, numeric agreement was 62%, 60% and 57%. FT0 had no comparable time limit, so this compares whole pipelines, not the Python tool alone. <!-- Yuemeng 的 9.4/9.5 段落和图放这里：第一次提交代替超时后 FT − FT0 缩到 −4.2（−9.6 到 +0.4）；准确率和开销 -->

<!-- 表 1：从 analysis/test_scores/eval_*.txt 取；篇幅不够时用图 1 代替 -->

| Field | FT0 | FT | NAV | regex |
|------------------------|--------------|--------------|--------------|------|
| Compound | 93% | 80% | 77% | – |
| Species | 76% | 62% | 59% | 37% |
| Dosage | 75% | 61% | 58% | 35% |
| Avg lifespan (n = 149) | 58% (47–68) | 46% (36–57) | 45% (35–56) | 2% |
| Max lifespan (n = 65) | 65% (49–79) | 55% (39–72) | 48% (31–65) | 0% |

: Agreement with DrugAge on 150 test entries (primary scoring; 95% CI by paper bootstrap).

**Controls behave as they should.** Given the wrong paper, agreement was 0% on every field. With every number masked, 1 of 4,390 rows gave a lifespan number. With the gold number edited in the paper, the original never reappeared (0/9) and the edit did in 15 of 16 completed runs.

**Passing the evidence check is not the same as being right.** About a third of first submissions were sent back, and most fixed rows passed by changing the quote, not the number (FT 83 of 121, NAV 120 of 157). Wrong numbers were close (median error 2–3 points), and half or more stated no uncertainty.

**Why the numbers disagree.** Two annotators independently labelled the 99 cells where the agent's number disagreed with DrugAge, agreeing on 70 categories (κ 0.64) and 67 fault assignments (κ 0.56) before discussion. Only 4 were the agent's error (three at reporting, one at computing). The database accounted for 42, 14 of them unstated averages over replicates; our scoring rules for 25; the paper contradicted itself in 3; and 25 could not be assigned, 12 because the supplement was missing or truncated in our input. In an audit of 20 cells scored correct, both annotators confirmed all 20 (19/20 before discussion).

**Exploratory checks after the frozen scoring shrink the gap but do not remove it.** For FT0, a 10-point tolerance gives −16.9 (−23.6 to −10.7); counting the numeric cells traced to DrugAge's recording or our scorer, −19.2 (−27.0 to −12.1; −15.5 if any replicate counts, both one-sided); scoring both sides as leniently as the categorical rule, −16.7 (−24.3 to −10.0). The categorical score largely measures finding the experiment (a found entry's species is right by construction); on found entries, numbers were right about 80% of the time.

<!-- 报告不放图（新评分表不要求图，两页含图表）；field_accuracy_sample.png（scripts/plot_fields.py）和 accuracy_cost_sample.png 用在 slides 里 -->

<!-- 局限：来源 PROJECT_LOG 9y、9zc、9zi；标注数字来自 annotation/annotation_stats.md -->

**Limitations.** We measure agreement with DrugAge, not correctness. Some numbers were never in the input (missing or truncated supplements, tables garbled in PDF conversion, values only in figures). The evidence check ignores sign and cannot detect omissions. The Python tool was not isolated, though none of its 527 calls touched the repository, the gold data or the network. Each condition ran once with one model.

## Significance

<!-- [TBD: 定稿时根据标注结果改写] -->

For automated curation, the field that matters most is the one an agent gets wrong most often, with small, unflagged errors that would pass into a database unnoticed. Tools and navigation did not change that; the binding constraints were time and an evidence check that changing the quote can satisfy. Yet where the agent disagreed with DrugAge, the database's own recording explained 42 of 99 cells and the agent 4; correcting for that still leaves numbers 15 to 19 points behind names, which matters for anyone using DrugAge as ground truth.

## Next steps

<!-- Yuemeng 起草；来源 PROJECT_LOG 9zc、局限 -->

- Sandbox the Python tool, and replace the heuristic check with one that matches each row to its experiment and checks sign and full dose.
- Give the agent the survival-curve figures and a richer search, repeat runs, and go beyond the open-access subset (more *C. elegans* than DrugAge, 58% vs 46%).
