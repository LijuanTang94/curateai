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
- `data/`：不提交，只保留样本划分文件（`pilot10.json`、`dev30.csv`、`sample150.csv`）
- `runs/`：各模型、各版本提示在 dev 上的输出
- `annotation/`：标注指南和两人的练习表；`annotation/sealed/` 不进仓库

## 失败类型标注 / Error annotation

两位标注者各自独立标同一份表格，每一行是一个没被自动评分判对的字段。要填 5 列：错误类别、错在哪一方、失败阶段（定位 / 读取 / 计算 / 报告）、gold 能否核实、备注。下拉选项中英并列。完整说明见 `annotation/ANNOTATION_GUIDE.md`，开头有英文摘要。

Two annotators label the same sheet independently. Each row is one field the automatic scorer did not mark correct. They fill five columns: error category, fault (agent, gold, paper, scoring rule), failure stage (Locate / Read / Compute / Report), whether the gold value is verifiable, and a note. All dropdown options are bilingual. See `annotation/ANNOTATION_GUIDE.md`, which opens with an English summary.

```bash
python scripts/annotate.py make runs/claude-sonnet-5/dev_v3_clean data/dev30.csv dev_practice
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

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/fetch_data.py            # 下载 DrugAge 和论文到 data/
python scripts/preprocess.py            # 论文 XML 和补充材料转成文本
CURATEAI_MODEL=claude-sonnet-5 python scripts/run_agent.py dev
python scripts/evaluate.py runs/claude-sonnet-5/dev_v3_clean data/dev30.csv
```

跑 Claude 需要已登录的 `claude` 命令行；默认模型是本地 Ollama 的 `qwen3:8b`。
