<!--
报告初稿框架（2026-11-29）。参照老师的 PhenoAge 示例：先讲未经检验的假设；按阶段讲在哪里坏；报误差、代码工具使用率、沉默失败率、敏感性探针；负面结果照实写。最多 2 页，七节，按新评分表。
- 数字都来自 PROJECT_LOG 9z–9zd 和 analysis/，改数字前先核对来源
- [TBD] = 等标注结果或两人决定；定稿前全部清掉
- 正文目标约 900–1,000 词 + 表 1 + 图 1；超了先删 Accomplishments 里的次要指标
- 分工：Problem、主结果、对照、Significance 初稿 Lijuan；9.4/9.5 那段和 Next steps Yuemeng；Contributions 各写各的
-->

# Can an Agent Reproduce a Hand-Curated Scientific Database? Field-Level Agreement Between an LLM Agent and DrugAge

## Team members

Lijuan Tang, Yuemeng Zheng

## Contributions

<!-- 和 README 的分工表一致，交之前把"进行中"改掉 -->

**Lijuan Tang**: research question and design (three conditions, controls, analysis plan); data pipeline (sampling, download, preprocessing, reproducible splits); the single-call pipeline and the tool-using agent (MCP paper server, run scripts); all dev and test runs; scoring rules and code, baselines, controls and probes; test scoring and condition comparisons; annotation tool, guide, web annotation bench and tutorial; [TBD: annotation, report sections, slides].

**Yuemeng Zheng**: review of the design and the agent code (32-point check; found the dev truncation, the asymmetric time budgets and the unsandboxed Python tool); clean-checkout reproduction fixes; run behaviour and cost analysis, first-submission sensitivity analysis, checker-threshold sensitivity and the accuracy–cost figure; [TBD: annotation, report sections, slides].

Both authors used Claude Code as a working assistant; details are in the README.

## Problem

DrugAge is a hand-curated database of lifespan-extending compounds: experts read each paper and record the compound, species, strain, dose, sex, and the percent change in average and maximum lifespan. Automated literature mining is proposed to scale such curation, on the untested assumption that an agent that finds the right passage reports the right value. A language model writes a number that looks right, quoted and to the decimal, and nothing in its output says when it is wrong. The instructor predicted an asymmetry: names nearly right, the numbers that decide whether an intervention works unreliable. We ask:

> On 150 randomly sampled DrugAge entries with open-access source papers, how much lower is an LLM's agreement with the curated database on quantitative lifespan fields than on categorical fields, and does a tool-using agent that navigates the paper itself narrow or widen that gap compared with reading the full text at once?

**Setup.** We drew 150 test entries from 97 open-access papers at random (DrugAge 2024-11; seed 7380; at most 3 per paper), plus a 30-entry dev set for tuning. The agent reads only the paper and its supplements, never the web. All conditions use Claude Sonnet 5: **FT0**, the full text in one call; **FT**, the full text plus Python and a submit tool; **NAV**, only the paper ID, with tools to list, open and search sections (40 tool calls, 600 s per paper for FT and NAV). Each number must quote its evidence; a check sends back numbers it cannot match to the quote once.

**Scoring.** Each field is matched on the entry's other fields, so a wrong dose counts against the dose rather than hiding the entry; numbers have a tolerance of at most 0.5 points. When the agent lists conflicting values, its own main experiment is scored, chosen without looking at the answer. Of the 150 entries, 25 (17%) share every recorded field with another entry from the same paper (DrugAge records treatment timing only for mice), so the database cannot say which experiment they describe; for these, any matching listed value counts. All rules were frozen before the test set was scored, and it was scored once.

## Accomplishments

**The asymmetry holds; navigating did not help** (Table 1). In every condition, numeric fields (average and maximum lifespan, n = 214) were 22–25 points below categorical fields (compound and species, n = 300): FT0 60% vs 85%, difference −24.9 points (95% paired bootstrap CI −33.0 to −17.4). Non-LLM baselines reach at most 2% on numeric fields. NAV and FT did not differ (numeric −3.3 points, −11.8 to +4.5).

<!-- 表 1：从 analysis/test_scores/eval_*.txt 取；篇幅不够时用图 1 代替 -->

| Field | FT0 | FT | NAV | regex |
|---|---|---|---|---|
| Compound | 93% | 80% | 77% | – |
| Species | 76% | 62% | 59% | 37% |
| Dosage | 75% | 61% | 58% | 35% |
| Avg lifespan change (n = 149) | 58% (47–68) | 46% (36–57) | 45% (35–56) | 2% |
| Max lifespan change (n = 65) | 65% (49–79) | 55% (39–72) | 48% (31–65) | 0% |

*Table 1. Agreement with DrugAge on 150 test entries (primary scoring; 95% CI by paper bootstrap).*

**The tool-using agents lost mainly to the time limit, not to reading.** FT0 scored higher than FT (numeric −10.7, −18.8 to −3.8), but FT and NAV timed out on 10 and 11 papers, whose 25 and 28 entries count as not found. On the 84 papers all three finished, numeric agreement was 62%, 60% and 57%. FT0 had no comparable time limit, so this compares whole pipelines, not the Python tool alone. <!-- Yuemeng 的 9.4/9.5 段落和图放这里：第一次提交代替超时后 FT − FT0 缩到 −4.2（−9.6 到 +0.4）；准确率和开销 -->

**Controls behave as they should.** Given the wrong paper, agreement was 0% on every field. With every number masked, 1 of 4,390 rows gave a lifespan number. When the gold number was edited in the paper, the original value never reappeared (0/9), and the edited value appeared in 8 of 8 completed FT and 7 of 8 NAV runs.

**Passing the evidence check is not the same as being right.** About a third of first submissions were sent back, and most fixed rows passed by changing the quote, not the number (FT 83 of 121, NAV 120 of 157). Wrong numbers were close (median error 2–3 points), and half or more carried no stated uncertainty (FT 9 of 18, NAV 11 of 17). When a value had to be computed, the agents almost always ran code (FT 38 of 39, NAV 36 of 39). The check's empirical thresholds did not matter: moving each one step changed the rows sent back by at most 14 per condition.

**Why the numbers disagree.** Two annotators independently labelled the 99 numeric cells where the agent answered but disagreed with DrugAge (44 distinct cells across conditions): error category, whose error it is (agent, database, paper, scoring rule), the first step that failed (locating the passage, reading the value and its condition, computing, or reporting), and whether the paper supports the agent's number. Before discussion they agreed on 70 of 99 categories (κ 0.64) and 67 of 99 fault assignments (κ 0.56); the rest were settled by discussion. Only 4 of the 99 were the agent's error (FT0 0, FT 1, NAV 3): three at the reporting step, such as averaging five replicates into a value the paper never states, and one at computing. The database accounted for 42, 14 of them averages over replicates that DrugAge records as a single experiment without saying so. The frozen scoring rules accounted for 25: compound names matched too loosely or too strictly, gold values rounded beyond the 0.5 tolerance, dose units it could not parse, and a main-answer rule that picked another experiment when the agent had also listed the right one. The paper contradicted itself in 3, and 25 could not be assigned, 12 of them because the supplement holding the number was missing or truncated in the open-access input. The paper supported 66 of the 67 agent numbers checked. Excluding the 8 cells whose DrugAge value neither annotator could find or derive from the paper raises numeric agreement by about 2 points (FT0 62%, FT 51%, NAV 48%). In an audit of 20 numeric cells scored correct, both annotators confirmed all 20 against the paper (agreement 19/20 before discussion).

<!-- 报告不放图（新评分表不要求图，两页含图表）；field_accuracy_sample.png（scripts/plot_fields.py）和 accuracy_cost_sample.png 用在 slides 里 -->

<!-- 局限：来源 PROJECT_LOG 9y、9zc、9zi；标注数字来自 annotation/annotation_stats.md -->

**Limitations.** We measure agreement with DrugAge, not correctness. The database itself contains errors: a sign reversed, a dose one step off, several experiments pooled into one number (42 of the 99 labelled cells). Our scoring code misjudged 25 of the 99 cells, and it can err in either direction. It matches compound names too loosely (hydroxyflavone vs dihydroxyflavone) and too strictly (abbreviated genus names). It cannot parse some dose units, so all of the agent's rows become candidates. It drops the agent's correct row when DrugAge's strain or sex is wrong. It picks the main experiment by a heuristic, and it does not separate lifespan from stress-survival assays. Some numbers were not in the input at all: supplements missing from the open-access package or truncated, tables misaligned in PDF-to-text conversion, values shown only in figures. The evidence check is heuristic. It ignores sign, reads only the first dose number, and cannot detect omissions. NAV's search is literal (at most 20 hits, 8,000-character pages), so the result covers only this lightweight form of navigation. The Python tool had no file or network isolation. None of its 527 calls touched the repository, the gold data or the network, so we can say no access was observed, not that it was impossible. Each condition ran once with one model.

## Significance

[TBD: 定稿时根据标注结果改写，下面是起点]

For automated curation, the field that matters most is the one an agent gets wrong most often, and the agent's errors are rarely large or flagged, so they would pass unnoticed into a database. Giving the agent tools and letting it navigate did not change that; the binding constraints were time and the evidence check, and a check that only matches numbers to quotes can be satisfied by changing the quote. Where the agent gave a number that disagreed with the database, the disagreement was rarely the agent's: of 99 such cells, the database's own recording accounted for 42 and the agent for 4. That matters for anyone using DrugAge as ground truth. Every run, rule and label is in the repository, and the frozen rules and splits can be checked against the commit history.

## Next steps

<!-- Yuemeng 起草；来源 PROJECT_LOG 9zc、局限 -->

- Run the tool in a real sandbox (no file or network access) and let the agent resubmit only the rows that failed, keeping the rest.
- Give the agent the survival-curve figures, since many numbers exist only there.
- Repeat runs to measure run-to-run variation; we ran each condition once.
- Extend beyond the open-access subset. Our sample is newer and more nematode-heavy than DrugAge overall (median year 2016 vs 2013; *C. elegans* 58% vs 46%), and about 15 of the 97 test papers cite supplementary tables that are not in the open-access package, so the agent could not see numbers that the curators used. Fetching publisher supplements, and other curated databases, are natural next steps.
- Replace the heuristic check with one that matches each row to its experiment and checks sign and full dose.
