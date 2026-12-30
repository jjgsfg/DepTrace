"""Command-line interface for DepTrace."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from .gitio import GitError
from .pipeline import analyse_repository
from .risk import RiskConfig
from .scanner import scan_repository
from .validation import evaluate_repository
from .version import __version__


def _write_json(data: Any, destination: str | None) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if destination:
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


def _summary(analysis: dict[str, Any]) -> str:
    repo = analysis["repository"]
    graph = analysis["graph"]
    totals = analysis["history"]["totals"]
    rows = analysis["risk"]["rows"][:10]
    width = max([len("模块")] + [len(row["module"]) for row in rows])
    lines = [
        f"DepTrace {__version__} · {repo['name']} @ {repo['ref']} ({repo['commit'][:10]})",
        f"分析截止 {repo['commit_date']}；历史窗口 {analysis['settings']['since'][:10]} — {analysis['settings']['until'][:10]}",
        f"模块 {graph['nodes']} · 内部依赖 {graph['edges']} · 强连通环 {graph['cycle_count']}",
        f"提交 {totals['commits']} · 启发式缺陷修复 {totals['bugfix_commits']}",
        "",
        f"{'#':>2}  {'模块':<{width}}  {'传播':>6}  {'局部':>6}  {'Δ排名':>6}  {'影响':>4}  {'修复':>4}",
    ]
    for row in rows:
        delta = row["delta_rank"]
        delta_text = "0" if delta == 0 else f"+{delta}" if delta > 0 else str(delta)
        lines.append(
            f"{row['rank']:>2}  {row['module']:<{width}}  {row['propagated_risk']:>6.3f}  "
            f"{row['local_risk']:>6.3f}  {delta_text:>6}  {row['dependent_count']:>4}  "
            f"{row['history']['bugfix_commits']:>4}"
        )
    evo = analysis.get("evolution", {})
    if evo.get("snapshots"):
        lines.extend(
            [
                "",
                f"跨版本：{len(evo['snapshots'])} 个稳定标签，平均依赖变更率 "
                f"{evo['summary']['edge_churn_mean'] * 100:.1f}%，"
                f"API +{evo['summary']['api_added']} / −{evo['summary']['api_removed']}",
            ]
        )
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deptrace",
        description="Python 库的跨版本依赖演化与风险传播分析",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="解析工作区中的 Python 包并输出依赖 JSON")
    scan.add_argument("repository", help="仓库或包目录")
    scan.add_argument("-o", "--output", help="输出 JSON 文件；省略时写到标准输出")

    analyze = subparsers.add_parser("analyze", help="运行历史、演化、风险完整分析")
    analyze.add_argument("repository", help="Git 仓库目录")
    analyze.add_argument("--ref", default="HEAD", help="Git 引用、标签或提交（默认 HEAD）")
    analyze.add_argument("--name", help="报告中显示的仓库名（默认目录名）")
    analyze.add_argument("--max-tags", type=int, default=8, help="最多比较的最近稳定版本数")
    analyze.add_argument(
        "--history-days", type=int, default=1095, help="相对分析截止日的历史回看天数"
    )
    analyze.add_argument("--since", help="显式历史窗口起点（ISO 8601，含时区）")
    analyze.add_argument("--damping", type=float, default=0.35, help="风险传播阻尼系数，[0,1)")
    analyze.add_argument("--output", "-o", help="将完整分析写入 JSON 文件")
    analyze.add_argument("--html", help="输出自包含 HTML 报告")
    analyze.add_argument("--markdown", help="输出 Markdown 摘要")
    analyze.add_argument("--quiet", action="store_true", help="不向终端打印摘要")

    validate = subparsers.add_parser("validate", help="前瞻验证传播风险对后续缺陷修复的预测力")
    validate.add_argument("repository", help="Git 仓库目录")
    validate.add_argument("--ref", required=True, help="评估截止的版本、标签或提交")
    validate.add_argument("--history-days", type=int, default=730, help="训练历史回看天数")
    validate.add_argument("--horizon-days", type=int, default=180, help="未来标签观察窗口天数")
    validate.add_argument("--damping", type=float, default=0.35)
    validate.add_argument("--output", "-o", help="将验证结果写入 JSON 文件")

    subparsers.add_parser("version", help="显示版本")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    from .report import build_markdown, build_report

    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "version":
            print(f"DepTrace {__version__}")
            return 0
        if args.command == "scan":
            result = scan_repository(args.repository)
            _write_json(result, args.output)
            return 0
        if args.command == "analyze":
            if args.max_tags < 0:
                parser.error("--max-tags must be >= 0")
            if args.history_days <= 0 and args.since is None:
                parser.error("--history-days must be positive")
            analysis = analyse_repository(
                args.repository,
                ref=args.ref,
                name=args.name,
                max_tags=args.max_tags,
                history_days=args.history_days,
                since=args.since,
                damping=args.damping,
            )
            if args.output:
                _write_json(analysis, args.output)
            if args.html:
                build_report(analysis, args.html)
            if args.markdown:
                build_markdown(analysis, args.markdown)
            if not args.quiet:
                print(_summary(analysis))
                if args.output:
                    print(f"\n完整 JSON：{Path(args.output)}")
                if args.html:
                    print(f"HTML 报告：{Path(args.html)}")
            return 0
        if args.command == "validate":
            result = evaluate_repository(
                args.repository,
                args.ref,
                history_days=args.history_days,
                horizon_days=args.horizon_days,
                config=RiskConfig(damping=args.damping),
            )
            _write_json(result, args.output)
            return 0
    except (GitError, ValueError, OSError) as exc:
        print(f"deptrace: error: {exc}", file=sys.stderr)
        return 2
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
