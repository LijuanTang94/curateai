# CurateAI

Can an Agent Reproduce a Hand-Curated Scientific Database?（CSYE 7380 期末项目，Lijuan Tang、Yuemeng Zheng）

以 DrugAge 为标准答案，让模型读 PMC 开放获取论文，独立填出化合物、物种、品系、剂量、性别、寿命变化等字段，按字段算准确率，并人工标注失败类型。

## 先读哪些文件

| 文件 | 内容 |
|---|---|
| `REQUIREMENTS.md` | 课程要求、评分表、老师的原始设计、已定的设计决定 |
| `PROJECT_LOG.md` | 按时间记录做过什么、为什么、结果如何 |
| `EVAL_RULES.md` | 数据划分和评估规则（test 之前冻结） |
| `OA_BIAS.md` | 只用开放获取论文带来的样本偏差 |
| `annotation/ANNOTATION_GUIDE.md` | 失败类型的标注指南 |
| `ANALYSIS_PLAN.md` | 分析计划（参照 PhenoAge 示例逐项改过；test 之前冻结）：三个条件、分层、指标、敏感性探针 |
| `AGENT_DESIGN.md` | 工具 agent 的设计说明（实验条件、工具、日志、上限） |
| `CHECKPOINT.md` | 一页进度总结（英文，待交） |

## 目录

- `scripts/`：下载数据、预处理、跑模型、基线、评估、生成标注表
- `data/`：不提交，只保留样本划分文件（`pilot10.json`、`dev30.csv`、`sample150.csv`）和分层、探针清单
- `runs/`：每次运行的原始输出。`claude-sonnet-5/` 下 `dev_*` 是 dev，`sample_*` 是 test（FT0 = `*_v3_clean`，FT = `*_ft`，NAV = `*_nav`）；`baseline_prior/`、`baseline_regex/` 是两个 baseline
- `tests/`：不调用 Claude 的单元测试（见下面"测试"）
- `annotation/`：标注指南和两人的练习表；`annotation/sealed/` 不进仓库

## 失败类型标注 / Error annotation

两位标注者各自独立标同一份表格，每一行是一个没被自动评分判对的字段。要填 5 列：错误类别、错在哪一方、失败阶段（定位 / 读取 / 计算 / 报告）、gold 能否核实、备注。下拉选项中英并列。完整说明见 `annotation/ANNOTATION_GUIDE.md`，开头有英文摘要。

Two annotators label the same sheet independently. Each row is one field the automatic scorer did not mark correct. They fill five columns: error category, fault (agent, gold, paper, scoring rule), failure stage (Locate / Read / Compute / Report), whether the gold value is verifiable, and a note. All dropdown options are bilingual. See `annotation/ANNOTATION_GUIDE.md`, which opens with an English summary.

```bash
python scripts/annotate.py make runs/claude-sonnet-5/dev_v3_clean data/dev30.csv dev_practice
python scripts/annotate.py make runs/claude-sonnet-5/dev_v3_clean,runs/claude-sonnet-5/dev_ft,runs/claude-sonnet-5/dev_nav data/dev30.csv dev_practice2 --rows 15
python scripts/annotate.py kappa annotation/dev_practice_lijuan.xlsx annotation/dev_practice_yuemeng.xlsx
python scripts/annotate.py summary annotation/dev_practice_final.xlsx --en
```

判"失败阶段"时看工具 agent 的运行记录：`show` 按顺序列出每次工具调用和模型的简短说明，`seen` 查某段原文在哪一项、agent 有没有打开那一页或搜到那一行。以工具调用为准，模型自己的说明只作参考；模型的思考内容没有保存。

To label the failure stage, read the tool agent's trace. `show` lists every tool call in order with the agent's short notes. `seen` finds where a piece of text is in the paper and whether the agent opened that page or searched for that line. Go by the tool calls; treat the agent's own notes as a hint only. The model's thinking is not saved.

```bash
python scripts/trace_view.py show runs/claude-sonnet-5/dev_nav PMC2603168
python scripts/trace_view.py seen runs/claude-sonnet-5/dev_nav PMC2603168 "Where significant, PG"
```

## 复现

分两层：**重新打分**只用仓库里已有的原始输出，不调用模型；**重新跑模型**要已登录的 `claude` 命令行，会占用额度，而且 Claude 命令行设不了温度和种子，重跑的输出不会逐字相同。报告里的数字都来自第一层。

### 1. 环境和数据

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt         # 含 Docling（会装 torch），要几分钟
python scripts/fetch_data.py            # 下载 DrugAge 和 pilot、dev、test 三组论文到 data/
python scripts/preprocess.py            # 论文 XML 和补充材料转成 data/inputs/<PMCID>.md
```

- `fetch_data.py` **不会重新抽样**：样本划分文件在仓库里，已经存在就直接用。它会检查 DrugAge 是不是抽样时的 2024-11 版（3,423 条），不是就报警告：DrugAge 更新后，打分里"gold 区分不开"的判断（`EVAL_RULES.md` 第 8 节 A）会变
- 带 PDF 补充材料的论文，换一台电脑预处理出来的文本可能不同（OCR 和 PDF 解析依赖本机环境；同一台电脑上重复跑结果相同）。跑实验用的输入的 sha256 在 `data/inputs_sha256.txt`，在 `data/inputs/` 里运行 `shasum -a 256 -c ../inputs_sha256.txt` 核对。重新打分不需要论文原文，不受影响
- 三份样本（pilot、dev、test）的抽法写在 `fetch_data.py` 开头。`python scripts/fetch_data.py --check-splits` 用抽样那天的 PMCID 映射和 S3 清单快照（`data/idconv.json`、`data/s3_listing.json`，已提交）重新抽一遍，逐条核对仓库里的三个文件，不写任何文件
- 在一台 Mac 上从新克隆走一遍：装依赖约 30 秒（pip 有缓存时）、下载约 1 分钟、预处理 135 篇约 12 分钟（PDF 补充材料用 Docling，最慢）
- `preprocess.py` 也可以只处理几篇：`python scripts/preprocess.py PMC3090488 PMC5741975`

### 2. 重新打分（不调用模型）

```bash
# dev：FT0 / FT / NAV
python scripts/evaluate.py runs/claude-sonnet-5/dev_v3_clean data/dev30.csv
python scripts/evaluate.py runs/claude-sonnet-5/dev_ft data/dev30.csv
python scripts/evaluate.py runs/claude-sonnet-5/dev_nav data/dev30.csv
# test：把 dev 换成 sample，gold 换成 data/sample150.csv
python scripts/evaluate.py runs/claude-sonnet-5/sample_v3_clean data/sample150.csv
python scripts/evaluate.py runs/claude-sonnet-5/sample_ft data/sample150.csv
python scripts/evaluate.py runs/claude-sonnet-5/sample_nav data/sample150.csv
# baseline（不用大模型）的输出也在仓库里，用同一个 evaluate.py 打分
python scripts/evaluate.py runs/baseline_prior/sample_v1 data/sample150.csv
python scripts/evaluate.py runs/baseline_regex/sample_v1 data/sample150.csv
```

打分只需要 `data/drugage.csv`（`fetch_data.py` 下载）和 `runs/` 里的输出，不需要论文全文。baseline 的输出可以重新生成：`python scripts/baseline.py prior|regex dev|sample`（regex 要先跑完第 1 步）。

### 3. 重新跑模型（可选）

```bash
CURATEAI_MODEL=claude-sonnet-5 python scripts/run_agent.py dev     # FT0 -> runs/claude-sonnet-5/dev_v3_clean/
python scripts/run_tool_agent.py ft dev                            # FT  -> runs/claude-sonnet-5/dev_ft/
python scripts/run_tool_agent.py nav dev                           # NAV -> runs/claude-sonnet-5/dev_nav/
```

- `run_agent.py` **必须设 `CURATEAI_MODEL=claude-sonnet-5`**，不设的话用的是本地 Ollama 的 `qwen3:8b`。`run_tool_agent.py` 固定用 Claude Sonnet 5
- 要在普通终端里跑：Claude Code 的沙箱里读不到 `claude` 的登录凭证
- 已经存在的输出会跳过，想重跑某篇先删掉它的 `<PMCID>.json`
- test 用 `sample` 代替 `dev`。对照和探针是 split 加后缀：`sample_masked`、`sample_wrongpaper`（`run_agent.py`），`sample_probe`（`run_tool_agent.py`，先跑 `python scripts/make_probe.py data/sample150.csv`）
- test 一共要跑好几个小时，会撞订阅额度；`python scripts/run_test_batch.py <ft0|tools|controls|probes>` 会排队跑完，撞额度就等

## 测试

```bash
python -m pytest            # 10 个测试，不调用 Claude，约 10 秒
```

测试要用两篇 dev 论文的预处理结果：先跑第 1 步，或者至少 `python scripts/preprocess.py PMC3090488 PMC5741975`。

## 分工 / Contributions

> 草稿（2026-11-28，Yuemeng 起草，等 Lijuan 修改确认）。标"进行中"的在交之前更新。

| | Lijuan Tang | Yuemeng Zheng |
|---|---|---|
| 研究问题和设计 | 向老师要题、pilot、研究问题、三个条件和对照的设计（`REQUIREMENTS.md`、`ANALYSIS_PLAN.md`） | 审阅设计；提出 FT0 vs FT 不只差 Python、时间上限不对称等问题（`PROJECT_LOG.md` 9za），改成报告里的写法 |
| 数据 | 抽样、下载、预处理（`fetch_data.py`、`preprocess.py`），输入哈希清单；三份样本可从 9/23 的快照重抽、逐条核对（`fetch_data.py --check-splits`） | 修复复现：不重新抽样、下载三组论文、测试换 dev 论文；在干净环境照 README 验证（PR #2） |
| 模型运行 | FT0 流程（`run_agent.py`）；工具 agent 原型和运行脚本（`papers_server.py`、`run_tool_agent.py`、`run_test_batch.py`）；dev 和 test 的全部运行 | 读代码核对 agent 设计 32 点，发现 dev FT 被截断、Python 工具没有隔离（9y、9zc） |
| 评分和对照 | 评分规则和代码（`EVAL_RULES.md`、`evaluate.py`、`metrics.py`）、baseline、换错文章、遮数字、敏感性探针；test 打分、三个条件的配对比较、超时影响分析（9z） | 确认评分改法 D1–D4（9x） |
| agent 可靠性和开销分析（ANALYSIS_PLAN 9.4、9.5） | 复跑核对 | 完成率、超时、开销、校验退回（`run_stats.py`）；"第一次提交代替超时"的敏感性分析；NAV 撞调用上限的案例；准确率–开销图（`plot_tradeoff.py`）；退回后改了什么；校验器阈值敏感性（`checker_sensitivity.py`，Lijuan 补跑全部 96 篇）；发现 FT0 费用漏算重试 |
| 人工标注（9.1–9.3） | 标注工具和指南（`annotate.py`、`annotation/ANNOTATION_GUIDE.md`）；网页标注台和标注教程（`annotation/web/`、`annotation/tutorial/`）；标注范围（`ANALYSIS_PLAN.md` 9.7） | 进行中：两人各自独立标注、算 κ、失败阶段分析 |
| 报告、slides、展示 | 进行中 | 进行中：9.4、9.5 段落和图；agent 设计、超时和校验部分的 slides |
| 过程记录 | `PROJECT_LOG.md`、进展网页、研究过程文档 | `PROJECT_LOG.md` 9y、9zc |

## AI 工具使用声明 / Use of AI tools

> 草稿，交之前再核对一遍。

**被研究的对象**：Claude Sonnet 5 是本项目测量的模型（FT0、FT、NAV 三个条件）。本地 Qwen3 8B 只在 pilot 里试过。Claude 给自己的运行做的错误标注只封存作第三方参照，不进入结果（`annotation/sealed/` 不提交）；报告里的标注全部由两位作者人工完成。

**作为工作助手**：
- **Yuemeng**：用 Claude Code（Claude Opus 5.5）帮忙读懂代码、写分析脚本（`run_stats.py`、`plot_tradeoff.py`、`checker_sensitivity.py`）、修改 `fetch_data.py`、测试和 README、核对代码和运行日志、起草日志条目和报告段落。这些 commit 都带 `Co-Authored-By: Claude` 标记。所有数字都对照运行记录核对过，脚本由 Lijuan 复跑确认（PR #4、#5）
- **Lijuan**：用 Claude Code（Claude Opus 5.5）写和调试数据管线、三个实验条件、评分、标注工具和网页标注台的代码（`fetch_data.py`、`preprocess.py`、`run_agent.py`、`papers_server.py`、`run_tool_agent.py`、`run_test_batch.py`、`evaluate.py`、`metrics.py`、`annotate.py` 等）；在后台跑 dev 和 test 并监控运行；核对运行记录和打分输出；起草项目日志、分析计划、标注指南和教程、进展网页。研究问题、实验设计和评分规则的取舍由作者决定，所有数字都对照运行记录核对过。Lijuan 的 commit 没有加 `Co-Authored-By` 标记，但上述工作都用了 Claude Code

两位作者对提交的全部内容负责，能解释其中每个设计决定。
