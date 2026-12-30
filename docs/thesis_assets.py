"""Thesis-only asset registries and generated table contents."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
FIGURES = ROOT / "data" / "figures"

TITLE_ZH = "DepTrace：Python开源库依赖演化与风险传播分析"
TITLE_EN = "DepTrace: Dependency Evolution and Risk Propagation Analysis for Open-Source Python Libraries"

REFERENCES: dict[str, str] = {
    "lehman1980": "LEHMAN M M. Programs, life cycles, and laws of software evolution[J]. Proceedings of the IEEE, 1980, 68(9): 1060-1076.",
    "parnas1972": "PARNAS D L. On the criteria to be used in decomposing systems into modules[J]. Communications of the ACM, 1972, 15(12): 1053-1058.",
    "kula2018": "KULA R G, GERMÁN D M, OUNI A. Do developers update their library dependencies? An empirical study on the impact of security advisories on library migration[J]. Empirical Software Engineering, 2018, 23(1): 384-417.",
    "fowler2018": "FOWLER M. Refactoring: Improving the design of existing code[M]. 2nd ed. Boston: Addison-Wesley, 2018.",
    "bohner1996": "BOHNER S A, ARNOLD R S. Software change impact analysis[M]. Los Alamitos: IEEE Computer Society Press, 1996.",
    "li2013": "LI B, SUN X, LEUNG H, et al. A survey of code-based change impact analysis techniques[J]. Software Testing, Verification and Reliability, 2013, 23(8): 613-646.",
    "hassan2004": "HASSAN A E, HOLT R C. Predicting change propagation in software systems[C]//Proceedings of the 20th IEEE International Conference on Software Maintenance. 2004: 284-293.",
    "zimmermann2004": "ZIMMERMANN T, WEISSGERBER P, DIEHL S, et al. Mining version histories to guide software changes[C]//Proceedings of the 26th International Conference on Software Engineering. 2004: 563-572.",
    "mockus2000": "MOCKUS A, VOTTA L G. Identifying reasons for software changes using historic databases[C]//Proceedings of the International Conference on Software Maintenance. 2000: 120-130.",
    "sliwerski2005": "ŚLIWERSKI J, ZIMMERMANN T, ZELLER A. When do changes induce fixes?[C]//Proceedings of the International Workshop on Mining Software Repositories. 2005: 1-5.",
    "hassan2009": "HASSAN A E. Predicting faults using the complexity of code changes[C]//Proceedings of the 31st International Conference on Software Engineering. 2009: 78-88.",
    "kamei2013": "KAMEI Y, SHIHAB E, ADAMS B, et al. A large-scale empirical study of just-in-time quality assurance[J]. IEEE Transactions on Software Engineering, 2013, 39(6): 757-773.",
    "bird2011": "BIRD C, NAGAPPAN N, DEVANBU P, et al. Don't touch my code! Examining the effects of ownership on software quality[C]//Proceedings of the 19th ACM SIGSOFT Symposium and the 13th European Conference on Foundations of Software Engineering. 2011: 4-14.",
    "ray2014": "RAY B, POSNETT D, FILKOV V, et al. A large scale study of programming languages and code quality in GitHub[C]//Proceedings of the 22nd ACM SIGSOFT International Symposium on Foundations of Software Engineering. 2014: 155-165.",
    "bird2015": "BIRD C, MENZIES T, ZIMMERMANN T. The art and science of analyzing software data[M]. San Francisco: Morgan Kaufmann, 2015.",
    "page1999": "PAGE L, BRIN S, MOTWANI R, et al. The PageRank citation ranking: Bringing order to the web[R]. Stanford: Stanford InfoLab, 1999.",
    "hagberg2008": "HAGBERG A A, SCHULT D A, SWART P J. Exploring network structure, dynamics, and function using NetworkX[C]//Proceedings of the 7th Python in Science Conference. 2008: 11-15.",
    "winters2020": "WINTERS T, MANSHREK T, WRIGHT H. Software engineering at Google: Lessons learned from programming over time[M]. Sebastopol: O'Reilly Media, 2020.",
    "python_ast": "PYTHON SOFTWARE FOUNDATION. ast — Abstract syntax trees[EB/OL]. [2026-12-20]. https://docs.python.org/3/library/ast.html.",
    "git_log": "GIT COMMUNITY. git-log documentation[EB/OL]. [2026-12-20]. https://git-scm.com/docs/git-log.",
    "semver": "PRESTON-WERNER T. Semantic Versioning 2.0.0[EB/OL]. [2026-12-20]. https://semver.org/.",
}

EQUATIONS: dict[str, str] = {
    "local_risk": "bᵢ = 0.45Dᵢ + 0.30Cᵢ + 0.25Aᵢ",
    "propagation": "rᵢ = (1 − λ)bᵢ + λ · (Σⱼ wᵢⱼrⱼ) / (Σⱼ wᵢⱼ)",
    "jaccard": "J(Eₜ₋₁, Eₜ) = |Eₜ₋₁ ∩ Eₜ| / |Eₜ₋₁ ∪ Eₜ|",
}

FIGURES_REG: dict[str, dict[str, Any]] = {
    "architecture": {
        "path": FIGURES / "fig_architecture.png",
        "caption": "DepTrace 系统架构",
        "width": 15.5,
    },
    "dashboard": {
        "path": FIGURES / "fig_dashboard.png",
        "caption": "urllib3 2.6.2 的自包含 HTML 报告首屏",
        "width": 14.5,
    },
    "corpus_scale": {
        "path": FIGURES / "fig_corpus_scale.png",
        "caption": "六个实验项目的模块、依赖与历史活动规模",
        "width": 15.5,
    },
    "risk": {
        "path": FIGURES / "fig_risk_scatter.png",
        "caption": "传播风险与局部风险对比及 Starlette 中间件案例",
        "width": 15.5,
    },
    "evolution": {
        "path": FIGURES / "fig_evolution_edges.png",
        "caption": "六个项目八个稳定版本的内部依赖边数量",
        "width": 15.0,
    },
    "validation": {
        "path": FIGURES / "fig_validation.png",
        "caption": "前瞻验证逐切片 AUC 变化与总体指标",
        "width": 15.5,
    },
}


def _load(name: str) -> dict[str, Any]:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def _table(
    caption: str,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float],
    *,
    align: str = "center",
    font_size: float = 10.5,
) -> dict[str, Any]:
    return {
        "caption": caption,
        "headers": headers,
        "rows": rows,
        "widths": widths,
        "align": align,
        "font_size": font_size,
    }


def _build_tables() -> dict[str, dict[str, Any]]:
    benchmark = _load("benchmark.json")
    validation = _load("validation.json")
    performance = _load("performance.json")
    analyses = {
        item["name"]: _load(f"{item['name']}.json")
        for item in benchmark["experiments"]
    }
    tables: dict[str, dict[str, Any]] = {}

    tables["functional_requirements"] = _table(
        "功能需求",
        ["编号", "需求名称", "说明"],
        [
            ["F1", "版本快照", "用 git archive 获取指定引用的 Python 文件树，不修改工作树，并记录完整提交。"],
            ["F2", "AST 依赖扫描", "发现模块并解析多种导入形式，输出去重边、权重、行号和解析诊断。"],
            ["F3", "历史证据聚合", "按时间窗口统计模块提交数、修复数、增删行数、作者和首末提交。"],
            ["F4", "图结构与度量", "计算入度、出度、PageRank、强连通分量和传递依赖者。"],
            ["F5", "局部与传播风险", "计算局部基线并沿反向依赖传播，输出排名、特征贡献和解释数据。"],
            ["F6", "跨版本演化", "比较稳定标签之间的模块增删、依赖边增删、导出符号增删和 Jaccard 距离。"],
            ["F7", "前瞻验证", "按严格时间切分输出局部/传播风险的 AUC、Precision@k、Recall@k 和 Spearman。"],
            ["F8", "多格式报告", "生成 JSON、Markdown 摘要和完全离线的交互式 HTML 报告。"],
            ["F9", "命令行接口", "提供 scan、analyze、validate、version 子命令和明确的错误退出码。"],
        ],
        [1.3, 3.1, 11.2],
        align="left",
        font_size=10.0,
    )
    tables["nonfunctional_requirements"] = _table(
        "非功能需求",
        ["编号", "要求", "说明"],
        [
            ["N1", "可重复性", "固定提交、窗口、参数和规则下重复运行得到一致的模块、边、风险和排名。"],
            ["N2", "可解释性", "每个风险行保留原始历史特征、归一化值、加权贡献、局部/传播排名及依赖者。"],
            ["N3", "离线性", "运行时零第三方依赖，HTML 报告不引用 CDN、远程字体或外部脚本。"],
            ["N4", "安全性", "不执行目标代码，不跟随归档链接，拒绝越界归档路径，不记录认证信息。"],
            ["N5", "性能", "在普通个人计算机上数分钟内完成六个库、每个八个标签的分析和验证。"],
            ["N6", "可测试性", "核心逻辑与外部命令解耦，具有可控的合成 Git 夹具、单元/集成/命令行测试。"],
        ],
        [1.3, 2.8, 11.5],
        align="left",
        font_size=10.0,
    )
    tables["import_weights"] = _table(
        "内部导入类型、权重与传播含义",
        ["导入类型", "典型形式", "权重", "传播含义"],
        [
            ["顶层", "模块顶层 import / from ... import", "1.00", "加载时执行的直接依赖。"],
            ["条件", "if / try / with 等控制流中的导入", "0.85", "仅在某些条件或类型检查下生效。"],
            ["动态", "importlib.import_module(\"x\")", "0.80", "模块名可由字面量静态确定时才计入。"],
            ["延迟", "函数、异步函数或类内部的导入", "0.70", "运行时较晚执行或用于打破循环。"],
        ],
        [2.3, 5.8, 1.5, 6.0],
        align="left",
        font_size=10.0,
    )
    tables["cli_commands"] = _table(
        "DepTrace 命令行接口",
        ["命令", "作用", "关键参数", "输出"],
        [
            ["scan", "仅扫描当前目录的模块依赖", "repository、-o", "依赖 JSON 或标准输出"],
            ["analyze", "完整结构、历史、风险和演化分析", "--ref、--history-days、--max-tags、--damping", "摘要、JSON、HTML、Markdown"],
            ["validate", "在指定截止引用上做前瞻验证", "--ref、--history-days、--horizon-days", "局部/传播指标 JSON"],
            ["version", "显示版本", "无", "版本字符串"],
        ],
        [1.8, 5.3, 5.2, 3.3],
        align="left",
        font_size=10.0,
    )
    tables["test_environment"] = _table(
        "测试环境",
        ["项目", "版本或配置"],
        [
            ["操作系统", "Windows 11（10.0.26300），Intel x64"],
            ["Python", "3.12.14"],
            ["Git", "2.56.1.windows.2"],
            ["测试框架", "pytest 9.2.0"],
            ["绘图与数值交叉校验", "matplotlib 3.11.2、NumPy 2.3.5"],
            ["测试规模", "6 个测试文件，29 个测试"],
        ],
        [5.3, 10.2],
        align="left",
    )
    tables["test_cases"] = _table(
        "主要测试用例与覆盖目标",
        ["编号", "测试目标", "关键断言或场景", "结果"],
        [
            ["T1", "包发现与源码布局", "src/ 与根布局、忽略测试目录、无包时报错、重复包优先 src。", "通过"],
            ["T2", "导入语义", "顶层、相对、条件、延迟、动态导入；外部导入不建边；__all__ 与顶层定义导出。", "通过"],
            ["T3", "图结构与环", "入度/出度、自环忽略、Kosaraju 强连通分量、传递依赖者。", "通过"],
            ["T4", "PageRank 与风险传播", "与稠密线性方程独立求解一致；高风险依赖抬升导入者；零阻尼退化；配置校验。", "通过"],
            ["T5", "历史聚合", "模块提交数和 churn、修复分类、docs typo 排除、时间窗口过滤、作者列表。", "通过"],
            ["T6", "版本快照", "稳定标签过滤、limit=0、until 过滤、git archive 不修改工作树、时区校验。", "通过"],
            ["T7", "跨版本演化", "依赖边增删、导出符号增删、逐模块漂移、API 新增与删除计数。", "通过"],
            ["T8", "前瞻验证", "AUC/Precision@k/Spearman 已知输入；正负窗口不重叠；正类为零时返回 None。", "通过"],
            ["T9", "报告生成", "占位符替换、内嵌数据存在、无外部 CDN、Markdown 摘要生成。", "通过"],
            ["T10", "命令行与错误路径", "version/scan/analyze/validate 退出码；JSON/HTML/Markdown 文件存在；缺失目录报错。", "通过"],
        ],
        [1.2, 3.2, 10.4, 1.1],
        align="left",
        font_size=9.6,
    )
    runtime_rows = [
        [
            row["name"],
            row["ref"],
            str(row["modules"]),
            str(row["edges"]),
            str(row["tags"]),
            f"{row['seconds']:.2f}",
        ]
        for row in performance["rows"]
    ]
    tables["runtime"] = _table(
        "六个开源库的实际分析耗时",
        ["项目", "基线", "模块", "依赖边", "版本快照", "耗时/s"],
        runtime_rows,
        [3.0, 2.0, 1.7, 1.7, 2.0, 3.0],
    )
    corpus_rows = []
    for item in benchmark["experiments"]:
        meta = next(lib for lib in json.loads((ROOT / "data" / "corpus.json").read_text(encoding="utf-8"))["libraries"] if lib["name"] == item["name"])
        corpus_rows.append(
            [
                item["name"],
                meta["domain"],
                meta["license"],
                item["ref"],
                item["commit_date"][:10],
                str(item["modules"]),
                str(item["edges"]),
            ]
        )
    tables["corpus"] = _table(
        "实验语料与基线版本",
        ["项目", "领域", "许可证", "基线", "提交日期", "模块", "依赖边"],
        corpus_rows,
        [2.4, 4.1, 2.2, 1.8, 2.1, 1.2, 1.4],
        align="left",
        font_size=9.8,
    )
    hub_rows = []
    for item in benchmark["experiments"]:
        analysis = analyses[item["name"]]
        fan_in = max(analysis["graph"]["fan_in"].items(), key=lambda kv: (kv[1], kv[0]))
        pagerank = max(analysis["graph"]["pagerank"].items(), key=lambda kv: (kv[1], kv[0]))
        bugfix = max(
            analysis["history"]["modules"].items(),
            key=lambda kv: (kv[1]["bugfix_commits"], kv[1]["commits"], kv[0]),
        )
        hub_rows.append(
            [
                item["name"],
                f"{fan_in[0]}（{fan_in[1]}）",
                f"{pagerank[0]}（{pagerank[1]:.3f}）",
                f"{bugfix[0]}（{bugfix[1]['bugfix_commits']}/{bugfix[1]['commits']}）",
            ]
        )
    tables["graph_metrics"] = _table(
        "代表性图中心性与修复热点",
        ["项目", "入度最高模块（值）", "PageRank 最高模块（值）", "修复次数最多模块（修复/提交）"],
        hub_rows,
        [2.0, 4.1, 4.5, 4.9],
        align="left",
        font_size=9.2,
    )
    top_rows = []
    for item in benchmark["experiments"]:
        analysis = analyses[item["name"]]
        for row in analysis["risk"]["rows"][:3]:
            delta = row["delta_rank"]
            delta_text = "0" if delta == 0 else f"+{delta}" if delta > 0 else str(delta)
            top_rows.append(
                [
                    item["name"],
                    str(row["rank"]),
                    row["module"],
                    f"{row['local_risk']:.3f}",
                    f"{row['propagated_risk']:.3f}",
                    delta_text,
                    str(row["dependent_count"]),
                ]
            )
    tables["top_risk"] = _table(
        "各项目传播风险排名前三的模块",
        ["项目", "排名", "模块", "局部风险", "传播风险", "Δ排名", "传递影响"],
        top_rows,
        [2.4, 0.9, 5.8, 1.7, 1.8, 1.3, 1.4],
        align="left",
        font_size=9.0,
    )
    evo_rows = []
    for item in benchmark["experiments"]:
        analysis = analyses[item["name"]]
        evo = analysis["evolution"]
        summary = evo["summary"]
        snaps = evo["snapshots"]
        low = min(evo["transitions"], key=lambda t: t["edge_jaccard"])
        evo_rows.append(
            [
                item["name"],
                f"{snaps[0]['ref']} → {snaps[-1]['ref']}",
                str(len(snaps)),
                f"{summary['edge_churn_mean'] * 100:.2f}%",
                f"{low['from']} → {low['to']}（{low['edge_jaccard']:.3f}）",
                f"+{summary['api_added']} / −{summary['api_removed']}",
            ]
        )
    tables["evolution_summary"] = _table(
        "相邻稳定版本的依赖与导出符号演化",
        ["项目", "比较范围", "版本数", "平均依赖变更率", "最低 Jaccard 跃迁", "导出符号 增/删"],
        evo_rows,
        [2.2, 4.0, 1.1, 2.1, 4.2, 1.9],
        align="left",
        font_size=9.2,
    )
    agg = validation["aggregate"]
    local, propagated = agg["local"], agg["propagated"]
    tables["validation_summary"] = _table(
        "前瞻验证总体指标",
        ["指标", "局部风险", "传播风险", "差异（传播−局部）"],
        [
            [
                "AUC（均值 ± 标准差）",
                f"{local['auc_mean']:.3f} ± {local['auc_std']:.3f}",
                f"{propagated['auc_mean']:.3f} ± {propagated['auc_std']:.3f}",
                f"{propagated['auc_mean'] - local['auc_mean']:+.3f}",
            ],
            [
                "Precision@k",
                f"{local['precision_at_k_mean']:.3f}",
                f"{propagated['precision_at_k_mean']:.3f}",
                f"{propagated['precision_at_k_mean'] - local['precision_at_k_mean']:+.3f}",
            ],
            [
                "Recall@k",
                f"{local['recall_at_k_mean']:.3f}",
                f"{propagated['recall_at_k_mean']:.3f}",
                f"{propagated['recall_at_k_mean'] - local['recall_at_k_mean']:+.3f}",
            ],
            [
                "Spearman",
                f"{local['spearman_mean']:.3f}",
                f"{propagated['spearman_mean']:.3f}",
                f"{propagated['spearman_mean'] - local['spearman_mean']:+.3f}",
            ],
        ],
        [4.2, 3.6, 3.6, 3.8],
    )
    detail_rows = []
    for obs in validation["observations"]:
        loc, prop = obs["metrics"]["local"], obs["metrics"]["propagated"]
        loc_auc = "—" if loc["auc"] is None else f"{loc['auc']:.3f}"
        prop_auc = "—" if prop["auc"] is None else f"{prop['auc']:.3f}"
        diff = "—" if loc["auc"] is None or prop["auc"] is None else f"{prop['auc'] - loc['auc']:+.3f}"
        detail_rows.append(
            [
                obs["repository"],
                obs["ref"],
                obs["cutoff"][:10],
                str(obs["modules"]),
                str(obs["positive_modules"]),
                loc_auc,
                prop_auc,
                diff,
            ]
        )
    tables["validation_detail"] = _table(
        "各验证切片的 AUC 指标",
        ["项目", "截止版本", "截止日期", "模块", "正类", "局部 AUC", "传播 AUC", "ΔAUC"],
        detail_rows,
        [2.2, 2.0, 2.3, 1.3, 1.3, 1.9, 1.9, 1.7],
        font_size=9.2,
    )
    return tables


TABLES: dict[str, dict[str, Any]] = _build_tables()
