# entry_nav：两人条目标注的一致性和分歧

由 `annotation/labels/entry_nav_{lijuan,yuemeng}.json`（标注台导出；没有导出时读 xlsx）算出（`python scripts/entry_sheets.py agree --cond NAV`），κ 用 `annotate.cohen_kappa`。sub 只算两人 cause 相同、且 cause 是 3–6 的行。

| 字段 | n | 一致 | κ | 未填 |
|---|---|---|---|---|
| paper_has | 34 | 34/34 | 1.00 | 0 |
| agent_has | 34 | 34/34 | 1.00 | 0 |
| cause | 34 | 34/34 | 1.00 | 0 |
| sub | 33 | 33/33 | 1.00 | 0 |

lijuan 的 cause 分布：2 agent 漏了 1，5 对齐规则问题 28，6 输入问题 5

yuemeng 的 cause 分布：2 agent 漏了 1，5 对齐规则问题 28，6 输入问题 5

## 逐行分歧（Lijuan ↔ Yuemeng）

共 0 行至少一个字段不同。

| 行 | 化合物 | 分歧 |
|---|---|---|
