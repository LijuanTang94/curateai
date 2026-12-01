# Annotation numbers for the report

Labels: `annotation/labels/test_numeric99_final.json`

## Agreement (before discussion, n = 99)

| field | n | agree | kappa |
|---|---|---|---|
| category | 99 | 70 | 0.64 |
| fault | 99 | 67 | 0.56 |
| stage (both fault = agent) | 3 | 3 | 1.00 |
| evidence (rows with an agent number) | 67 | 66 | -¹ |
| gold_verifiable | 99 | 83 | 0.70 |

¹ One category holds at least 90% of the ratings, so kappa is uninformative; only percent agreement is reported.

## test_numeric99 (99 rows, 44 distinct cells)

Rows by condition: FT0 39, FT 31, NAV 29

**Category** (n = 99)

| label | n | share |
|---|---|---|
| 1 gold 与论文不一致 / gold 核实不了 (1 Gold disagrees with paper / unverifiable) | 26 | 26% |
| 11 评分规则误判 (11 Scoring-rule error) | 25 | 25% |
| 12 其他（写在备注里） (12 Other (see note)) | 20 | 20% |
| 2 gold 的实验条件没记录在数据库里 (2 Gold condition not recorded) | 16 | 16% |
| 4 答案只在图上 (4 Answer only in a figure) | 9 | 9% |
| 7 论文自身前后不一致 (7 Paper inconsistent with itself) | 3 | 3% |

**Fault** (n = 99)

| label | n | share |
|---|---|---|
| gold | 42 | 42% |
| 评分规则 (Scoring rule) | 25 | 25% |
| 说不清 (Unclear) | 25 | 25% |
| agent | 4 | 4% |
| 论文本身 (Paper) | 3 | 3% |

**Fault by condition**

| fault | FT0 | FT | NAV |
|---|---|---|---|
| agent | 0 / 39 (0%) | 1 / 31 (3%) | 3 / 29 (10%) |
| gold | 18 / 39 (46%) | 14 / 31 (45%) | 10 / 29 (34%) |
| 论文本身 (Paper) | 1 / 39 (3%) | 1 / 31 (3%) | 1 / 29 (3%) |
| 评分规则 (Scoring rule) | 9 / 39 (23%) | 8 / 31 (26%) | 8 / 29 (28%) |
| 说不清 (Unclear) | 11 / 39 (28%) | 7 / 31 (23%) | 7 / 29 (24%) |

**Failing step, rows with fault = agent** (n = 4)

| label | n | share |
|---|---|---|
| 报告：编了数、报了区间或没弃答 (Report) | 3 | 75% |
| 计算：取对了数，算错或没算 (Compute) | 1 | 25% |
- FT0: none
- FT: Report 1
- NAV: Report 2, Compute 1

**Evidence, rows where the agent gave a number** (n = 67)

| label | n | share |
|---|---|---|
| 原文支持：数和条件、统计量都对得上 (Supported) | 66 | 99% |
| 原文不支持 (Contradicted) | 1 | 1% |
- FT0: supported 27 of 27
- FT: supported 20 of 21
- NAV: supported 19 of 19

**Gold verifiable** (n = 99)

| label | n | share |
|---|---|---|
| 能 (Yes) | 67 | 68% |
| 不能 (No) | 17 | 17% |
| 不确定 (Unsure) | 15 | 15% |

**Note tags**

- 【缺附件】 12 rows (Colanic acid, Rifampicin, Sodium Chloride, Vinpocetine)
- 【表内两组数】 4 rows (17‐alpha‐estradiol, Sodium butyrate, Thioflavin T)
- 【数据库合并】 14 rows (Anisomycin, GYY4137, Naringin, Selenocysteine)
- 【agent 合并】 1 rows (Minocycline)
- 【输入错位】 1 rows (Thioflavin T)

## Numeric accuracy without unverifiable gold (8 cells excluded)

| condition | all cells | excluding unverifiable |
|---|---|---|
| FT0 | 128 / 214 (59.8%) | 128 / 206 (62.1%) |
| FT | 105 / 214 (49.1%) | 105 / 206 (51.0%) |
| NAV | 98 / 214 (45.8%) | 98 / 206 (47.6%) |

## test_audit20

Scored correct and confirmed (category 0, supported, gold verifiable): 20 of 20
