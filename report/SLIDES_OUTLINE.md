# 展示逻辑稿（12/14 课上）

> 2026-12-01 更新：最终用的是 v2 deck（https://claude.ai/artifact/XaSv17XN8RT7oDhjDYEgXu，15 页；丽娟讲 1–8，悦梦讲 9–15），主线改成围绕老师的假设「定性强于定量」；讲稿见 `SPEAKER_SCRIPT.md`。下面是最初的逻辑稿，页码和 v2 不一致。

按评分表：B1 清晰 2 分（问题、方法、结果、意义讲清楚，不超时），B2 答问 6 分（设计取舍、局限，任何一人都能答）。展示时长还没公布，下面按约 10 分钟、12 页排；时间短就删带「可删」的页。幻灯片用英文，标题就是结论。数字都来自报告草稿和 `annotation/annotation_stats.md`。

主线一句话：**agent 的数字确实比名字差，但给工具、让它自己翻论文并没有帮助；而我们能逐格查的分歧里，大多不是 agent 的错。**

## 一、问题（约 2 分钟）

1. **Title** — 题目、两人名字
2. **Curated databases are built by people reading papers; can an agent do it?**
   - DrugAge：专家读论文，记化合物、物种、品系、剂量、性别、平均和最大寿命变化
   - 未经检验的假设：找对段落就能报对数字。模型报错的数和报对的一样精确，看不出错
   - 老师预测的不对称：名字基本对，决定药有没有效的数字不可靠
3. **Research question**（一句话问题原文）+ 三个条件的示意图：FT0 一次读全文 ／ FT 全文 + Python ／ NAV 只给论文 ID，自己翻

## 二、方法（约 2 分钟）

4. **Setup held constant, one thing varied**
   - 150 条随机抽样、97 篇开放获取论文、种子 7380；30 条 dev 调参
   - 不变：同一模型（Claude Sonnet 5）、同一提示、同一证据检查；变：怎么读论文
   - 每个数必须引原文；检查不过退回一次
5. **Scoring was frozen before we looked at the test set**
   - 按条目其他字段对齐，容差 0.5；agent 列多个值时打它自己的主实验
   - 25 条（17%）数据库里分不开，任一匹配都算
   - 规则 11-28 冻结、推送，test 只打一次（commit 可查）

## 三、结果（约 4 分钟）

6. **The asymmetry holds: numbers are 22–25 points below names**
   - 图：`analysis/figures/field_accuracy_sample.png`（或表 1）
   - FT0 数值 60% vs 分类 85%，差 −24.9（CI −33.0 到 −17.4）；regex 基线数值 ≤ 2%
7. **Navigating did not help; the tool agents lost to the time limit**
   - NAV 和 FT 没有差别（−3.3，CI 跨 0）；FT 比 FT0 低 10.7
   - 但 FT、NAV 各超时 10、11 篇；三者都跑完的 84 篇上是 62%、60%、57%
   - 图（可删）：`accuracy_cost_sample.png`，准确率和开销（Yuemeng 讲）
8. **Controls fail when they should**
   - 换错文章 → 全部字段 0%；遮掉数字 → 4,390 行里 1 行给了寿命数
   - 改掉论文里的 gold 数 → 原值从不出现（0/9），新值出现在 8/8 FT、7/8 NAV
9. **Passing the evidence check is not the same as being right**（可删）
   - 约三分之一首次提交被退回，修好的多半是改了引用、没改数（FT 83/121，NAV 120/157）
   - 错的数离得近（中位误差 2–3 点），一半以上没标不确定性
10. **Most disagreements we could inspect were not the agent's**
    - 两人独立标 99 格：category 70/99（κ 0.64），fault 67/99（κ 0.56），讨论后统一
    - 饼图或条形图：数据库 42 ／ 评分规则 25 ／ 说不清 25 ／ agent 4 ／ 论文本身 3
    - 例子各一个：数据库把几次重复平均成一个数（14 格）；agent 把五次重复平均成论文里没有的 39.6（第 67 行）
    - 20 格判对的抽查：两人都确认属实

## 四、意义和局限（约 2 分钟）

11. **What this means for automated curation**
    - 最重要的字段错得最多，而且错得小、不报警，会悄悄进数据库
    - 给工具没改变这一点；限制在时间和一个能靠改引用通过的检查
    - 拿 DrugAge 当标准答案的人要知道：分歧里不少是数据库自己的记法
12. **Limitations and next steps**
    - 测的是和 DrugAge 一致，不是对错；有些数根本不在输入里（缺附件、表格转坏、只在图里）
    - Python 没隔离：527 次调用都没碰仓库、gold、网络，只能说没观察到访问
    - 每个条件只跑一次、一个模型
    - 下一步：真沙箱、给图、重复跑、出开放获取子集、按实验核对的检查

## 分工（两人都要上台，约 55 : 45）

展示：
- Lijuan：1–6、11（问题、设计、主结果、意义），约 5.5 分钟
- Yuemeng：7–10、12（超时和开销、对照、证据检查、标注、局限和下一步），约 4.5 分钟。标注两人各一半，讨论中的几处关键纠正是她发现的

收尾工作：
- Lijuan：报告 Problem、结果、Significance 定稿，其余 slides，整体统稿
- Yuemeng：Next steps 定稿，她讲的 7–10、12 页 slides，README 的复现步骤

助教代码审查（A4，全员都要能讲）：
- Lijuan 主讲评分（`evaluate.py`）和数据管线（抽样、下载、预处理）
- Yuemeng 主讲工具 agent（`run_tool_agent.py`）和 MCP 服务器（`papers_server.py`）

报告的 Contributions 照实际工作写，不按这个比例调。

## 演示（A2 2 分，待定）

和助教沟通过按研究来讲。现场跑一篇（`trace_view.py` 看它翻了哪些页）的话，选一篇短论文、提前跑一遍留录屏备用，放在第 8 页之后。

## 答问准备（6 分，最重要）

最可能被问的，每人都要能答：

- 怎么保证 agent 没偷看 gold？（服务器只读这一篇；三个对照；527 次 Python 调用逐条查过）
- 为什么 FT 比 FT0 低？是工具的问题还是时间？（超时；84 篇子集上差距很小；整条流程对比，不是只比工具）
- κ 为什么不高？evidence 为什么不报 κ？（判法分歧集中在几类，讨论后统一；evidence 66/67 一类占绝大多数，κ 没意义）
- 42 格怪数据库，凭什么？（每格都对过原文，备注写了出处；默认 gold 正确，只有原文证据才判 gold）
- 评分规则错了 25 格，为什么不改？（冻结在先，改了就是看着 test 调规则；记为局限）
- 150 条够吗？（置信区间宽，FT 和 NAV 的差异就是不显著；结论只说不对称成立、导航没帮上）
