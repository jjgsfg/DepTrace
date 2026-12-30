# DepTrace

**基于 AST 与 Git 历史的 Python 库跨版本依赖演化与风险传播分析工具**

DepTrace 是一个面向 Python 开源库的静态分析与软件演化分析工具。它不执行目标项目代码，而是从 Git 仓库的指定版本中恢复模块级导入关系，将提交历史聚合到模块粒度，比较相邻稳定版本的依赖边与模块级导出符号，并把局部变更风险沿“被依赖模块 → 导入者”方向传播。最终输出可复核的 JSON、Markdown 摘要和完全离线的交互式 HTML 报告。

> 本仓库是“2026 年开源软件基础课程”个人大作业的实现与实验归档，组员 1 人。成稿文档：[DepTrace_开源软件基础课程大作业.docx](docs/DepTrace_开源软件基础课程大作业.docx) / [PDF](docs/DepTrace_开源软件基础课程大作业.pdf)；排版与复现说明见 [docs/README.md](docs/README.md)。

## 1. 选题与区别

现有课程选题集中在代码质量度量、仓库提交统计、API 破坏性变更、模糊测试、契约式测试和特定框架演化。本项目不重复这些方向，而以**模块级内部依赖图**为主线，将静态导入关系、提交历史和跨版本快照放在同一分析框架内，重点研究两件事：

1. 一个库的依赖结构在相邻稳定版本之间如何变化；变化集中在依赖边还是模块级导出符号。
2. 模块自身的修复/变更风险如何沿反向依赖影响上游导入者，并用“未来窗口是否出现缺陷修复”进行严格的时间切分验证。

题目：**DepTrace：Python 库依赖演化与风险传播分析**。

## 2. 功能

- **AST 依赖扫描**：支持常规包、`src/` 与 `lib/` 布局、单模块分布；识别 `import`、`from ... import`、相对导入、条件导入、函数内延迟导入，以及 `importlib.import_module("literal")` / `__import__("literal")` 形式的字面量动态导入。
- **依赖图指标**：模块数、内部依赖边、入度/出度、加权 PageRank、迭代式强连通分量与传递依赖者。
- **模块历史聚合**：按提交统计模块活跃度、增删行数、作者、首次/末次提交，以及基于提交消息的保守缺陷修复分类。
- **跨版本演化**：通过 `git archive` 在不改动工作树的前提下提取最近稳定标签，计算相邻版本的依赖边 Jaccard、模块增删、模块级导出符号增删，以及逐模块依赖/API 漂移。
- **风险传播**：局部风险由缺陷修复频率、代码变更量、提交活跃度组成；传播风险通过反向依赖的阻尼幂迭代得到，可调节阻尼系数。
- **前瞻验证**：只在截止版本之前构造风险，在未来 180 天内统计缺陷修复标签，输出 AUC、Precision@k、Recall@k 与 Spearman 相关。
- **离线报告**：单个 HTML 文件内置 CSS、JavaScript 与数据，无 CDN 依赖；包含可交互依赖网络、风险明细检索、选中传播解释和版本演化表。

## 3. 快速开始

环境：Python 3.10+、Git。运行时只使用 Python 标准库。

```powershell
git clone https://github.com/jjgsfg/DepTrace.git
cd DepTrace
python -m pip install -e ".[dev]"

# 扫描当前工作树
deptrace scan path\to\repo -o scan.json

# 完整分析指定标签，输出 JSON 与两种报告
deptrace analyze path\to\repo --ref v1.2.0 `
  --history-days 1095 --max-tags 8 `
  --output data\results\repo.json `
  --html data\reports\repo.html `
  --markdown data\reports\repo.md

# 在某个历史版本做严格的前瞻验证
deptrace validate path\to\repo --ref v1.1.0 `
  --history-days 730 --horizon-days 180
```

也可以不安装，直接设置 `PYTHONPATH=src` 后运行 `python -m deptrace ...`。

## 4. 实验数据

实验语料在 `data/corpus.json` 中固定到 2025-12-31 前的最新稳定标签，并记录完整提交哈希。六个目标均为活跃维护、以 Python 实现为主、具有分层内部依赖和规范稳定标签的开源库：

| 项目 | 领域 | 基线版本 | 模块 | 内部依赖边 | 缺陷修复/提交 |
|---|---|---|---:|---:|---:|
| [httpx](https://github.com/encode/httpx) | 同步/异步 HTTP 客户端 | 0.28.1 | 23 | 87 | 60 / 421 |
| [click](https://github.com/pallets/click) | 命令行接口框架 | 8.3.1 | 17 | 60 | 79 / 480 |
| [rich](https://github.com/Textualize/rich) | 终端富文本渲染 | v14.2.0 | 78 | 398 | 110 / 522 |
| [starlette](https://github.com/encode/starlette) | ASGI Web 框架 | 0.50.0 | 34 | 116 | 63 / 473 |
| [marshmallow](https://github.com/marshmallow-code/marshmallow) | 对象序列化与校验 | 4.1.2 | 14 | 30 | 70 / 438 |
| [urllib3](https://github.com/urllib3/urllib3) | 底层 HTTP 客户端 | 2.6.2 | 35 | 142 | 85 / 446 |

固定结果位于 [`data/results/`](data/results/)，其中包括：

- `benchmark.json`：六个库的结构、历史、风险和演化汇总；
- `validation.json`：17 个时间切分观测（15 个同时包含正/负标签，可计算 AUC）；
- `risk_summary.csv`、`validation.csv`：扁平化表格，便于二次分析。

可视化报告位于 [`data/reports/`](data/reports/)；论文插图位于 [`data/figures/`](data/figures/)。

### 4.1 主要结果

- 六个库合计 201 个模块、833 条内部依赖边、2,780 条非合并提交，其中 467 条被提交消息规则识别为缺陷修复。
- 跨版本依赖结构总体稳定：六个库平均版本间依赖 Jaccard 距离为 1.77%。但 marshmallow 3.26→4.0 的依赖 Jaccard 降至 0.65，同时一次版本跃迁中出现 20 个模块级导出符号删除，是六组数据中最显著的依赖/API 重构。
- 风险传播会改变排序而不仅是提高分数。例如 Starlette 0.50.0 中，`middleware.trustedhost` 的局部风险为 0.331，传播后升至 0.464；该模块的直接依赖具有更高的历史风险。
- 在 15 个可用预测切片上，局部风险的平均 AUC 为 0.823，传播风险为 0.827；传播改进了 Starlette 三个切片的 AUC，但在部分库上也有所下降。因此本文把传播视为**结构性解释和排序工具**，不把它夸大为稳定的预测增益。精确结果见 `validation.json`。

### 4.2 复现

```powershell
python scripts/fetch_corpus.py --corpus-dir corpus
python scripts/run_experiment.py --corpus-dir corpus
python scripts/make_figures.py
```

完整运行会得到与仓库内一致的基准 JSON、HTML 报告、Markdown 报告和论文插图。验证部分使用固定日历切片（2024-06-30、2025-01-31、2025-08-31）的最近稳定标签，并将相同提交去重；训练窗口严格早于截止时间，标签窗口严格晚于截止时间。

## 5. 方法与公式

### 5.1 局部风险

对模块 \(i\) 的缺陷修复次数、增删行数和提交次数分别取 `log(1+x)` 后做当前仓库内的 min-max 归一化，得到 \(D_i, C_i, A_i\)：

\[
b_i = 0.45D_i + 0.30C_i + 0.25A_i.
\]

缺陷修复使用提交消息中的 `fix`、`bug`、`crash`、`regression` 等词进行保守分类；只有文档、拼写、格式类说明且不含强缺陷词的提交不计入。该规则是启发式代理，不是人工确认的缺陷真值。

### 5.2 反向依赖传播

若模块 \(i\) 导入模块 \(j\)，依赖边为 \(i \rightarrow j\)。为了表达“被依赖模块的变更风险传递到导入者”，传播方向与依赖边相反：

\[
r_i = (1-\lambda)b_i + \lambda \frac{\sum_{j:\,i\rightarrow j} w_{ij}r_j}{\sum_{j:\,i\rightarrow j} w_{ij}}.
\]

其中 \(\lambda\) 默认为 0.35，\(w_{ij}\) 由导入类型决定：顶层导入 1.0、条件导入 0.85、字面量动态导入 0.80、函数/类内延迟导入 0.70。该线性系统在 \(0 \le \lambda < 1\) 时存在唯一不动点，通过幂迭代求解（容差 \(10^{-10}\)，最多 200 轮）。

### 5.3 跨版本边稳定性

对相邻两个稳定版本 \(v_{t-1}, v_t\) 的增强依赖图边集 \(E_{t-1}, E_t\)，定义：

\[
J(E_{t-1},E_t)=\frac{|E_{t-1}\cap E_t|}{|E_{t-1}\cup E_t|}.
\]

`edge_churn = 1 - J`。对每个模块还计算其出边集合和导出符号集合在相邻版本间的平均 Jaccard 距离，作为依赖/API 漂移指标。

## 6. 仓库结构

```text
DepTrace/
├─ src/deptrace/          # 可安装的 Python 包
│  ├─ scanner.py          # AST 扫描与 import 解析
│  ├─ graph.py            # 图度量、SCC、PageRank、传播
│  ├─ history.py          # git log 解析与模块历史
│  ├─ evolution.py        # 跨版本快照与差异
│  ├─ risk.py             # 局部风险与传播风险输出
│  ├─ validation.py       # 前瞻验证指标与切片
│  ├─ report.py           # HTML / Markdown 报告
│  └─ templates/report.html
├─ tests/                 # pytest 测试与合成 Git 仓库夹具
├─ scripts/               # 语料拉取、基准运行、图表生成
├─ data/
│  ├─ corpus.json         # 固定版本元数据
│  ├─ results/            # 冻结的 JSON/CSV 结果
│  ├─ reports/            # HTML/Markdown 报告
│  └─ figures/            # 论文插图
├─ docs/                  # 大连理工大学论文模板文档与论文源文件
├─ pyproject.toml
└─ LICENSE
```

## 7. 质量保证

```powershell
$env:PYTHONPATH="src"
pytest -q
```

测试覆盖：

- 源码布局、相对/条件/延迟/动态导入和解析失败的 AST 扫描；
- 图度量、强连通分量、PageRank 与稠密线性方程解的交叉校验；
- Git 历史聚合、缺陷修复分类、时间窗口过滤和 `git archive` 隔离性；
- 风险权重、传播不动点行为；
- 版本演化、AUC/Precision@k/Spearman 指标与无标签泄漏的前瞻验证；
- 端到端分析、HTML/Markdown 报告与 CLI 退出码。

## 8. 已知边界

- 只分析仓库内部的**模块级**导入；第三方依赖只作为外部导入诊断，不纳入传播图。
- 模块改名、包重排和跨大版本分支维护会降低按模块名对齐的稳定性；“模块增删”应与迁移语义区分。
- 导出符号集合是模块顶层可见定义和 `__all__` 的静态近似，不等同于语义化版本契约；私有模块中的公共名字也会被统计。
- 缺陷修复分类依赖提交消息，存在假阳性；前瞻验证是时间上的代理验证，不代替 SZZ 或人工根因分析。
- 风险分数是**仓库内相对分数**，适合排序与解释，不适合跨仓库比较绝对值。
- 报告中的 HTML 依赖网络使用轻量级自研画布布局，极端大图（数百模块）可能出现重叠，可改用 JSON 接入专业图可视化。

## 9. 许可

代码与文档采用 [MIT License](LICENSE)。被分析的六个上游项目保留其各自许可，实验数据仅保存分析结果与固定提交元数据，不复制其源代码。
