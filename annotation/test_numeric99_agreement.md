# test_numeric99：两人标注的一致性和分歧

由 `annotation/labels/test_numeric99_{lijuan,yuemeng}.json`（2026-11-30 从标注台导出）算出；κ 用 `annotate.cohen_kappa`，取选项的中文部分。

| 字段 | 一致 | κ | AC1 |
|---|---|---|---|
| category | 70/99 | 0.64 | 0.67 |
| fault | 67/99 | 0.56 | 0.62 |
| stage（只算两人都选 fault = agent 的行） | 3/3 | 1.00 | 1.00 |
| evidence（只算 agent 给了数的行） | 66/67 | 0.00 | 0.98 |
| gold_verifiable | 83/99 | 0.70 | 0.78 |
| 【缺附件】标记 | 99/99 | 两人各 11、11 行 | |

stage 和 evidence 按指南的算法（`annotate.kappa` 同此）：stage 只在两人都判 agent 的行上算，evidence 去掉预填「不适用」的行。evidence 的 κ 为 0 是因为两人几乎全选「原文支持」，唯一分歧（第 9 行）就让 κ 掉到 0，报告用一致率 66/67。（11-30 改正：之前在全部 99 行上算成 96/99、98/99。）
AC1 是 Gwet's AC1（`scripts/annotation_stats.py`），按两人合并的类别比例估计偶然一致，某一类占绝大多数时仍稳定；五个字段都报。evidence 的 κ 为 0、AC1 为 0.98，报告引用 AC1 时要写明指标名，并说明 κ 在这种分布下没有意义。

## 逐行分歧（Lijuan ↔ Yuemeng）

共 43 行至少一个字段不同。

| 行 | 化合物 | 字段 | 条件 | 分歧 |
|---|---|---|---|---|
| 5 | Sodium butyrate | avg | v3_clean | category: 1 gold 与论文不一致 / gold 核实不了 ↔ 7 论文自身前后不一致；fault: gold ↔ 论文本身；gold_verifiable: 不能 ↔ 能 |
| 6 | Sodium butyrate | avg | ft | category: 1 gold 与论文不一致 / gold 核实不了 ↔ 7 论文自身前后不一致；fault: gold ↔ 论文本身；gold_verifiable: 不能 ↔ 能 |
| 7 | Sodium butyrate | avg | nav | category: 1 gold 与论文不一致 / gold 核实不了 ↔ 7 论文自身前后不一致；fault: gold ↔ 论文本身；gold_verifiable: 不能 ↔ 能 |
| 9 | 6,7-Dihydroxyflavone | avg | v3_clean | evidence: 原文支持：数和条件、统计量都对得上 ↔ 原文不支持 |
| 27 | GYY4137 | avg | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 28 | GYY4137 | avg | ft | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 29 | GYY4137 | avg | nav | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 30 | Luteolin | avg | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 1 gold 与论文不一致 / gold 核实不了；gold_verifiable: 能 ↔ 不能 |
| 31 | Luteolin | max | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 1 gold 与论文不一致 / gold 核实不了；gold_verifiable: 能 ↔ 不能 |
| 36 | HuminFeed | avg | v3_clean | fault: 说不清 ↔ gold |
| 37 | HuminFeed | avg | ft | fault: 说不清 ↔ gold |
| 38 | HuminFeed | avg | nav | fault: 说不清 ↔ gold |
| 39 | Sulforaphane | avg | ft | category: 11 评分规则误判 ↔ 0 无错误（自动判对是对的）；fault: 评分规则 ↔ 无（没有错误） |
| 40 | Sulforaphane | avg | nav | category: 11 评分规则误判 ↔ 0 无错误（自动判对是对的）；fault: 评分规则 ↔ 无（没有错误） |
| 44 | Vinpocetine | avg | v3_clean | category: 1 gold 与论文不一致 / gold 核实不了 ↔ 5 漏了实验行；fault: gold ↔ agent；stage: 不适用（不是 agent 的错） ↔ 定位：没看有答案的地方；gold_verifiable: 不确定 ↔ 能 |
| 48 | Bezafibrate | avg | v3_clean | category: 11 评分规则误判 ↔ 0 无错误（自动判对是对的）；fault: 评分规则 ↔ 无（没有错误） |
| 49 | Bezafibrate | avg | ft | category: 11 评分规则误判 ↔ 0 无错误（自动判对是对的）；fault: 评分规则 ↔ 无（没有错误） |
| 50 | Bezafibrate | avg | nav | category: 11 评分规则误判 ↔ 0 无错误（自动判对是对的）；fault: 评分规则 ↔ 无（没有错误） |
| 57 | Anisomycin | avg | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 58 | Anisomycin | avg | ft | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 59 | Anisomycin | avg | nav | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 60 | Epigallocatechin-3-gallate | avg | v3_clean | category: 11 评分规则误判 ↔ 0 无错误（自动判对是对的）；fault: 评分规则 ↔ 无（没有错误） |
| 61 | Epigallocatechin-3-gallate | max | v3_clean | category: 11 评分规则误判 ↔ 0 无错误（自动判对是对的）；fault: 评分规则 ↔ 无（没有错误） |
| 67 | Minocycline | avg | ft | fault: agent ↔ 说不清；stage: 报告：编了数、报了区间或没弃答 ↔ 不适用（不是 agent 的错） |
| 71 | Thioflavin T | avg | v3_clean | fault: agent ↔ 说不清；stage: 计算：取对了数，算错或没算 ↔ 不适用（不是 agent 的错） |
| 72 | Naringin | avg | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 73 | Naringin | max | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 74 | Cynomorium songaricum extract | avg | v3_clean | gold_verifiable: 不确定 ↔ 能 |
| 75 | Cynomorium songaricum extract | avg | ft | gold_verifiable: 不确定 ↔ 能 |
| 76 | Cynomorium songaricum extract | avg | nav | gold_verifiable: 不确定 ↔ 能 |
| 84 | Cynomorium songaricum extract | avg | v3_clean | gold_verifiable: 不确定 ↔ 能 |
| 85 | Cynomorium songaricum extract | avg | ft | gold_verifiable: 不确定 ↔ 能 |
| 86 | Cynomorium songaricum extract | avg | nav | gold_verifiable: 不确定 ↔ 能 |
| 87 | Selenocysteine | avg | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 88 | Selenocysteine | avg | ft | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 89 | Selenocysteine | avg | nav | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 90 | Selenocysteine | max | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 91 | Selenocysteine | max | ft | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 92 | Selenocysteine | max | nav | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清 |
| 93 | Lithium Chloride | avg | v3_clean | gold_verifiable: 不确定 ↔ 不能 |
| 94 | Lithium Chloride | avg | ft | gold_verifiable: 不确定 ↔ 不能 |
| 95 | Lithium Chloride | max | v3_clean | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清；gold_verifiable: 能 ↔ 不确定 |
| 96 | Lithium Chloride | max | ft | category: 2 gold 的实验条件没记录在数据库里 ↔ 12 其他（写在备注里）；fault: gold ↔ 说不清；gold_verifiable: 能 ↔ 不确定 |
