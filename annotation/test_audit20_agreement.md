# test_audit20：两人标注的一致性

由 `annotation/labels/test_audit20_{lijuan,yuemeng}.json`（2026-11-30 从标注台导出）算出，取选项的中文部分。

| 字段 | 一致 | κ |
|---|---|---|
| category | 19/20 | 0.00 |
| fault | 19/20 | 0.00 |
| stage | 20/20 | 1.00 |
| evidence | 20/20 | 1.00 |
| gold_verifiable | 20/20 | 1.00 |

category 和 fault 的 κ 是 0，因为两人几乎全选「0 ／ 无」，唯一一处不同就让 κ 掉到 0（类别分布极不均衡时 κ 的已知问题）。报告里用一致率 19/20。

20 行两人都判为 agent 的数有原文支持、gold 能核实，机器判对的全部属实。

## 唯一的分歧：第 15 行（Sandalwood oil · max，FT0）

Lijuan 0 ／ 无，Yuemeng 11 ／ 评分规则。

事实：DrugAge 这篇 6 个剂量都写成「µ/mL」（漏了 g），`dose()` 返回 None，gold 剂量当空，agent 7 行都进了候选。两条 24 µ/mL 记录（L4 开始 34.78、胚胎期开始 30.43）在 `INDISTINCT_KEY` 上完全相同，所以这一格按 upper 计分：agent 只要有一行等于本条 gold 34.78 就算对，而 agent 的「24 µg/mL、L4 开始」一行正是 34.78。标注台显示的主答案 4.35（3 µg/mL）不参与这一格的判定。

剂量解析正常时，候选只剩 24 µg/mL 的两行，仍按 upper 判对，结果相同。分歧在于：机器结论对、靠的是对的那一行，算 0；还是剂量没解析、候选被放大，算 11。
