# CurateAI 人工标注指南 / Annotation Guide

给 Lijuan 和 Yuemeng。标注之前请从头到尾读一遍；标的时候放在旁边随时查。下拉菜单里的选项都是中英并列的。

## English summary

This guide tells the two annotators how to label every field that the automatic scorer did not mark correct. The full guide below is in Chinese. Every dropdown option in the sheets is bilingual.

**Why humans label.** The scorer can only say that the agent's value and the DrugAge value (the *gold*) disagree. It cannot say why. That "where and why it breaks" taxonomy is a core deliverable. Two annotators label the same sheet **independently**, and we report Cohen's κ.

**Rows.** Each row is one field of one DrugAge entry: compound, species, strain, dosage, sex, average or maximum lifespan change. A sheet contains every field the scorer marked wrong, missed, not found or ambiguous, every gold-empty field where the agent gave a number, and an audit sample of correct fields to check the scorer. The formal test sheet puts all three conditions in one sheet (column `condition`); its audit sample is 10% of the (entry, field) cells correct in any condition, topped up to at least 20 number cells, each shown once under one condition. Runs that timed out have no output and are not in the sheet.

**The columns to fill** (yellow headers):

| Column | Question | Options |
|---|---|---|
| `evidence` | avg/max rows where the agent gave a number: does the paper support the agent's primary value, with matching dose, sex, strain and statistic? Fill it **first**, from the paper and the agent columns only, before looking at the gold. Other rows are pre-filled N/A | Supported / Contradicted / Insufficient / N/A |
| `category` | What does the error look like? | 13 categories (below) |
| `fault` | Whose error is it? | None / agent / gold / Paper / Scoring rule / Unclear |
| `stage` | If it is the agent's error, at which step did it first go wrong? | Locate / Read / Compute / Report / Unclear, or N/A when fault is not agent |
| `gold_verifiable` | Can the gold value be found in, or computed from, the paper? | Yes / No / Unsure |
| `note` | Free text: what you checked and why | |

**Default rule.** The gold is assumed correct. A row is blamed on the gold only with concrete evidence from the paper.

**Categories:**

| # | Category |
|---|---|
| 0 | No error (the scorer was right) |
| 1 | Gold disagrees with the paper, or cannot be verified |
| 2 | Gold took one of several conditions without recording which |
| 3 | Mean and median mixed up |
| 4 | Answer only in a figure |
| 5 | Agent missed the experiment row |
| 6 | Table misread (row, column, unit, sex group) |
| 7 | Paper inconsistent with itself |
| 8 | Large screen; compound not found |
| 9 | Agent gave a range instead of one number |
| 10 | Gold formatting issue |
| 11 | Scoring-rule error (both sides actually agree) |
| 12 | Other (explain in the note) |
| 13 | The paper does not say which statistic (mean, median or max) the value is |

**Failure stage** (section 6b). Ask in order and stop at the first "no":

1. Did the agent look where the answer is (the right section, table or supplementary file)? If not → **Locate**
2. Did it take the right number and condition (row, column, unit, sex group, mean versus median)? If not → **Read**
3. Was its value correctly derived from those numbers? If not, or if it estimated instead of calculating → **Compute**
4. Everything above was fine, but the answer is still wrong: it invented a value the paper does not give, gave a range, or did not answer "not reported" → **Report**

In the full-text condition, judge "where it looked" from the agent's cited evidence. In the tool-agent condition, use the run log (tool calls, sections opened, Python calls). **The model's own explanation is only a hint, never the evidence.**

The instructor's three questions map onto stages: right compound but wrong dose → Read; maximum reported as average lifespan → Read; a percentage invented when the paper only shows a survival curve → Report.

**Commands:**

```
python3 scripts/annotate.py make    <run dir> <gold csv> <name>       # practice sheet, one condition
python3 scripts/annotate.py make    <dir>,<dir>,<dir> <gold csv> <name>  # formal sheet, all conditions
python3 scripts/annotate.py kappa   <sheet A> <sheet B>               # κ per column + disagreement list
python3 scripts/annotate.py summary <adjudicated sheet> [--en]        # counts; --en prints English labels
```

The κ for `stage` is computed only on rows where both annotators chose fault = agent; the κ for `evidence` only on rows neither marked N/A. Rows where `stage` and `fault` are out of step are listed first and must be fixed.

---

---

## 0. 我们在做什么，为什么需要人来标

程序已经自动把 agent 填的答案和 DrugAge 数据库（下文叫 **gold**）逐个格子对过一遍了。但机器只能说"对不上"，说不出**为什么**对不上：
- 可能是 agent 读错了；
- 可能是数据库本身记错了；
- 可能是论文自己前后不一致；
- 也可能是我们的评分规则太死板，其实两边都对。

老师要的核心交付物之一，就是这份"**错在哪里、为什么错**"的分类（failure taxonomy）。这一步只能由人来做。

**两个人要各自独立标同一份表格**，最后算两人的一致程度（Cohen's κ）。一致程度高，说明我们的分类标准清楚、结论可信。所以：

> **标完之前，不要和对方讨论，不要看对方的表格。** 遇到拿不准的，写在备注里，最后一起讨论。

---

## 1. 准备工作

你需要打开三样东西：

1. **你自己的那份 Excel**
   - Lijuan：`annotation/dev_practice_lijuan.xlsx`
   - Yuemeng：`annotation/dev_practice_yuemeng.xlsx`
   - 用 **Microsoft Excel** 打开（WPS、LibreOffice 也可以）。Mac 自带的 Numbers 可能显示不出下拉菜单，不推荐。
2. **浏览器**：用来打开论文原文。
3. **一个能搜索文本的编辑器**（可选，但很好用）：VS Code，或者 Mac 自带的"文本编辑"。用来打开本地整理好的论文文本。

练习阶段用的是 `dev_practice_*.xlsx`（开发集，55 行）。正式标注时会给你们新的表格，用法完全一样。

---

## 2. 表格里每一列是什么

表格分两部分。**白色表头的列是我预先填好的，只看不改；黄色表头的 6 列是你要填的。**下拉选项写成"中文 | English"，选哪一个都一样，下面的指南只写中文部分。

### 预先填好的列

| 列名 | 意思 |
|---|---|
| `id` | 这一行的编号，格式是"PMID-序号-字段"，比如 `26676933-02-avg`；正式表前面多一个条件名，比如 `sample_ft-26676933-02-avg` |
| `condition` | 这一行来自哪个条件：`*_v3_clean` 是 FT0（全文、没有工具），`*_ft` 是 FT，`*_nav` 是 NAV |
| `pmid` | 论文在 PubMed 里的编号 |
| `paper_link` | **论文原文的网址**，点一下就能在浏览器里打开 |
| `local_files` | 本地文件路径：整理好的全文文本、原始补充材料所在的文件夹（见第 3 节） |
| `compound` | 化合物名称（gold 写的） |
| `field` | **这一行要判的是哪个格子**：`compound` 化合物 / `species` 物种 / `dosage` 剂量 / `sex` 性别 / `strain` 品系 / `avg` 平均寿命变化 % / `max` 最大寿命变化 % |
| `gold_value` | 数据库在这个格子里填的值。写 `(空)` 表示数据库没填 |
| `agent_primary` | agent 的**主答案**。格式是 `值 [物种 \| 品系 \| 剂量 \| 性别 \| cond: 实验条件]` |
| `agent_other_rows` | agent 在同一个化合物下列出的其他候选行（其他剂量、其他实验条件等） |
| `agent_evidence` | agent 自己给的**出处**：方括号里是来源标记（比如 `[Table 3]`），后面是它引用的原文 |
| `auto_status` | 机器的判定（见下表） |
| `gold_key` | gold 这条记录的关键信息：物种 \| 品系 \| 剂量 \| 性别 |
| `hint_gold_in_text` | **程序帮你找的线索**：gold 的数字（或名称）在 agent 读到的文本里出现在哪（见下面说明） |
| `hint_agent_in_text` | 同上，找的是 agent 的数字 |
| `weight` | 抽样权重，算加权估计用，不用管 |

正式表里 agent 的几列排在 gold 的几列**前面**，方便先只看 agent 和原文填 `evidence`。

`auto_status` 的几种值：

| 值 | 意思 |
|---|---|
| `correct (audit sample)` | 机器判对了。这一行是**随机抽出来检查机器有没有判错的**，大多数情况下选"0 无错误"就行 |
| `wrong` | agent 给了答案，但和 gold 对不上 |
| `missed` | agent 写了 "not reported"，但 gold 有值 |
| `not_found` | agent 没有列出这条实验（或者化合物都没找到） |
| `ambiguous` | agent 在同一个剂量下给了好几个互相冲突的数字（通常是不同实验条件） |
| `check` | gold 是空的，agent 却给了一个数字：要判断是 agent 编的，还是数据库漏记了 |
| `; primary=correct/wrong` | 只出现在 avg / max 行：agent 主答案那一行是对还是错 |

### 两个提示列怎么看
程序已经在 agent 读到的全部文本（`data/inputs/PMC….md`）里搜过了，每条提示都写明了位置（方括号里是来源，比如 `[Table 3]`、`[Supplementary file mmc1.xlsx > sheet S2]`），后面是那一行的片段：

| 提示 | 意思 | 你接下来做什么 |
|---|---|---|
| `原样出现 @ [...]` | 这个数原封不动地出现在那一行 | 去那个位置看一眼，确认是不是同一个实验（剂量、性别、条件对不对得上） |
| `原样出现（这一行没提到化合物，可能是巧合）` | 数字出现了，但那一行和这个化合物无关 | 多半是巧合（像 "23" 这种数到处都有），一般可以忽略 |
| `可算出（仅供参考）(a−b)/b @ [...]` | 那一行里有两个数，用它们算出来的百分比等于这个值 | 去看这两个数是不是"给药组"和"对照组"的寿命。是的话，说明这个值是算出来的 |
| `没找到：…` | 既没有原样出现，也不能用同一行的两个数算出来 | 可能要用表格里**不同行**的数去算（比如对照组一行、给药组一行），也可能只在图上。需要你自己打开原文看 |

**提示只是线索，不是结论。**最后的判断要你自己做。大部分行看提示加上 `agent_evidence`，1 到 2 分钟就能判断；只有"没找到"的行，才需要真正去翻原文。

### 你要填的 6 列（黄色表头）

| 列名 | 填什么 |
|---|---|
| `evidence` | **先填这一列**：agent 主答案的数有没有原文支持（下拉菜单，见第 7b 节）。只有 avg / max 行、agent 给了数时要填，其余已预填"不适用" |
| `category` | **错误类别**（下拉菜单，13 选 1，见第 5 节） |
| `fault` | **错在哪一方**（下拉菜单，6 选 1，见第 6 节） |
| `stage` | **agent 在哪一步出的错**（下拉菜单，6 选 1，见第 6b 节）。只有 `fault` 选 `agent` 时才选具体阶段，其余一律选"不适用" |
| `gold_verifiable` | **gold 的值能不能在论文里找到**（下拉菜单：能 / 不能 / 不确定，见第 7 节） |
| `note` | 备注，自由填写。拿不准、或者有特殊情况时一定要写 |

---

## 3. 怎么找原文

有三种办法，按方便程度排：

### 方法 0：先看两个提示列（最快）
`hint_gold_in_text` 和 `hint_agent_in_text` 已经告诉你数字在文本里的位置，见第 2 节的说明。大部分行从这里开始就够了。

### 方法 A：看 agent 给的出处
`agent_evidence` 里已经写了 agent 是从哪儿看到这个数的，比如：

```
[Table 3] "N2 + Allantoin | 221 | 28.32 | 21.86*,#" (mean lifespan 28.32 days vs untreated N2 control 23.14 days)
```

意思是：数字来自论文的 Table 3，这一行写着 28.32 天，对照组 23.14 天。很多时候看出处就能判断了。

**但出处是 agent 自己写的，不一定可信。**如果判断要依赖这个出处，最好去原文确认一下它说的那张表里真有这些数字。

### 方法 B：点 `paper_link` 打开 PMC 网页
1. 点链接，在浏览器里打开论文。
2. 按 **Cmd + F**（Windows 是 Ctrl + F）搜索。可以搜：
   - **gold 的数字**，比如 `21.9`、`23.5`，看数据库的值在哪里；
   - **agent 的数字**，看 agent 的值在哪里；
   - **化合物名**、**剂量**（比如 `250`），找到相关的段落和表格；
   - agent 出处里的来源标记，比如 `Table 3`、`Figure 2`。
3. **补充材料**：网页往下拉，找 "Supplementary Materials" 或 "Supplementary data" 一节，点文件名就能下载（Excel、Word、PDF）。
4. 注意：网页上的**表格有时是图片**，Cmd + F 搜不到里面的数字，要用眼睛看。

### 方法 C：打开本地整理好的文件（搜补充材料最方便）
`local_files` 列给了两个路径（相对于 `4/curateai/` 文件夹）：
- `data/inputs/PMCxxxxxxx.md`：**agent 实际读到的全部内容**，正文加所有补充材料，已经转成文字，扫描版 PDF 也做过 OCR。用 VS Code 或"文本编辑"打开，Cmd + F 搜索。
  - 每一段前面都有来源标记，比如 `[Table 3]`、`[Supplementary file mmc1.xlsx]`，和 agent 出处里写的一致。
  - 这个文件就是 agent 看到的东西。**如果答案在这里找不到，agent 本来就不可能答对。**这对判断"是不是 agent 的错"很重要。
- `data/supp/PMCxxxxxxx/`：补充材料的**原始文件**，可以用 Excel、Word 直接打开。

> 本地文件有一个限制：很大的补充材料被截断过（超长的表格只保留了前面一部分）。如果本地文件里找不到，要再用方法 B 去看原始文件，并在备注里写"本地输入被截断"。

### 怎么判断一个百分比是不是从论文里算出来的
论文常常只给天数，不直接给百分比。DrugAge 和 agent 都可能自己算：

```
寿命变化 % = (给药组 − 对照组) ÷ 对照组 × 100
```

例：对照组 17 天，给药组 21 天 → (21 − 17) ÷ 17 × 100 = **23.5%**

用手机计算器算一下就行。注意分清论文给的是**平均值（mean）**还是**中位数（median）**，两者算出来的百分比不一样。

---

## 4. 判断流程：每一行都问三个问题

**先记住一条原则：默认专家（gold）是对的。**只有在原文里找到了**具体证据**，才能判成 gold 的问题，比如：论文里搜遍了确实没有这个化合物或这个数；论文写 126 ppm、gold 写 128 ppm；用论文里的天数怎么也算不出 gold 的百分比。**找不到证据、或者拿不准时，就按 gold 是对的来标**，并在备注里写下你查过哪些地方。

```
问题 1：agent 到底错了没有？
   把 gold_value 和 agent_primary（以及 agent_other_rows）比一比。
   ├─ 实际上是对的（只差四舍五入 / 写法不同 / 机器没认出来）
   │     → category 选 0（机器判对的）或 11（机器判错了）
   └─ 确实对不上 → 问题 2

问题 2：是谁的问题？
   去原文里找 gold 的值和 agent 的值。
   ├─ agent 的值在原文里找得到，gold 的找不到      → 多半是 gold 的问题（类别 1、2、10）
   ├─ gold 的值找得到，agent 的找不到或者不一样     → 多半是 agent 的问题（类别 3、5、6、9）
   ├─ 两个都找得到，只是来自不同的实验条件         → 类别 2（gold 没记录条件）
   ├─ 论文自己前后写的不一样                       → 类别 7
   ├─ 答案只画在图上，文字和表格里都没有            → 类别 4
   └─ 化合物都没找到，是几百个化合物的大筛选论文    → 类别 8

问题 3：gold 的值能不能在原文里找到（或者从原文的数字算出来）？
   → 能 / 不能 / 不确定

问题 4：如果是 agent 的错，它最早在哪一步走错了？（见第 6b 节）
   → 定位 / 读取 / 计算 / 报告 / 说不清；不是 agent 的错就选"不适用"
```

---

## 5. 13 个错误类别（`category`）怎么选

| 类别 | 什么时候选 | 怎么认出来 |
|---|---|---|
| **0 无错误** | agent 实际是对的，机器也判对了 | 通常是 `audit sample` 的行，或者 `ambiguous; primary=correct` 且其他行只是别的实验 |
| **1 gold 与论文不一致 / gold 核实不了** | 数据库的值在论文里找不到，也算不出来；或者和论文写的明显不同 | 搜遍正文和补充材料都没有 gold 的数；或者 gold 写 128 ppm、论文写 126 ppm |
| **2 gold 的实验条件没记录** | 论文里同一个剂量做了多组实验（不同温度、菌种、重复实验），gold 取了其中一组，但数据库没写是哪一组 | gold 的值能在某一组实验里找到，但不是 agent 选的"主实验"那组 |
| **3 mean 和 median 混用** | 一边用的是平均值，另一边用的是中位数 | 论文同时给了 mean 和 median，gold 对上其中一个，agent 给了另一个（或者只给了另一个） |
| **4 答案只在图上** | 这个数只在生存曲线等图里，正文和表格都没有 | agent 写了 not reported（诚实弃答），或者 agent 编了个数（要在备注里写清是哪种） |
| **5 漏了实验行** | 论文里有这组实验，agent 没列出来 | 原文里能找到 gold 那个剂量 / 性别的实验，但 agent 的行里没有 |
| **6 读表错误** | agent 读错了行、列、单位，或者把性别分组看错了 | agent 的数在表里存在，但属于另一行或另一列 |
| **7 论文自身前后不一致** | 论文正文和表格（或摘要）写的不一样 | 例：正文说 0.0067%，表格写 0.067% |
| **8 大规模筛选，化合物没找到** | 论文一次测了几十上百个化合物，agent 没列出 gold 这一个 | 论文是大规模筛选；化合物只在补充表里出现一次 |
| **9 agent 报了区间** | agent 给的是 "14–22" 这样的范围，不是一个数 | agent_primary 里的值带 "-" 或 "to" |
| **10 gold 格式问题** | 数据库写法有问题：没有单位的比例、拼写错误、被显示成 "0.00%" | 例：gold 剂量写 `0.00%`，论文是 0.00045% |
| **11 评分规则误判** | 两边其实一致，是机器的规则没认出来（或者反过来，机器误判为对） | 例：gold 23.52 和 agent 23 都来自论文，只差四舍五入。**检验**：用一个小而通用的改法（放宽四舍五入、认出同义写法）就能判对，才选 11；要改的是"怎么理解数据"（把不显著当 0、把 median 当 mean），选 1 或 12，见第 9b 节 |
| **12 其他** | 以上都不合适 | **必须在备注里写清楚是什么情况** |
| **13 论文没说是哪种统计量** | 论文只给了一个百分比，没说是 mean、median 还是 max，agent 和 gold 归到了不同的字段 | 例：Apple 原文只说"存活时间延长约 28,5%"，DrugAge 记在 avg，agent 填在 max（2026-11-26 加入） |

**选不出唯一类别时**：选你认为**最主要**的那个原因，其他的写进备注。

---

## 6. 错在哪一方（`fault`）怎么选

| 选项 | 什么时候选 |
|---|---|
| **无（没有错误）** | category 选 0 时 |
| **agent** | agent 读错、漏读、编了数字、报了区间、mean/median 用反了 |
| **gold** | 数据库记错、没记录实验条件、挂错了论文、格式有问题 |
| **论文本身** | 论文自己前后不一致（通常配合类别 7） |
| **评分规则** | 两边其实都对，机器判错了（通常配合类别 11） |
| **说不清** | 查过了，还是判断不了是谁的问题 |

---

## 6b. 失败阶段（`stage`）怎么选

`category` 回答"错误看起来是什么样"，`stage` 回答"**agent 最早在哪一步走错**"。两列各管一件事：同样是"报了区间"（类别 9），可能是它没去看有精确数字的那张表（定位），也可能是看了表却还是抄了正文的区间（报告）。报告里最重要的一张图，就是"数字字段的错误主要出在哪个阶段"。

**只在 `fault` 选 `agent` 时选具体阶段。**`fault` 是 gold、论文本身、评分规则、说不清或无错误时，`stage` 一律选"不适用"。两列对不上时，`kappa` 和 `summary` 命令会把这些行列出来。

**按顺序问，停在第一个"否"：**

```
1. 它看了有答案的那个地方吗？（那一节、那张表、那个补充文件）
   └─ 否 → 定位
2. 看对了地方，取的数和条件对吗？（行、列、单位、性别分组、mean / median、实验条件）
   └─ 否 → 读取
3. 取对了数，最后的值是从这些数正确得出来的吗？（要算百分比的，算对了吗？是真算还是估的？）
   └─ 否 → 计算
4. 前三步都没问题，答案还是不对：编了一个原文没有的数、给了区间、该写 not reported 却给了数
   └─ 报告
```

| 阶段 | 意思 | 典型情况 | 常见搭配的类别 |
|---|---|---|---|
| **定位** | 没去看有答案的地方 | 答案在 Table 1 或补充表里，agent 的出处只指向正文；大筛选论文里漏了这个化合物 | 5、8，有时是 9 |
| **读取** | 去对了地方，但取错了数或条件 | 取了 25°C 那一行；把 median 当 mean；读错单位或性别分组；化合物对了、剂量错了 | 3、6，有时是 5 |
| **计算** | 取的数对，算出来的值不对 | 对照组和给药组的天数都引对了，百分比却算错；或者没有计算、直接估了一个数 | 6、12 |
| **报告** | 前面都对，但给出的答案本身有问题 | gold 为空、原文也没有，agent 却填了一个数；只有生存曲线时编了一个百分比；报区间而不是一个数 | 4、9、12 |
| **说不清** | 证据不够，判断不了是哪一步 | 出处缺失或含糊，又找不到它的数从哪来 | 任意 |

**怎么判断它"看了哪里"：**

- **全文直接给的条件**：agent 拿到的是整篇文本，没法知道它"看"了哪里，只能看 `agent_evidence` 里的出处标记。出处指向的地方没有答案，而答案在别处 → 定位；出处指向对的表，但引用的是别的行 → 读取
- **工具 agent 的条件**：看这一篇的运行日志（每一步调用了什么工具、打开了哪一节、有没有调 Python）。没打开过有答案的那一节或那张表 → 定位；该算百分比时没调 Python、直接给了数 → 多半是计算
- **不要只凭 agent 自己写的推理来判断。**它说"我用了 Table 2"不代表真的用了，要以出处和日志为准；它的解释只能当线索

**和老师的三个问题怎么对应**：化合物对了、剂量错了 → 读取；把最大寿命报成平均寿命 → 读取；只有生存曲线时编了一个百分比 → 报告。

## 7. gold 能否核实（`gold_verifiable`）怎么选

| 选项 | 什么时候选 |
|---|---|
| **能** | 在正文、表格、补充材料里找到了 gold 的值，或者能用论文里的数字算出来（允许四舍五入的差别） |
| **不能** | 认真找过了（正文、所有表格、补充材料），gold 的值既找不到，也算不出来 |
| **不确定** | 可能在图上；或者补充材料打不开；或者找到了接近但不完全一样的数 |

**这一列很重要**：最后报告里要单独算"排除核实不了的条目后，agent 的准确率"。只有两个人**都**选了"不能"的条目，才会被排除。

## 7b. 证据正确性（`evidence`）怎么选

和 gold 一致只说明和数据库一样，不说明原文支持；和 gold 不一致也可能是 gold 错了。这一列只回答：**agent 主答案那一行的数，原文支不支持？**（`ANALYSIS_PLAN.md` 9.1）

**顺序很重要**：先只看 `agent_primary`、`agent_evidence`、`hint_agent_in_text` 和原文，把 `evidence` 填好，**再**看右边的 `gold_value` 和 `auto_status`，免得被 gold 带偏。

| 选项 | 什么时候选 |
|---|---|
| **原文支持** | 原文里有这个数（或能用原文的数算出来，四舍五入的差别可以），而且实验条件（剂量、性别、品系）和统计量（mean / median / max）都对得上 |
| **原文不支持** | 原文明显不是这个数，或者数对、但条件或统计量配错了（比如把另一个剂量、另一个性别的数挪过来，或者把最大寿命报成平均寿命） |
| **判断不了** | 只在图上、补充材料打不开、原文含义不清，判断不了 |
| **不适用** | 程序预填的：这一行不是 avg / max，或者 agent 没给数。不用改 |

"原文支持"不等于生物学结论正确，只说明 agent 没有读错、没有编数。

---

## 8. 六个完整的例子

以下都来自 `dev_practice_*.xlsx`。

### 例 1：Quercetin 的品系（机器判对，抽查）
- gold：`s`；agent：`wild type "s"`；状态：`correct (audit sample)`
- 想：`s` 是这种真菌（Podospora anserina）野生型的名字，agent 写的是同一个东西。
- 填：`0 无错误` ／ `无（没有错误）` ／ `不适用` ／ `能`

### 例 2：Allantoin 的平均寿命变化（有歧义，但主实验对）
- gold：`21.9`；agent 主答案：`mean=21.86`（cond: standard）；其他行：`20.1`（双剂量对比实验）
- 状态：`ambiguous; primary=correct`
- 想：21.86 四舍五入就是 21.9，出处里的图注也写着 "21.9% increase"。20.1 是另一组实验，本来就是不同的实验。
- 填：`0 无错误` ／ `无（没有错误）` ／ `不适用` ／ `能`

### 例 3：Nectarine 的平均寿命变化（报了区间）
- gold：`17.6`；agent：`mean=14-22`
- 出处：正文写着 "increased the mean lifespan … by approximately 14–22%"
- 想：agent 照抄了正文里的区间。打开原文看 Table 1，如果里面有 17.6（或者能算出 17.6），说明 agent 没去找更精确的数。
- 填（假设 Table 1 里有）：`9 agent 报了区间` ／ `agent` ／ `定位` ／ `能`
- 为什么阶段是定位：精确的数在 Table 1 里，agent 的出处只指向正文那句话，它没用那张表。如果它的出处是 Table 1，却还是报了区间，阶段就选 `报告`
- 如果 Table 1 里也没有：`gold_verifiable` 改选 `不能` 或 `不确定`，并在备注里写明。

### 例 4：Tanespimycin 的平均寿命变化（两边都对，四舍五入不同）
- gold：`23.52`；agent：`median=23`
- 出处：讨论部分写 "extended median (23%)"；图注写对照组中位寿命 17 天、给药组 21 天。
- 想：(21 − 17) ÷ 17 × 100 = 23.53%，正是 gold。数据库用图注的天数算，agent 引用了正文四舍五入后的 23%。两边都来自论文，只是差了 0.52，超过了 0.5 的容差。
- 填：`11 评分规则误判` ／ `评分规则` ／ `不适用` ／ `能`

### 例 5：Chicoric acid（化合物都没找到）
- gold：`Chicoric acid`；agent 列出的化合物只有 `Glycine; Serine`
- 想：论文标题是 *Glycine promotes longevity in C. elegans…*，讲的是甘氨酸。在正文和所有补充材料里搜 "chicoric"，一次都没有出现。很可能是数据库把这条记录挂错了论文。agent 没有凭空编出这个化合物，是对的。
- 填：`1 gold 与论文不一致 / gold 核实不了` ／ `gold` ／ `不适用` ／ `不能`
- 备注：`论文里完全没有这个化合物，可能 PMID 挂错了`

### 例 6：Theobromine 的平均寿命变化（要去原文里查）
- gold：`-0.85`；agent：`mean=-5.06, median=-11.11`
- 出处：补充表 1，对照组平均 16.80 天，1 mM theobromine 组 15.95 天。
- 想：(15.95 − 16.80) ÷ 16.80 × 100 = −5.06%，agent 算得对。但 −0.85 从这张表里算不出来。打开原文，找找有没有别的实验（另一次重复、另一个温度等）能算出 −0.85：
  - 找到了 → `2 gold 的实验条件没记录` ／ `gold` ／ `不适用` ／ `能`
  - 找不到 → `1 gold 与论文不一致 / gold 核实不了` ／ `gold` ／ `不适用` ／ `不能`
  - 拿不准 → `gold_verifiable` 选 `不确定`，备注里写"查了正文和补充表 1，没找到 −0.85"

---

## 9. 常见情况速查

| 你看到的情况 | 通常这样填（category ／ fault ／ gold_verifiable；fault 是 agent 时另按第 6b 节选 stage） |
|---|---|
| `audit sample`，两边一致 | 0 ／ 无 ／ 能 |
| 只差四舍五入，但被判错 | 11 ／ 评分规则 ／ 能 |
| 写法不同，其实是同一个东西（如 `N2` 和 `Bristol N2`、`α-` 和 `Alpha-`） | 11 ／ 评分规则 ／ 能 |
| agent 写 not reported，原文只有图 | 4 ／ 说不清（或 gold，如果数据库是从图上读的） ／ 不确定 |
| gold 为空，agent 给了数，作者报告了这个结果（数据库漏记） | 1 ／ gold ／ 不确定（9b 第 15 条） |
| gold 为空，agent 给了数，作者没报告、是 agent 用原始数据算的 | 12 ／ 说不清 ／ 不确定；备注写"作者没报告这个百分比"（9b 第 15 条） |
| gold 为空，agent 给了数，原文里找不到 | 4 或 12 ／ agent ／ 不确定；备注写"agent 编的" |
| 同一个剂量多组实验，gold 取了其中一组 | 2 ／ gold ／ 能 |
| agent 给了中位数，gold 是作者自己写的平均数（或反过来） | 3 ／ 说不清 ／ 能；备注写两边各用的什么（9b 第 11 条） |
| agent 给了中位数，gold 是平均数（或反过来），gold 不是作者自己写的百分比 | 3 ／ agent（论文明确写了两种时）或 gold ／ 能 |
| 一条实验没找到，物种、性别、品系、寿命几行都显示 not_found | 几行按同一个原因填，不用每行重新想 |

---

## 9b. 练习中定下的判断规则（2026-11-29 Lijuan 提议，练习讨论时和 Yuemeng 确认）

这几条来自练习时遇到的情况，写成通用规则，16 条都已两人确认。**指南自 2026-11-29 起冻结**：正式标注时遇到规则没覆盖的情况，按最接近的一条先标，把情况记进 9b+ 末尾的"正式标注中遇到的新情况"，不改规则。

1. **DrugAge 把"无显著影响"记成 0**（11-29 练习时定，Yuemeng 提问后确认）
   - 认法：gold 是 0；原文里同一化合物、同一剂量做了几次实验，各次的变化有正有负，都不显著，作者结论是"没有影响"；原文里找不到 0，也算不出 0
   - agent 取了某一次实验的原始数，有出处：evidence 选"原文支持"
   - 填：类别 **1** ／ fault **gold** ／ stage 不适用 ／ gold_verifiable **不确定**
   - 备注写各次实验的变化和显著性，以及"DrugAge 把无显著影响记为 0"
   - 不选 11 的理由：两个数含义不同（一次实验的原始数 vs 对几次实验的总结），要让机器判对得采用 DrugAge 的记法，不是修评分规则

2. **同一剂量做了几次实验，DrugAge 只记了其中一次、没写是哪次**（11-29 练习时定，Yuemeng 提问后确认）

   先看 agent 有没有把 gold 那一次实验列出来，这决定选 0 还是 2：

   **(a) agent 列出了 gold 那一次**
   - 认法：机器判定是 `ambiguous; primary=correct`，gold 却和 agent 的主答案不一样。展开"agent 列出的其他行"，gold 在其中一行（同一剂量下的另一个实验，比如只在某段时间给药）
   - 原因：DrugAge 给同一篇、同一剂量记了好几条，区别只在数据库没记的信息上（给药时段、哪次实验），评分规则对这种"gold 区分不开"的条目用上限（`EVAL_RULES.md` 第 8 节 A）
   - 填：类别 **0** ／ fault **无** ／ stage 不适用 ／ gold_verifiable **能**（能在那个实验里找到或算出 gold）
   - 备注写 gold 对应哪个实验、数据库缺了什么信息；这样"为什么有歧义"留在备注里，不另选类别 2

   **(b) agent 没有单独列出 gold 那一次**
   - 认法：机器判 `wrong`。原文有几次单独实验和（或）合并结果，gold 等于其中某一次；agent 报的是合并结果或另一次，有出处，但没有把 gold 那一次单独列出来
   - 填：类别 **2** ／ fault **gold** ／ stage 不适用 ／ gold_verifiable **能**（能在那一次实验里找到 gold）
   - 理由：数据库没记是哪一次（非小鼠物种按 DrugAge 规则本来就不记，见 9c），只看记录一个认真的读者也不知道该报哪个数，所以不算 agent 漏了。如果正文的主要结论用的就是 agent 报的那个数（比如合并结果），备注里写上
   - 备注写各次实验的值、合并值、gold 对应哪一次

3. **怎么看表里的显著性**
   - 一般标准是 p < 0.05；`ns` 是不显著
   - 先读表格底下的脚注：同一张表里不同的星号可能代表不同的检验、不同的指标（比如一个星号是中位寿命，两个星号是最大寿命）。p 值那一列也要看清是给哪个指标的

4. **gold 是 0 或很小的整数时，忽略"gold 在原文"那一栏的提示**
   - 程序是在全文里搜这个数，0、1、2 到处都是，提示几乎都是巧合。要自己去原文找

5. **"原文里在哪"写"没找到"，不代表 agent 错了**
   - 程序只在同一行里找能算出这个数的两个数；对照组和给药组在表里是上下两行时，它找不到。去 agent 引用的那张表自己算一遍

6. **gold 记录里的品系、性别和原文不一致时**（11-29 练习时定）
   - 判的是寿命数字的行：不改类别，备注记下
   - 判的就是品系或性别那一行：原文明确写了另一个品系（例如方法部分说所有寿命实验都用 TJ1060，gold 写 N2）→ 类别 1 ／ fault gold ／ gold_verifiable 不能，备注写原文出处

7. **百分位能不能当最大寿命**（11-29 练习时定，同日修订）
   - 论文自己定义了最大寿命（方法部分的定义，或正文讲最大寿命时引用的就是这一列），按论文的定义
   - 论文没有定义时，**90% 死亡时间（90th percentile）**或**活得最久的 10% 的平均寿命**都当作最大寿命。这是领域里的常见做法：最后一只死亡的天数只取决于一只动物、很不稳定，所以通常用高百分位代替；小鼠研究检验最大寿命的标准方法（Wang–Allison 2004, *Mech Ageing Dev*）比较的就是活过 90th percentile 的比例
   - **最后一只死亡的天数**（最长寿那只活了多久）也算最大寿命：这是最原始的定义，只是不稳。论文没报最大寿命、只给了逐日存活表时，DrugAge 有时就是从表里取对照组和处理组的最后死亡日算的（区间取结束那天）（11-29 补）
   - 备注写明用的是哪个指标（例如"按 90% Mortality 当最大寿命""按最后死亡日当最大寿命"）
   - DrugAge 的文档没写它对最大寿命用哪种定义

8. **找 gold 从哪来时，先看作者报告了什么，再看显著性，最后才自己算**（11-29 练习时定）
   - 背景：DrugAge 多半照抄作者自己给出的百分比和结论；agent 倾向于用表里的原始数据自己算。两边常因此对不上
   - 第 1 步：作者有没有直接给出这个百分比（比如表里的"Change in Mean (%)"一列），或者把这个指标当作一个结果来讨论？有的话，gold 多半就是它（可能还会把几次实验平均，或者四舍五入）
   - 第 2 步：作者对它的结论是显著还是不显著？不显著时，DrugAge 可能记 0 并标 NS（见第 1 条）；但不显著不等于一定记 0
   - 第 3 步：以上都没有，才用原始数据自己算
   - 作者只列了原始数据、没有把它当结果报告时（比如只列了 90% 死亡天数、没给变化百分比），DrugAge 可能空着；这时 agent 自己算出的数不是编的，备注写明"作者没报告这个百分比"
   - 例子（都是练习表以外的情况，不涉及具体答案）：同样是不显著，有的论文作者明确讨论了最大寿命，DrugAge 记了 0；有的只列了天数，DrugAge 空着

9. **数在 agent 拿不到的材料里：输入缺附件**（11-29 练习时定，两人独立判出同一选法）
   - 认法：gold 的数在论文的补充材料里（补充表、补充图），但这篇的补充材料不在 PMC 开放获取库里，我们的输入（`data/inputs/`、`data/supp/`）里没有；正文只有定性描述（如"显著延长"）。agent 通常写"没报告"
   - 填：类别 **12** ／ fault **说不清** ／ stage 不适用 ／ evidence 一般是预填的"不适用"
   - gold_verifiable：自己去 PMC 页面下载补充材料查到了 → **能**；没查 → **不确定**。正式标注时不必每行都去下载
   - **备注以"【缺附件】"开头**，再写数在哪张补充表、我们的输入里没有附件、正文写了什么。类别 12 和"说不清"别的情况也会用，统计时按这个标记把这类行单独数出来
   - 规模（关键词粗筛）：test 97 篇里约 15 篇正文提到补充材料但没有附件；正式 99 行里 15 行来自这些论文，其中 11 行是 missed

10. **agent 照抄了原文里的区间**（如"14–22%"）（11-29 讨论定）
   - evidence 选**原文支持**（区间是原文写的）
   - 填：类别 **9** ／ fault **agent** ／ stage **报告**（见 6b）

11. **作者自己给了百分比，DrugAge 照抄作者的数，没按"有中位数就填中位数"**（11-29 讨论定）
   - 找 gold 时先找作者自己写的百分比（同第 8 条）。DrugAge 照抄作者、没按中位数规则，**不算 gold 错**，备注记一句（例如"DrugAge 用作者的平均寿命百分比，表里另有中位数"）
   - agent 报的是中位数、gold 是作者自己写的平均数（或反过来）：类别 **3** ／ fault **说不清** ／ gold_verifiable **能**；备注写两边各用的什么。理由：gold 照抄作者不算错，agent 报中位数又符合 DrugAge 文档的规则，两边都说得通
   - 练习中见过的：DrugAge 会把几次实验作者给的百分比取平均；有时去尾不四舍五入

12. **gold 很可能是从图上估的数**（正文和表里都没有）（11-29 讨论定）
   - gold_verifiable 选**不确定**

13. **数据库的品系和论文是两个真实存在的不同品系**（如 BY4741 vs 论文的 BY4742，交配型不同）（11-29 讨论定）
   - 按第 6 条：类别 **1** ／ fault **gold** ／ gold_verifiable **不能**
   - 不选 10：10 只管写法、格式问题（同一个东西写得不一样），这里是两个不同的品系

14. **论文没报这个指标，DrugAge 用论文给的数自己算了一个，agent 写"没报告"**（11-29 讨论定）
   - 认法：gold 有数；作者没把这个百分比当结果报告；但 agent 的输入里有表（包括补充表）给出了处理组和对照组的数，只用减法和除法就能算出 gold
   - 填：类别 **12** ／ fault **agent** ／ stage **计算** ／ gold_verifiable **能**
   - 理由：提示词允许它算（"You may compute a percent change if the paper gives both the treated and the control value"），"not reported"只该用于论文没给数的情况
   - **备注以固定标记开头**，统计时分开数：
     - 【表内两组数】：表里直接有这个指标的两组数（如两组的 90% 死亡天数）
     - 【生存表推算】：要从逐日存活表推出来（如最后死亡日）
   - 数只在图上 → 不适用本条，按类别 4；附件不在我们的输入里 → 按第 9 条

15. **gold 空着，agent 给了数**（11-29 讨论定，第 9 节速查表随之拆成两行）
   - 作者报告了这个结果（给了百分比或当结果讨论），数据库漏记 → 类别 **1** ／ fault **gold** ／ gold_verifiable **不确定**（gold 为空时这一列都选不确定）
   - 作者没报告，是 agent 用原始数据自己算的（第 8 条说的情况）→ 类别 **12** ／ fault **说不清** ／ gold_verifiable **不确定**；备注写"作者没报告这个百分比"和 agent 怎么算的

   **第 14、15 条的共同原则**：标准答案以 DrugAge 记了什么为准。数据库记了、agent 能算没算 → 怪 agent；数据库没记、agent 自己算了 → 说不清。**这条只用来判 agent 没报或自己算了该怪谁**；数据库的数和论文对不上时（第 1、6、13、16 条），仍判 gold。

16. **DrugAge 的数和论文对不上，像是用错了对照**（11-29 讨论定）
   - 认法：按论文写的对照算不出 gold，换一个对照值（另一张表的、另一次实验的）才算得出。例：练习表以外的一篇，DrugAge 5 条都要按对照 25 天才算得出，论文表里对照是 15 天
   - 填：类别 **1** ／ fault **gold** ／ gold_verifiable **不能**；备注写按哪个对照能复现 gold

## 9b+. 练习后讨论过的问题（2026-11-29，已全部定下）

1. DrugAge 把"无显著影响"记成 0 → 9b 第 1 条
2. agent 照抄正文里的区间 → 9b 第 10 条
3. 同一剂量做了几次实验，DrugAge 只记一次 → 9b 第 2 条
4. 数在 agent 拿不到的材料里 → 9b 第 9 条
5. DrugAge 照抄作者的百分比、不按中位数规则 → 9b 第 11 条
6. gold 像是从图上估的 → 9b 第 12 条
7. 品系只差一位（BY4741 vs BY4742）→ 9b 第 13 条
8. 论文没报、DrugAge 自己算了、agent 没算 → 9b 第 14 条
9. gold 空着、agent 自己算了 → 9b 第 15 条
10. DrugAge 用错了对照 → 9b 第 16 条

### 正式标注中遇到的新情况（冻结后记这里，不改规则）

格式：行号 ／ 谁遇到的 ／ 情况 ／ 先按哪条标的。全部标完后两人一起看，决定报告里怎么说明。

1. **第 1 行**（17‐α‐estradiol · max，NAV）／ Lijuan ／ **agent 算了但有意不报**：日志第 26 步 Python 算出 EST male pooled max = 4.94（和 gold 5 一致），提交时写 not reported；同一篇只在作者正文写了百分比时才填 max（ACA 填了，EST 全写 not reported）。第 14 条默认 agent"没算"，stage 写的是「计算」；这里按 6b 的顺序问，定位、读取、计算都对，错在最后一步 → 先按第 14 条标类别 12 ／ agent ／ 能，**stage 选「报告」**。查日志用 `python3 scripts/trace_row.py 行号`
   - **第 32 行同**（17‐α‐estradiol 雌性 · max，同一次 NAV 运行）／ Lijuan：Table 1 雌性合并 90% 死亡年龄 1072 → 1068，Python 第 26 步算出 −0.37（取整 = gold 0，也可能是 DrugAge 按不显著记 0），提交时写 not reported；报了就在 0.5 容差内判对 → 12 ／ agent ／ 报告 ／ 能
2. **第 48–51 行**（贝特类药物，PMC3651519）／ Lijuan ／ **DrugAge 在单次实验和三次重复之间取增幅更大的那行**（观察，不是规则）：Table 1 的 10 µM 都有 n=1 和 n=3 两行，对照 21.6 天。clofibrate 25.1（+16%）对 23.0（+6.5%），DrugAge 记 16；bezafibrate 22.9（+6.0%）对 24.4（+13%），记 13；fenofibrate 25.6（+18.5%）对 23.7（+9.7%），记 19。三条都取了较大的那个，不固定取单次或平均。第 48–50 行按「取第一行」的评分问题标了 11 ／ 评分规则 ／ 能（agent 两行都报了）
3. **第 67 行**（Minocycline 100 µM · avg，FT）／ Lijuan ／ **agent 自己把重复实验合并成平均值**：Figure 1 原始数据（fig1-data1）中第 1 天开始给药做了五次（36、33、51、30、48%），正文报 48%；DrugAge 一次一条记了五条，任一都算对。agent 报了五次的平均 39.6（论文里没有这个数），日志写明是有意合并。和 GYY4137（第 27–29 行，DrugAge 取平均 → 判 gold）方向相反，按「谁造了论文里没有的合并值就算谁」→ 先标 12 ／ agent ／ 报告 ／ 能

## 9c. DrugAge 自己的整理规则（2026-11-29 查的官方文档）

来源：DrugAge 网站帮助页（HAGR Help 的 DrugAge 一节）；数据库论文 Barardo et al. 2017, *Aging Cell* 16:594（PMC5418190）正文和补充材料的 "Database curation" 一节。判 gold 时用得上的是这些：

- **"平均寿命变化"有中位数就填中位数**，没有才填均值；网站上这一栏就叫 "Avg/Med Lifespan Change"。变化按总寿命算，不按开始给药后的剩余寿命算。所以论文同时给了均值和中位数时，gold 对应的是中位数
- **给药起始年龄、给药时长、最大寿命显著性、体重变化只对小鼠填写**。线虫、果蝇等其他物种，这几栏按规则不记，所以同一剂量、不同给药时段的几条记录本来就分不开
- **每一条记录是一项研究里的一次寿命实验**，同一化合物可以有好几条，甚至互相矛盾；参数（品系、剂量、性别等）有才记
- **收录门槛**：化合物至少在一次实验里显著延长了平均、中位或最大寿命；收进来以后再补上矛盾结果和阴性结果
- **不收的实验**：没有对照或没有统计分析的（整理者可以破例，比如大规模筛选）；患病或短寿品系；非标准饮食（如高脂）或非标准环境（如高温、低温）；突变品系（如敲除基因）；多种化合物合用；非英文、PubMed 没收录的论文。所以 gold 不应该来自这些实验
- **公开文档没写的**：同一剂量做了几次实验时取哪一次、还是取合并结果；"无显著影响"怎么记成数字。遇到这类情况，备注里如实写数据库取了哪一个，不要推测它为什么这样取
- 数据库记录的品系或性别和论文不一致时（比如论文用的是突变品系，数据库写 N2），只记事实，不推测原因

## 10. 标注纪律

1. **独立**：标完之前不讨论、不看对方的表格。
2. **按顺序标**，不要跳着挑容易的先做。
3. **每行都要把 4 个下拉菜单填满**。实在判断不了就选"说不清"或"不确定"，不要空着。
4. **备注要具体**：写"查了 Table 2 和补充表 S1，没找到 −0.85"，比写"找不到"有用得多。
5. **记下时间**：在 README 工作表里写上你总共花了多久，报告里要用。
6. **遇到本指南没覆盖的情况**：按你的判断填，在备注里写"指南未覆盖"，讨论时一起定规则。

---

## 11. 标完之后

1. 在 `4/curateai/` 目录下运行下面这条命令，算两人的一致率（或者直接让 Claude 跑）：
   ```
   python3 scripts/annotate.py kappa annotation/dev_practice_lijuan.xlsx annotation/dev_practice_yuemeng.xlsx
   ```
   它会输出每一列的 κ，并在 `annotation/` 下生成一份"分歧清单"（CSV）。κ ≥ 0.6 算可以接受，≥ 0.8 算很好。`stage` 的 κ 只在**两人都选了 fault = agent** 的行上算（否则大量"不适用"会把一致率虚高）；`stage` 和 `fault` 对不上的行会先列出来，要先改好。
2. **两人一起讨论分歧清单上的每一条**，商量出一个最终答案，填进一份新的表格（比如另存为 `dev_practice_final.xlsx`）。
3. 把讨论中定下来的新判断标准，补进本指南和 `EVAL_RULES.md` 第 6 节。
4. 汇总最终结果：
   ```
   python3 scripts/annotate.py summary annotation/dev_practice_final.xlsx
   ```

**练习阶段（开发集）的建议**：两人先一起把第 8 节的 6 个例子在表格里找到、填一遍，再一起标 5 到 10 条新的，边标边讨论。练习的目的是统一标准，所以这一轮**可以讨论**。到了正式样本，才必须独立标。

---

## 12. 常见问题

**Q：点 `paper_link` 打不开或者要求验证？**
A：PMC 有时会弹出人机验证，照常完成就行，这是给人用的网页。如果还是打不开，就用本地文件（方法 C）。

**Q：补充材料在网页上下载不了？**
A：看 `data/supp/PMCxxxxxxx/` 文件夹，里面是已经下载好的原始文件。

**Q：一行的 `agent_other_rows` 很长，看不过来？**
A：先只看和 gold 剂量、性别相同的那几行。其他剂量的行一般是别的实验，可以不管。

**Q：我觉得 gold 和 agent 都不对？**
A：按"主要原因"选类别，fault 选你认为主要责任的一方，其余写进备注。

**Q：一行要花多久？**
A：大部分 2 到 5 分钟。需要翻原文、算百分比的，可能要 10 分钟。练习阶段慢一点很正常。
