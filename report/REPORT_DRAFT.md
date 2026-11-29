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

DrugAge is a hand-curated database of compounds that extend lifespan in model organisms: experts read each paper and record the compound, species, strain, dose, sex, and the percent change in average and maximum lifespan. Automated literature mining is being proposed to scale such curation, on the assumption that an agent that finds the right passage reports the right value. That assumption is untested: a language model writes a number that looks right, with its source quoted and to the decimal place, and nothing in the output says when it is wrong. We ask:

> On 150 randomly sampled DrugAge entries with open-access source papers, how much lower is an LLM's agreement with the curated database on quantitative lifespan fields than on categorical fields, and does a tool-using agent that navigates the paper itself narrow or widen that gap compared with reading the full text at once?

The instructor predicted an asymmetry: names would be nearly right, while the numbers that decide whether an intervention works would not be.

**Setup.** From DrugAge (2024-11 release; 3,423 entries, 664 papers) we kept the 260 papers in the PMC open-access subset (39%) and drew a random test sample of 150 entries from 97 papers (seed 7380, at most 3 per paper), plus a separate 30-entry dev set for tuning. The agent sees only the preprocessed paper and its supplements, never the web. Three conditions use the same model (Claude Sonnet 5) and the same text:

- **FT0**: full text in one call, no tools;
- **FT**: full text plus Python and a submit tool;
- **NAV**: only the paper ID; the agent lists sections, opens and searches them, uses Python, and submits.

FT and NAV have 40 tool calls and 600 s per paper; all three must quote the evidence for each number, and a heuristic check sends back numbers it cannot match to the quote once. Scoring rules and the analysis plan were frozen before the test set was scored, and the test was scored once.

## Accomplishments

**Asymmetry holds in all three conditions** (Table 1). Numeric fields (avg + max, n = 214) were 22–25 points below categorical fields (compound + species, n = 300): FT0 60% vs 85%, difference −24.9 points (95% paired bootstrap CI −33.0 to −17.4); FT −21.9; NAV −21.9. Non-LLM baselines reach at most 2% on numeric fields.

<!-- 表 1：从 analysis/test_scores/eval_*.txt 取；可以只留 compound、species、dosage、avg、max 五行省篇幅 -->

| Field | FT0 | FT | NAV | regex |
|---|---|---|---|---|
| Compound | 93% | 80% | 77% | – |
| Species | 76% | 62% | 59% | 37% |
| Dosage | 75% | 61% | 58% | 35% |
| Avg lifespan change (n = 149) | 58% (47–68) | 46% (36–57) | 45% (35–56) | 2% |
| Max lifespan change (n = 65) | 65% (49–79) | 55% (39–72) | 48% (31–65) | 0% |

*Table 1. Agreement with DrugAge on 150 test entries (primary scoring; 95% CI by paper bootstrap).*

**Navigating did not help.** NAV vs FT on numeric fields: −3.3 points (−11.8 to +4.5), no difference found.

**The tool-using agents lost mainly to the time limit, not to reading.** FT0 scored higher than FT (−10.7, −18.8 to −3.8), but FT and NAV timed out on 10 and 11 papers (25 and 28 entries), which count as not found. On the 84 papers all three finished, numeric accuracy was 62% / 60% / 57%. Substituting the first submission for the 13 runs that timed out while fixing a rejected answer narrows FT − FT0 to −4.2 (−9.6 to +0.4). FT0 had no comparable time limit, so this comparison is of whole pipelines, not of the Python tool alone. <!-- Yuemeng 的 9.4/9.5 段落和图 1 放这里 -->

**Controls behave as they should.** Given the wrong paper, agreement was 0% on every field. With every number masked, 1 of 4,390 rows gave a lifespan number. When the gold number was edited in the paper, the original value never reappeared in any output (0/9), and the edited value appeared in 8/8 completed FT and 7/8 NAV runs.

**Passing the evidence check is not the same as being right.** About a third of first submissions were sent back; most fixed rows passed by rewording the quote with the number unchanged (FT 83 of 121, NAV 120 of 157). Wrong numbers were usually close (median error 2–3 points), and half or more came with no stated uncertainty (FT 9/18, NAV 11/17). When a value had to be computed, the agents almost always ran code for it (FT 38/39, NAV 36/39). Results were insensitive to the check's empirical thresholds: moving them one step changed the rows sent back by at most 14 in any condition (under 1 point).

**Why the numbers disagree.** Two annotators independently labelled the 99 numeric cells where the agent answered but disagreed with DrugAge (44 distinct cells across conditions): error category, whose error it is (agent, database, paper, scoring rule), the first step that failed (locating the passage, reading the value and its condition, computing, or reporting), and whether the paper supports the agent's number. Agreement: κ = [TBD]. [TBD: main categories with counts; share blamed on the agent vs the database; failing step for agent errors; share of agent numbers the paper supports; result of the 20-cell audit of numbers scored correct; accuracy on entries both annotators could verify in the paper.]

<!-- 图 1：analysis/figures/field_accuracy_sample.png（scripts/plot_fields.py），和表 1 是同一组数，篇幅不够时用图代替表 1。另一个候选是 accuracy_cost_sample.png -->

*Figure 1. Agreement with DrugAge by field and condition on 150 test entries (primary scoring; bars are 95% CIs by paper bootstrap). Dashed lines: regex baseline (0% on strain and maximum lifespan; not shown for compound, which the baseline is given).*

## Significance

[TBD: 定稿时根据标注结果改写，下面是起点]

For automated curation, the field that matters most is the one an agent gets wrong most often, and the agent's errors are rarely large or flagged, so they would pass unnoticed into a database. Giving the agent tools and letting it navigate did not change that; the binding constraints were time and the evidence check, and a check that only matches numbers to quotes can be satisfied by changing the quote. [TBD: if the labels confirm it, add how much of the disagreement traces to the database's own recording conventions rather than to the agent, which matters for anyone using DrugAge as ground truth.] Every run, rule and label is in the repository, and the frozen rules and splits can be checked against the commit history.

## Next steps

<!-- Yuemeng 起草；来源 PROJECT_LOG 9zc、局限 -->

- Run the tool in a real sandbox (no file or network access) and let the agent resubmit only the rows that failed, keeping the rest.
- Give the agent the survival-curve figures, since many numbers exist only there.
- Repeat runs to measure run-to-run variation; we ran each condition once.
- Extend beyond open-access papers (our sample is newer and more nematode-heavy than DrugAge overall: median year 2016 vs 2013; *C. elegans* 58% vs 46%) and to other curated databases.
- Replace the heuristic check with one that matches each row to its experiment and checks sign and full dose.
