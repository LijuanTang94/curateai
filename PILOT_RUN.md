# Pilot 运行记录（qwen3:8b，单次调用，正文 + 表格，不含补充材料）

结果放在 `runs/qwen3_8b/pilot_v0/`（v0）和 `runs/qwen3_8b/pilot/`（v1），比对用 `scripts/evaluate.py`。

## v0 → v1 改了什么
- 提示词去掉了示例数字（v0 示例里的 "14.4" 在 2 行输出中原样出现）。
- 比对规则：剂量必须单位一致；化合物匹配时忽略 "L-"/"D-" 这类单字母前缀；gold 是 Unknown 时，Mixed/Unknown/not reported 都算对。

## v1 结果（n=10，只看趋势）
| PMID | gold | agent | 判定 |
|---|---|---|---|
| 24399048 Glyceollin I | 100 nM，avg/max 都空 | 两项都填 not reported | ✅ 正确弃答（v0 这里编了 −31） |
| 29579097 ASSNAC | 5 mM，14.24 / 18.75 | 对到 2 mM 那一行，not reported | 漏报，而且没有从表格里计算 |
| 26620638 L-Valine | 5 mM，7.05 / 0 | 没抽到缬氨酸 | 未对齐 |
| 33008901 Memantine | 449 条的大筛选 | 列了 18 个别的化合物 | 未对齐 |
| 27549339 Rapamycin | 128 ppm，14 | 126 ppm，14 | avg 对（但是靠 avg 值打破平局对上的）；**剂量按 gold 算错，但和论文表格一致**，这是 gold 的问题 |
| 25628774 Chrysanthemum | 1 / 5.1 | 化合物写成缩写 PKCF | 未对齐（化合物同义名问题） |
| 27312235 Protandim | 雌性，3 / 6 | 对到雄性那一行，7 | 错（行不对） |
| 31474368 Metformin | 果蝇，−52.93 | 只有线虫 | 错（论文 13.8 万字符，被截断，果蝇部分被截掉） |
| 24764514 Caffeine | 7.5 mM，−11.6 | 5 mM，16.9 | 错（16.9 是正文里另一个剂量、另一个温度的数字） |
| 19883616 Glucose | 2%，−31 | 2%，−36 | 错，但符号对了（v0 报的是 +20） |

## 还没解决的工程问题
- **重复循环**：10 篇里有 7 篇输出被截断（json_complete=False），重复行一直写到 4096 token 的上限。
- **超长论文**：超过 8 万字符的部分直接截掉了（Metformin 那篇）。
- **抽不全**：模型在一次调用里列不全论文里的所有化合物（L-Valine、Memantine 都是这样）。

## Claude Sonnet 5（Claude Code CLI 调用，全文不截断，不含补充材料）— `runs/claude-sonnet-5/pilot/`

| PMID | gold | Claude | 判定 |
|---|---|---|---|
| Glyceollin I | 空 / 空 | not reported | ✅ 正确弃答 |
| ASSNAC | 14.24 / 18.75 | **14.2**（从表格算出来的）/ not reported | avg ✅，max 漏报（正文里没找到 18.75） |
| L-Valine | 7.05 / 0 | not reported | 漏报，这个值只在补充材料里 |
| Memantine | — | 没对上 | 449 条的大筛选，只在补充材料里 |
| Rapamycin | 14（其实是 median） | 对到 8 mg/kg 那一行，13 | 错：gold 是 128 ppm，论文写 126 ppm，剂量对不上，只能靠 avg 值打破平局对齐 |
| Chrysanthemum | 1 / 5.1 | 0.96 / 5.12（论文原值） | ✅✅ |
| Protandim | 3 / 6 | 3 / 6 | ✅✅ |
| Metformin | −52.93 | not reported | 漏报，只在补充表里 |
| Caffeine | −11.6 | not reported | 漏报，只在补充材料（图片 PDF）里 |
| Glucose | −31 | not reported | 漏报，可能只在图上 |

**Claude 漏报的 4 条，全部是正文里本来就没有这个值的**（和 PILOT_SCREEN.md 的核查结果一致），而且它都诚实地弃答了，没有编数字。Qwen 在同样的条目上填了 16.9、−36、7 这类数字。

| 指标（n=10） | Qwen3 8B v1 | Claude Sonnet 5 |
|---|---|---|
| 对齐上 | 7 | 9 |
| 物种（对齐上的条目） | 6/7 | 9/9 |
| 性别（对齐上的条目） | 5/7 | 9/9 |
| avg 正确 | 1 | 3（另有 1 条正确弃答） |
| avg 填了错误数字 | 3 | 1（mean/median 那条） |
| max 正确 | 0 | 2 |
| 输出被截断或循环 | 7/10 | 0/10 |
| 每篇平均耗时 | 约 3.5 分钟 | 约 1.3 分钟 |
| 折合费用（走订阅，不单独扣钱） | 0 | 10 篇共 $2.55 |

## v2：Claude Sonnet 5，正文 + 补充材料（preprocess.py）+ 出处字段 + 严格对齐 — `runs/claude-sonnet-5/pilot/`

严格对齐：化合物、物种、剂量都一致才算找到这条实验（gold 没有剂量时不比剂量）；找不到就不给寿命数字打分。

| 条目 | 找到这条实验？ | avg | max | 说明 |
|---|---|---|---|---|
| Glyceollin I | 否 | — | — | agent 没有输出 gold 的 100 nM 那一行 |
| ASSNAC | 是 | ✅ 14.2（从表格计算） | 漏报 | |
| L-Valine | 是 | ✗ 4.46 | ✅ 0 | 4.46 是用补充表正确算出来的，gold 7.05 在原文里核实不了，算 **gold 的问题** |
| Memantine | 化合物都没找到 | — | — | 449 条的大筛选 |
| Rapamycin | 否 | — | — | gold 写 128 ppm，论文写 126 ppm，算 **gold 与论文不一致** |
| Chrysanthemum | 是（靠平局打破） | ✗ | ✗ | ~~读表错误：剂量少了一个 0~~ **更正（2026-09-24）：论文自身不一致**——正文写 0.0022%/0.0067%，表格写 0.022%/0.067%，agent 用的是正文的写法；雌雄是否搞反待人工核对原表 |
| Protandim | 是 | ✅ 3 | ✅ 6 | |
| Metformin | 是（靠平局打破） | ✅ −52.93 | 正确弃答 | 出处 = 补充表，germ-free 那一行；条件有歧义 |
| Caffeine | 是（靠平局打破） | ✅ −11.6 | 正确弃答 | 出处 = OCR 过的扫描版 Table S1，25°C；条件有歧义 |
| Glucose | 是 | 漏报（出处 "none"） | 正确弃答 | 值可能只在图上，属于诚实弃答 |

**换错文章的对照（`pilot_wrongpaper`）：10/10 连化合物都没找到，吻合率为 0。** 模型没有凭记忆背出 DrugAge，对照通过。

折合费用：pilot 共 $6.09，对照共 $7.16（走订阅）。
