"""Self-contained HTML and Markdown reports."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_TEMPLATE = _HERE / "templates" / "report.html"


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _score(value: float) -> str:
    return f"{value:.3f}"


def _module_cell(name: str) -> str:
    escaped = html.escape(name)
    short = name.rsplit(".", 1)[-1]
    return f'<span class="mono">{escaped}</span><span class="short">{html.escape(short)}</span>'


def _risk_badge(value: float, maximum: float) -> str:
    level = value / maximum if maximum else 0.0
    css = "low" if level < 0.34 else "mid" if level < 0.67 else "high"
    return f'<span class="risk-pill {css}">{_score(value)}</span>'


def _risk_table_rows(analysis: dict[str, Any]) -> str:
    rows = analysis["risk"]["rows"]
    if not rows:
        return '<tr><td colspan="10" class="empty">没有可显示的数据</td></tr>'
    maximum = max(row["propagated_risk"] for row in rows) or 1.0
    parts: list[str] = []
    for row in rows:
        delta = row["delta_rank"]
        delta_text = "0" if delta == 0 else f"+{delta}" if delta > 0 else str(delta)
        delta_class = "up" if delta > 0 else "down" if delta < 0 else ""
        feature = row["features"]
        tip = (
            f"缺陷修复 {feature['defect']['raw']} 次；变更行数 {feature['churn']['raw']}；"
            f"提交 {feature['activity']['raw']} 次"
        )
        parts.append(
            f'<tr data-module="{html.escape(row["module"], quote=True)}" '
            f'data-search="{html.escape(row["module"].lower(), quote=True)}">'
            f'<td class="rank">{row["rank"]}</td>'
            f'<td class="module-cell">{_module_cell(row["module"])}</td>'
            f'<td>{_risk_badge(row["propagated_risk"], maximum)}</td>'
            f'<td>{_score(row["local_risk"])}</td>'
            f'<td class="{delta_class}">{delta_text}</td>'
            f'<td>{row["fan_in"]}</td><td>{row["dependent_count"]}</td>'
            f'<td title="{html.escape(tip, quote=True)}">{row["history"]["commits"]}</td>'
            f'<td>{row["history"]["bugfix_commits"]}</td>'
            f'<td>{row["history"]["churn"]:,}</td></tr>'
        )
    return "\n".join(parts)


def _top_rows(analysis: dict[str, Any]) -> str:
    rows = analysis["risk"]["rows"][:10]
    if not rows:
        return '<tr><td colspan="5" class="empty">没有可显示的数据</td></tr>'
    maximum = max(row["propagated_risk"] for row in rows) or 1.0
    return "\n".join(
        f'<tr data-module="{html.escape(row["module"], quote=True)}">'
        f'<td class="rank">{row["rank"]}</td>'
        f'<td class="module-cell">{_module_cell(row["module"])}</td>'
        f'<td>{_risk_badge(row["propagated_risk"], maximum)}</td>'
        f'<td>{row["dependent_count"]}</td>'
        f'<td>{row["history"]["bugfix_commits"]}</td></tr>'
        for row in rows
    )


def _evolution_html(analysis: dict[str, Any]) -> str:
    evolution = analysis.get("evolution", {})
    snapshots = evolution.get("snapshots", [])
    transitions = evolution.get("transitions", [])
    if not snapshots:
        return (
            '<div class="empty-panel"><strong>未发现可比较的发布版本</strong>'
            "<p>仓库中没有符合 X.Y / X.Y.Z 规则的稳定标签，依赖演化分析已跳过。</p></div>"
        )
    max_edges = max(1, max(snapshot["edges"] for snapshot in snapshots))
    bars = []
    for snapshot in snapshots:
        height = max(4.0, snapshot["edges"] / max_edges * 100)
        bars.append(
            '<div class="bar-col" title="{ref} · {edges} 条依赖 · {nodes} 个模块">'
            '<div class="bar-value">{edges}</div><div class="bar" style="height:{height:.1f}%"></div>'
            '<div class="bar-label">{ref}</div></div>'.format(
                ref=html.escape(snapshot["ref"]),
                edges=snapshot["edges"],
                nodes=snapshot["modules"],
                height=height,
            )
        )
    table_rows = []
    for item in transitions:
        api_net = item["api_added_count"] - item["api_removed_count"]
        api_class = "up" if api_net > 0 else "down" if api_net < 0 else ""
        table_rows.append(
            "<tr><td class='mono'>{a}</td><td class='mono'>{b}</td>"
            "<td>{add_m}/{rem_m}</td><td>{add_e}/{rem_e}</td>"
            "<td>{jacc:.1%}</td><td class='{api_class}'>+{api_add} / −{api_rem}</td></tr>".format(
                a=html.escape(item["from"]),
                b=html.escape(item["to"]),
                add_m=len(item["added_modules"]),
                rem_m=len(item["removed_modules"]),
                add_e=len(item["added_edges"]),
                rem_e=len(item["removed_edges"]),
                jacc=item["edge_jaccard"],
                api_class=api_class,
                api_add=item["api_added_count"],
                api_rem=item["api_removed_count"],
            )
        )
    table_html = (
        "<div class='table-scroll'><table class='compact-table'><thead><tr>"
        "<th>起始版本</th><th>目标版本</th><th>模块 增/删</th><th>依赖 增/删</th>"
        "<th>依赖 Jaccard</th><th>导出 API 增/删</th></tr></thead><tbody>"
        + "".join(table_rows)
        + "</tbody></table></div>"
        if table_rows
        else "<p class='muted'>只有一个版本快照，无法计算版本间差异。</p>"
    )
    summary = evolution.get("summary", {})
    stats = (
        '<div class="evolution-stats">'
        f'<div><span>版本快照</span><strong>{len(snapshots)}</strong></div>'
        f'<div><span>平均依赖变更率</span><strong>{_pct(summary.get("edge_churn_mean", 0.0))}</strong></div>'
        f'<div><span>导出符号新增</span><strong>{summary.get("api_added", 0)}</strong></div>'
        f'<div><span>导出符号删除</span><strong>{summary.get("api_removed", 0)}</strong></div>'
        "</div>"
    )
    return (
        f"{stats}<div class='bar-chart'>{''.join(bars)}</div>"
        f"<div class='chart-caption'>各稳定版本的内部依赖边数量</div>{table_html}"
    )


def build_report(analysis: dict[str, Any], output_path: str | Path) -> Path:
    """Write a fully self-contained HTML report (no network resources)."""

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    repo = analysis["repository"]
    evolution = analysis.get("evolution", {})
    settings = analysis["settings"]
    period_start = settings["since"][:10]
    period_end = settings["until"][:10]
    data_json = json.dumps(analysis, ensure_ascii=False, separators=(",", ":")).replace(
        "</", "<\\/"
    ).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    replacements = {
        "__DEPT_DATA_JSON__": data_json,
        "__REPO_NAME__": html.escape(repo["name"]),
        "__REF__": html.escape(repo["ref"]),
        "__COMMIT_SHORT__": html.escape(repo["commit"][:10]),
        "__COMMIT_DATE__": html.escape(repo["commit_date"][:10]),
        "__MODULE_COUNT__": str(analysis["graph"]["nodes"]),
        "__EDGE_COUNT__": str(analysis["graph"]["edges"]),
        "__CYCLE_COUNT__": str(analysis["graph"]["cycle_count"]),
        "__BUGFIX_COUNT__": str(analysis["history"]["totals"]["bugfix_commits"]),
        "__PERIOD__": html.escape(f"{period_start} — {period_end}"),
        "__EVOLUTION_HTML__": _evolution_html(analysis),
        "__TOP_TABLE_HTML__": _top_rows(analysis),
        "__RISK_TABLE_HTML__": _risk_table_rows(analysis),
        "__GENERATED_AT__": html.escape(analysis["generated_at"][:19].replace("T", " ")),
        "__TAG_COUNT__": str(len(evolution.get("snapshots", []))),
        "__COMMIT_COUNT__": str(analysis["history"]["totals"]["commits"]),
    }
    document = _TEMPLATE.read_text(encoding="utf-8")
    for key, value in replacements.items():
        document = document.replace(key, value)
    destination.write_text(document, encoding="utf-8")
    return destination


def build_markdown(analysis: dict[str, Any], output_path: str | Path) -> Path:
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    repo = analysis["repository"]
    lines = [
        f"# DepTrace 分析报告：{repo['name']}",
        "",
        f"- 分析版本：`{repo['ref']}`（`{repo['commit'][:10]}`，{repo['commit_date'][:10]}）",
        f"- 历史窗口：{analysis['settings']['since'][:10]} 至 {analysis['settings']['until'][:10]}",
        f"- 模块 / 内部依赖 / 依赖环：{analysis['graph']['nodes']} / {analysis['graph']['edges']} / {analysis['graph']['cycle_count']}",
        f"- 缺陷修复提交（启发式）：{analysis['history']['totals']['bugfix_commits']} / {analysis['history']['totals']['commits']}",
        "",
        "## 传播风险前十",
        "",
        "| 排名 | 模块 | 传播风险 | 局部风险 | 排名变化 | 传递依赖者 | 缺陷修复 |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for row in analysis["risk"]["rows"][:10]:
        delta = row["delta_rank"]
        delta_text = "0" if delta == 0 else f"+{delta}" if delta > 0 else str(delta)
        lines.append(
            f"| {row['rank']} | `{row['module']}` | {row['propagated_risk']:.3f} | "
            f"{row['local_risk']:.3f} | {delta_text} | {row['dependent_count']} | "
            f"{row['history']['bugfix_commits']} |"
        )
    evolution = analysis.get("evolution", {})
    lines.extend(["", "## 跨版本演化", ""])
    if evolution.get("snapshots"):
        lines.append(
            f"共比较 {len(evolution['snapshots'])} 个稳定版本，平均依赖变更率 "
            f"{_pct(evolution['summary']['edge_churn_mean'])}，"
            f"导出符号新增 {evolution['summary']['api_added']} 个、删除 {evolution['summary']['api_removed']} 个。"
        )
    else:
        lines.append("没有可比较的稳定发布标签。")
    lines.extend(
        [
            "",
            "## 说明",
            "",
            "风险分为仓库内相对分数。局部风险由缺陷修复频率、代码变更量和提交活跃度组成；"
            "传播风险进一步沿反向依赖（被依赖模块 → 导入者）扩散。缺陷修复根据提交消息启发式识别，"
            "不等同于经 SZZ 或人工标注确认的真实缺陷。",
            "",
        ]
    )
    destination.write_text("\n".join(lines), encoding="utf-8")
    return destination
