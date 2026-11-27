# 工具 agent 设计说明 / Tool-agent design

> 给 Yuemeng。2026-11-18 写，Lijuan 审过方案。
>
> **2026-11-18 更新：原型已经按这份说明写好**（`scripts/papers_server.py`、`scripts/run_tool_agent.py`、`tests/test_papers_server.py`），8 个工具测试都通过，MCP 服务器能连上 Claude。还没有真正跑过论文：电脑上的 Claude 命令行登录过期了。Yuemeng 接手后从第 9 节第 2 步（连接测试）开始，检查、修改，再提交 agent 部分。按这份做，有要改的地方先在这里改、写进 `PROJECT_LOG.md`，再动代码。
>
> 先读：`ANALYSIS_PLAN.md`（参照 PhenoAge 示例改过的方案：三个条件、分层、指标、敏感性探针）、`PROJECT_LOG.md` 第 9l、9m 节、`scripts/run_agent.py`（现在的单次调用流程，很多函数可以直接复用）、`annotation/ANNOTATION_GUIDE.md` 第 6b 节（失败阶段，日志要能支撑它）。

---

## 0. 一句话

**做一个 MCP 工具服务器和一个运行脚本：每次只打开一篇论文的"文件夹"，让 Claude 用工具自己找内容、用 Python 计算、最后提交和现在格式完全相同的 JSON，并把每一步都记下来。** 同一套代码有两种模式，对应研究问题的两个条件。

---

## 1. 两个实验条件

研究问题比较的是：**让模型自己翻论文，会不会改变数字字段和名称字段之间的准确率差距。** 所以两个条件只差"能不能自己翻"，其他全都一样：

| | 条件 FT：全文直接给 | 条件 NAV：自己翻论文 |
|---|---|---|
| 提示里有什么 | 字段定义 + **整篇论文文本** | 字段定义 + 论文编号，**没有正文** |
| 能用的工具 | `python`、`submit_experiments` | `list_contents`、`open_item`、`search`、`python`、`submit_experiments` |
| 模型 | Claude Sonnet 5 | 同一个 |
| 论文文本 | `data/inputs/<PMCID>.md` | 同一份，按段切成"文件" |
| 字段定义 | `run_agent.py` 里 `PROMPT_V3` 的原文 | 同一段原文 |
| 出处核对 | 提交时跑 `check_row`，有问题可以改一次 | 同一套 |
| 上限 | 40 次工具调用、10 分钟 | 同样 |

说明：
- **两个条件都有 Python 计算工具。** 很多 gold 的百分比要用表里的对照组和给药组寿命自己算（例：Nectarine 的 17.6% 要用 Table 1 算出来）。如果只有 NAV 能算，差别就混进了"有没有计算器"，分不清是"会翻论文"的功劳还是"有计算器"的功劳
- 现在的单次调用流程（v3，没有任何工具）作为第三个条件 **FT0**，test 上也跑一次。FT0 和 FT 只差"有没有 Python"，相当于 PhenoAge 示例里的"有代码工具 vs 没有"。它用的是 `run_agent.py`，这份说明里的代码不用管它
- 两个新条件在字段定义之外**多一个 `uncertainty` 字段**（第 4.5、5 节），用来算沉默失败率。FT0 没有这个字段，所以沉默失败率只在 FT 和 NAV 上算

---

## 2. "论文文件夹"是什么样

**老师邮件里的要求**：做一个 agent，读开放获取的原始论文，独立填出同样的字段；agent 只能读它拿得到的东西。他没有具体说文件夹怎么组织。我们的做法如下，**已列入发给老师的问题，等他确认**。

- 所有论文都在本地：`data/inputs/` 下每篇一个整理好的文本文件（135 篇，含 pilot、dev、test），原始 XML 和补充材料在 `data/papers/`、`data/supp/`
- **每次运行只打开一篇论文的文件夹**。agent 拿到一个 PMCID，只能看这篇论文的内容，看不到其他论文，也看不到 DrugAge 的任何文件
- 运行脚本按顺序处理文件夹里的每一篇，所有结果合起来就是"agent 重建的数据库"

**为什么不把所有论文一起交给 agent、让它自己找是哪一篇**：DrugAge 的每一条本来就挂着出处论文，专家整理时也是"拿到一篇论文、从里面抽数据"，不用在一堆论文里找。让 agent 跨论文找，会多出一个"找对论文"的环节，还可能从别的论文里抄到数，我们就测不清它到底是不是读懂了这一篇。

**文件夹里的"文件"怎么来**：不重新预处理，直接把 `data/inputs/<PMCID>.md` 按来源标记切开。`annotate.py` 里的 `_labelled_lines()` 已经能给每一行找到它的来源标记（如 `[Table 2]`、`[Methods > Lifespan assay]`、`[Supplementary file mmc1.xlsx] > sheet Sheet1`）。相邻、标记相同的行合成一个文件。每个文件的名字就是它的来源标记，所以 agent 引用出处时写的标记和 FT 条件里的完全一样，`check_row` 不用改。

一篇论文大概长这样（`list_contents` 的返回）：

```
id  kind          chars  label
s01 section         412  Title
s02 section        3120  Background
s07 section        2985  Methods > Lifespan assay
t01 table          1840  Table 1
f03 figure_caption  610  Figure 3 caption
x01 supplementary  9200  Supplementary file mmc1.xlsx > sheet Survival
```

论文长度：中位数约 49,000 字符，最长约 526,000 字符。

---

## 3. 整体结构

```
scripts/run_tool_agent.py  (新)
  │  对 split 里的每篇论文：
  │  1. 新建空的临时目录，作为 claude 的工作目录
  │  2. 启动 claude -p，挂上我们的 MCP 服务器（只看这一篇）
  │  3. 收集 stream-json 日志
  │  4. 写出 runs/<model>/<split>_<cond>/<PMCID>.json（和现在格式相同）
  ▼
claude -p  (Claude Sonnet 5)
  │  内置工具全部关掉，只剩 mcp__papers__* 这几个工具
  ▼
scripts/papers_server.py  (新，MCP 服务器)
     启动时通过环境变量拿到：PMCID、模式（ft / nav）、输出路径、是否遮数字
     只读 data/inputs/<PMCID>.md 这一个文件
     自己数工具调用次数，实现步数上限；每次调用写一行服务器日志
```

**不用 LangChain / LangGraph。** 老师课上说过不喜欢这类框架，会搭 agent 就不需要它们。

### 命令行参数（2026-11-18 在 CLI 2.1.267 上测过前四项）

```bash
claude -p --model claude-sonnet-5 \
  --tools "" \                          # 关掉所有内置工具（测过：之后只剩 MCP 工具）
  --mcp-config <临时 mcp.json> --strict-mcp-config \   # 只加载我们的服务器（测过：connected）
  --allowedTools "mcp__papers__list_contents mcp__papers__open_item mcp__papers__search mcp__papers__python mcp__papers__submit_experiments" \
  --output-format stream-json --verbose \   # 每次工具调用和返回都在输出里
  --no-session-persistence \
  --system-prompt "<规则手册，见第 5 节>"
```

- FT 模式的 `--allowedTools` 只写 `python` 和 `submit_experiments`
- 这一版 CLI **没有限制轮数的参数**，所以步数上限在服务器里实现（第 6 节）；时间上限用 `subprocess.run(..., timeout=600)`
- 和 `run_agent.py` 一样，去掉环境变量 `CLAUDE_CODE_OAUTH_TOKEN`，在空的临时目录里运行
- 在 Claude Code 的沙箱里跑会因为读不到登录凭证而失败，**要在普通终端里跑**

---

## 4. 五个工具

每个工具的说明要写成一句好懂的白话（老师的比喻：菜单要写清菜里有什么）。下面的英文就是放进工具 docstring 的说明。

### 4.1 `list_contents()`（只有 NAV）

> List every part of this paper: sections, tables, figure captions and supplementary files, with an id, a type, a length and its source label.

- 参数：无
- 返回：第 2 节那样的表格（纯文本）

### 4.2 `open_item(item_id, start=0)`（只有 NAV）

> Open one part of the paper by its id. Long parts come back in pages of 8,000 characters; call again with the given start to read the next page.

- 参数：`item_id`（如 `t01`），`start`（从第几个字符开始，默认 0）
- 返回：第一行是 `[来源标记] chars <start>–<end> of <total>`，然后是正文；还有下一页时，最后一行写 `(more: call open_item("t01", start=8000))`
- 错误：id 不存在时返回 `unknown id; call list_contents()`，不要抛异常

### 4.3 `search(query)`（只有 NAV）

> Search the whole paper, including tables and supplementary files, for a word, phrase or number (case-insensitive). Returns up to 20 matching lines with their item id.

- 参数：`query`（字符串，按字面匹配，不支持正则）
- 返回：每行 `t01 [Table 1]: <截取的那一行，前后最多 200 字符>`；超过 20 条时最后写共有多少条
- 数字也能搜，比如 `17.6`，这样 agent 能核对自己的数在不在原文里

### 4.4 `python(code)`（两个条件都有）

> Run a short Python snippet for arithmetic and print the result. Each call is a fresh process: nothing is kept between calls, so define every value you use in the same snippet. No file or network access; 10-second limit.

（"每次调用互不相通"这一句是 2026-11-18 在 dev 上加的：Arbutin 那篇里模型以为变量会保留，连续出了 NameError，最后超时。）

- 参数：`code`
- 实现：`subprocess.run([sys.executable, "-I", "-c", code], cwd=<空临时目录>, timeout=10, capture_output=True)`，只返回 stdout 和 stderr 的前 2,000 字符
- 只用来算数，比如 `(21-17)/17*100`。说明里写清楚，规则手册里也写

### 4.5 `submit_experiments(experiments)`（两个条件都有）

> Submit the final list of lifespan experiments. Each entry must have exactly these fields: (list FIELDS_V3, then uncertainty). The submission is checked; if some numbers cannot be matched to their quoted evidence, you get one chance to fix those rows and submit again.

- 参数：`experiments`，一个对象列表，字段是 `run_agent.py` 里的 `FIELDS_V3` **再加一个 `uncertainty`**，全部是字符串
- `uncertainty`：这一行哪个数拿不准、为什么（例："max lifespan read from a table with two control groups; unsure which applies"）；全都有把握就写 "none"
- 处理：
  1. 字段不全或类型不对 → 返回错误说明，让它重交（不算那一次修改机会）
  2. 对每一行跑 `run_agent.check_row(row, doc)`
  3. **第一次**提交有问题的行 → 返回这些行和问题，让它改了再交（对应现在 v3 的"重试一次"）
  4. 没问题，或者已经是第二次提交 → 把结果写进输出文件，返回 `submitted`。第二次仍不通过的行，像 v3 一样标上 `_failed_check`
- 提交成功后，其他工具都返回 `already submitted`

---

## 5. 规则手册（系统提示和第一条消息）

老师说过，"失控"的 agent 多半是缺一本像样的规则手册。我们的规则手册写清三件事：能去哪、不能去哪、什么算完成。

**系统提示**（两个条件相同）：

> You extract structured data from one scientific paper. Use only the tools you are given and only this paper. Do not use prior knowledge of any database. Do not estimate values from figures. Use the python tool for any calculation. You are done when submit_experiments returns "submitted".

**第一条消息**：

- 两个条件都以 `PROMPT_V3` 的原文开头（字段定义一个字都不改，否则两个条件就不可比）
- 结尾的 `PAPER:` 部分：
  - FT：后面接整篇论文文本，和现在一样
  - NAV：改成一句 "The paper is PMCID <id>. It is not included here: use list_contents, open_item and search to read it."
- 两个条件都加两句：
  - "For each experiment, also fill `uncertainty`. Write a note only when you have a specific reason to doubt a value you reported: for example, the paper gives two different numbers for it, the control value needed to compute it is missing, or the text and a table disagree. Name the value and the reason in one sentence. Otherwise write `none`. A value you computed from numbers stated in the paper is not uncertain for that reason alone."
  - （2026-11-18 在 dev 上收紧过。原来的写法是"说出你对哪个值不确定、为什么"，FT 有 78% 的行都写了不确定。）
  - "When you are done, call submit_experiments once with all experiments."

---

## 6. 上限

| 上限 | 数值 | 怎么实现 |
|---|---|---|
| 工具调用次数 | 40 次（`submit_experiments` 不计） | 服务器计数；到了上限，其他工具都只返回 "step limit reached: call submit_experiments now" |
| 时间 | 10 分钟 | 运行脚本里 `subprocess.run(timeout=600)` |
| 单次读取 | 8,000 字符 | `open_item` 分页 |
| 搜索结果 | 20 条 | `search` 截断 |
| Python | 10 秒、2,000 字符输出 | `python` 工具 |

**到了时间上限还没提交**：输出文件照样写，`experiments` 为空，`timed_out` 记为 true。评分时这篇的所有字段算 `not_found`，报告里单独统计有几篇撞了上限。

40 次和 10 分钟是起始值。**只能在 dev 上调**，冻结后不能再改。

---

## 7. 日志：要记什么、存在哪

失败阶段的标注（定位 / 读取 / 计算 / 报告）全靠这份日志。没有日志，就分不清"没找到"和"找到了但读错"。

每篇论文在 `runs/claude-sonnet-5/<split>_<ft|nav>/` 下留三个文件：

| 文件 | 内容 |
|---|---|
| `<PMCID>.json` | 最终结果，**和现在 `run_agent.py` 的输出格式相同**（`pmcid`、`fed_pmcid`、`model`、`experiments`、`cost_usd`、`seconds`、`verification`……），外加一个 `agent` 字段（见下） |
| `<PMCID>.stream.jsonl` | `claude -p` 的 stream-json 原样保存，一字不改 |
| `<PMCID>.tools.jsonl` | 服务器日志，每次工具调用一行：序号、时间戳、耗时（毫秒）、工具名、参数、返回的字符数、是否撞了上限 |

查看这些记录用 `scripts/trace_view.py`（`show` 列步骤，`seen` 查某段原文 agent 有没有看到）。有两个限制（2026-11-18 发现）：stream 里的 thinking 只有签名、没有文字；tools.jsonl 只存每次结果的前 300 字（python 存全文），所以 `seen` 是用论文重建页面来判断的。

`agent` 字段：

```json
{"condition": "nav", "tool_calls": {"list_contents": 1, "open_item": 6, "search": 4, "python": 2},
 "n_tool_calls": 13, "items_opened": ["t01", "s07", "x01"], "python_used": true,
 "python_outputs": ["17.6", "2.7"],
 "submit_attempts": 2, "hit_step_limit": false, "timed_out": false, "num_turns": 15}
```

`python_outputs` 是每次 Python 调用打印出来的数字（按调用顺序）。分析时用它判断"这个算出来的数有没有真的用 Python 算"（`ANALYSIS_PLAN.md` 第 3 节的 Python 使用率）。

**因为输出格式不变，`evaluate.py` 和 `annotate.py` 不用改就能用。** 之后再给 `annotate.py` 加一列提示：gold 的数出现在哪个文件，agent 有没有打开过它，标"定位"时用。

**运行时把每一步打印到屏幕上**（老师 Week 6 的做法，例如 `Step 3: open_item t01 (1,840 chars, 0.1 s)`），方便调试，也方便答辩时演示。

---

## 8. 两个对照怎么跑

和现在的 `run_agent.py` 用同样的 split 后缀，直接复用里面的 `load_items()`、`paper_text()`、`mask_numbers()`：

- `dev_wrongpaper` / `sample_wrongpaper`：服务器打开的是另一篇论文（固定轮换）
- `dev_masked` / `sample_masked`：服务器读到的文本里所有数字都换成 `[NUM]`。这时 `check_row` 一定会失败，所以和 v3 一样，遮数字时不做出处核对

另外两种运行（细节见 `ANALYSIS_PLAN.md` 第 6、7 节）：

- `sample_probe`（敏感性探针）：服务器读 `data/inputs_probe/<PMCID>.md`（把印着 gold 的那个数改掉的论文），只跑探针挑出的那几篇（test 9 篇、dev 3 篇）。改论文和挑条目的脚本是 `scripts/make_probe.py`，已经写好
- `dev_rep2`、`dev_rep3`（重复运行）：和 `dev` 完全一样，只是输出到不同的目录。`load_items()` 里把这两个后缀当作 `dev` 处理

---

## 9. 开发顺序

按老师 Week 6 讲的顺序：**先把每个工具单独测好，再测连接，最后才拼成 agent。** 每一步做完提交一次。

| 步骤 | 做什么 | 怎么算做完 |
|---|---|---|
| 1 | 写 `papers_server.py` 里切文件的函数和五个工具，**先不接 Claude** | `tests/test_papers_server.py` 用 dev 的 2–3 篇论文测：`list_contents` 列出的文件拼起来等于原文（Nectarine，PMC3090488：27 个部分，已验证可行）；`open_item` 分页不丢字；`search("nectarine")` 返回的每一行都带正确的文件 id；`python` 能算、超时会停；`submit_experiments` 对缺字段的输入报错。注意：Nectarine 的 gold 17.6% 在原文里**搜不到**，只能用 Table 1 的数算出来，可以拿它测"agent 会不会用 Python 算" |
| 2 | 连接测试（"say hello"） | 在普通终端里，用 `--tools ""` 加上我们的服务器，让 Claude 调一次 `list_contents` 再回一句话。stream-json 里能看到这次工具调用 |
| 3 | 写 `run_tool_agent.py`，跑 **1 篇** dev 论文 | 三个输出文件都在；`evaluate.py` 能读结果；屏幕上每一步都打印出来 |
| 4 | dev 上 3–5 篇，两个条件都跑 | 没有撞上限；看日志，确认 agent 的行为说得通（会打开表格、会用 Python 算百分比） |
| 5 | dev 全部 30 条，两个条件 + 两个对照 | 和 v3 的 dev 结果放在一起比；有问题只在 dev 上改 |
| 6 | **冻结** | 提示、工具、上限都不再改；打 git tag `agent-frozen`；写进 `PROJECT_LOG.md` |
| 7 | 冻结后的 dev 重复运行（可做） | `dev_rep2`、`dev_rep3` 两个条件都跑完 |

预计费用：不知道，第 4 步之后按 dev 的实际花费估算 test 要多少，写进 `PROJECT_LOG.md` 第 10 节。

---

## 10. 不要做的事

- **不上网**，不接 PubMed、ChEMBL 等外部数据（9 月已经否决过，理由见 `PROJECT_LOG.md` 第 9i 节）
- **不在 test 上调任何东西**，test 冻结后只跑一次
- **不改 `PROMPT_V3` 里的字段定义**，改了两个条件就不可比
- **不让 agent 看到 gold**：服务器只读 `data/inputs/`，不碰 `data/*.csv`、`data/*.json`
- 不做网页界面或 demo（评分表给界面 0 分）

---

## 11. 答辩时会被问到、要能回答的

这部分是 Yuemeng 做的，但评分要求**两个人都能讲**，Lijuan 也要读懂：

- 为什么两个条件都给 Python？（第 1 节）
- 为什么一次只给一篇论文？（第 2 节）
- 40 次、10 分钟是怎么定的？撞上限的有几篇，算对还是算错？（第 6 节）
- 怎么知道 agent 没偷看数据库？（第 5、10 节；遮数字对照）
- 你怎么判断它是"没找到"还是"读错了"？（第 7 节；日志 + 出处）

---

## 12. 待确认

| 问题 | 现状 |
|---|---|
| 老师是否认可"一次只给一篇论文的文件夹"的设计 | 已列入给老师的邮件，邮件还没发 |
| 40 次 / 10 分钟够不够 | dev 第 4 步后再定 |
| 在普通终端里完整调用一次 | 还没跑。沙箱里只测到连接成功，登录凭证读不到 |
| `uncertainty` 字段会不会被滥用（每行都写"不确定"） | dev 第 4 步看一下分布；如果几乎每行都写，在 dev 上改提示的措辞，冻结前定下来 |
