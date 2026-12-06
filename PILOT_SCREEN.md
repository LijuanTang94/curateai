# Pilot-10 自动筛查（2026-09-23）

数据：DrugAge 2024-11 版 `data/drugage.csv`（3,423 条 / 664 篇）。PMC 有全文 316 篇（48%），覆盖 2,071 条。
抽样：限定 PMC 论文，random.seed(7380)，每篇只取 1 条，共 10 条 → `data/pilot10.csv`。
全文：PMC BioC JSON（正文 + 表格 + 图注，不含补充材料），`data/fulltext/`。脚本：`scripts/pilot/screen.py`（在 `data/` 下运行）。
**这 10 条是 pilot / 调参集，不能进正式样本。**

| PMID | 化合物 | gold 的 avg / max 在哪 | 备注 |
|---|---|---|---|
| 24399048 | Glyceollin I（酵母） | gold 两项都为空 | 寿命字段没法评估 |
| 29579097 | S-allylmercapto-N-acetylcysteine | avg 可由正文表格的平均寿命算出（26.16 vs 22.90 → 14.24%）；max 没找到 | 论文里用缩写 ASSNAC |
| 26620638 | L-Valine | 正文里没有 | 数据只在补充图里 |
| 33008901 | Memantine HCl | 正文里连化合物名都没有 | 449 条的大规模筛选，数据在补充表 |
| 27549339 | Rapamycin | 可能在表格里（百分比列不带 % 号，待人工确认） | gold 剂量 128 ppm，表格写 126 ppm，图注写 128 ppm |
| 25628774 | Chrysanthemum extract | ✅ avg、max 在正文里原样出现 | 论文名称是 Kunlun Chrysanthemum 原花青素 |
| 27312235 | Protandim | ✅ 正文里原样出现 | |
| 31474368 | Metformin | 正文里没有 | 可能只在图上 |
| 24764514 | Caffeine | 正文里没有 | 正文说在 Additional file Table S1 |
| 19883616 | Glucose | 正文里没有 | 可能只在图上 |

粗分（需人工确认）：原文原样出现 2 条，要从表格里计算 1–2 条，在补充材料里 3 条，可能只在图上 2 条，gold 为空 1 条。
## 第二轮：人工查看上下文（修正第一轮）

- **Rapamycin（27549339）**：gold 是 128 ppm、雄性、avg = 14。论文的寿命表里，126 ppm 雄性的 **median 增幅是 14%，mean 增幅是 8%**。所以 DrugAge 的 "avg" 字段在这里填的是 **median**。agent 如果照字面报 mean，会被判错。剂量 126 和 128 ppm 的差异也证实了。
- **Chrysanthemum（25628774）**：第一轮说"正文原样出现"是**误报**。实际来源是表格里雌性、0.022% 剂量这一行：0.96% → gold 记为 1，5.12% → gold 记为 5.1，被四舍五入了。而且 gold 的剂量为空，论文其实写了 0.022%。
- **ASSNAC（29579097）**：avg 能从表格算出来，已确认。max 18.75 仍然没找到。
- 放宽的规则（不带 % 的数字、比值、两两计算）误报很多，比如把 Metformin 的试剂表也标成了可计算，不能用来自动判定位置。

**对设计的影响**：(1) gold 的 "avg" 可能是 mean 也可能是 median，论文两个都给时要看它和哪个一致，并单独记下来；(2) 数字比较要允许 gold 的四舍五入误差；(3) gold 自己也会漏字段（比如剂量），这时 agent 填了值不能算它错。

## 第三轮：补充材料（来自 PMC AWS 开放数据 `pmc-oa-opendata`，存到 `data/supp/`，共 29 MB）

PMC 网页的下载入口有 reCAPTCHA，没有绕过，改走官方的 S3 开放数据仓库。

- **Metformin（31474368）**：在补充表 mmc 里找到了。wDah、50 mM 这个组合有 3 行，分属 3 种条件：标准 OP50 −47.12、∆crp −51.56、germ-free −52.93。**gold −52.93 对应的是 germ-free 那一行。** DrugAge 没有"条件"这个字段，所以只凭化合物、物种、品系、剂量、性别，无法唯一确定是哪一行。
- **L-Valine（26620638）**：补充材料 PDF 的表格里，max 是 31 对 31 天，和 gold 的 0 一致。但 avg 算出来是 28.59 对 27.37，即 4.46%，**和 gold 的 7.05 对不上**。没有解决。
- **Memantine（33008901）**：补充 xlsx 里有线虫的数据（17.42 对 17.09，约 1.9%）和另一张表的 −5%，**都不是 gold 的 0.28**。没有解决，可能是 gold 本身有问题。这篇的补充表有 7 MB，任何 LLM 的上下文都装不下。
- **Caffeine（24764514）**：补充 Table S1 是纯图片 PDF，pdftotext 只能提出 96 字节。对只读文字的 agent 来说，等于只在图上。
- **Glucose（19883616）**：PMC 里没有补充材料，正文里也没有。可能只在图上。

## 10 条的最终归类

| 类别 | 条目 |
|---|---|
| 正文或正文表格能找到（有些要计算或有歧义） | ASSNAC（要计算）、Rapamycin（是 median）、Chrysanthemum（有舍入）、Protandim |
| 只在补充表格里 | Metformin（有条件歧义）、L-Valine 的 max |
| 只在图或图片 PDF 里 | Caffeine、Glucose（大概率） |
| 找到了数据但和 gold 对不上 | L-Valine 的 avg、Memantine |
| gold 为空 | Glyceollin I |

## 对设计的决定建议

1. 输入包含补充材料里的表格（xlsx/xls/docx/有文字层的 PDF），但**排除大规模筛选论文**（比如每篇超过 30 条的）。
2. 评估前先给每条 gold 做**可核实性标注**：能核实、有歧义（条件或 mean/median）、核实不了。核实不了的不计入准确率，单独报告比例，这本身就是一个发现。
3. 评估方式：给 agent 论文，让它输出所有实验行，然后和 gold 按最接近的行对齐，不要求它猜 gold 选了哪一行。

局限：NOT FOUND 可能是正则漏掉了（比如数字不带 %、写成比值 1.14）。
