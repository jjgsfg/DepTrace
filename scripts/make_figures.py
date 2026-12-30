#!/usr/bin/env python3
"""Create thesis-ready figures from the frozen DepTrace experiment outputs."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
FIGURES = ROOT / "data" / "figures"
REPORTS = ROOT / "data" / "reports"

plt.rcParams.update(
    {
        "font.family": "Microsoft YaHei",
        "axes.unicode_minus": False,
        "figure.dpi": 160,
        "savefig.dpi": 200,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#9aaabb",
        "axes.labelcolor": "#274258",
        "text.color": "#1f3448",
        "xtick.color": "#5c6f80",
        "ytick.color": "#5c6f80",
        "axes.titlesize": 11,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
    }
)

COLORS = {
    "httpx": "#2c7fb8",
    "click": "#e08b2c",
    "rich": "#8e5bb5",
    "starlette": "#2a9d8f",
    "marshmallow": "#d45d79",
    "urllib3": "#4f6d7a",
}


def _load() -> tuple[dict, dict]:
    benchmark = json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8"))
    validation = json.loads((RESULTS / "validation.json").read_text(encoding="utf-8"))
    return benchmark, validation


def _save(fig: plt.Figure, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _box(ax, x, y, w, h, title, body, face, edge):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.25,rounding_size=1.3",
        linewidth=1.25, edgecolor=edge, facecolor=face, zorder=2,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center",
            fontsize=10.0, fontweight="bold", color="#18344e", zorder=3)
    ax.text(x + w / 2, y + h * 0.29, body, ha="center", va="center",
            fontsize=7.6, color="#53697c", zorder=3, linespacing=1.35)


def _arrow(ax, start, end, color="#7e93a6", style="-|>", linestyle="-", rad=0.0):
    ax.add_patch(
        FancyArrowPatch(
            start, end, arrowstyle=style, mutation_scale=11, linewidth=1.0,
            color=color, linestyle=linestyle, connectionstyle=f"arc3,rad={rad}", zorder=1,
        )
    )


def architecture() -> None:
    fig, ax = plt.subplots(figsize=(12.4, 6.4))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 59)
    ax.axis("off")
    blue, teal, amber, slate = "#eaf4ff", "#e5f7f2", "#fff4df", "#f2f5f8"
    bands = [
        (1.2, 17.3, "输入层", blue, "#a8cef0"),
        (23.0, 50.3, "分析内核", teal, "#90d7ca"),
        (75.8, 17.5, "交付与输出", amber, "#ecc57f"),
    ]
    for x, w, label, face, edge in bands:
        ax.add_patch(
            FancyBboxPatch((x, 1.1), w, 52.2, boxstyle="round,pad=0.35,rounding_size=1.6",
                           facecolor="#fbfdff", edgecolor="#d7e2ec", linewidth=1.0, zorder=0)
        )
        ax.add_patch(Rectangle((x + 0.9, 48.5), w - 1.8, 4.1, facecolor=face, edgecolor="none", zorder=1))
        ax.text(x + w / 2, 50.55, label, ha="center", va="center", fontsize=10.2,
                fontweight="bold", color="#1f435e", zorder=2)

    _box(ax, 2.4, 34.0, 14.9, 10.3, "Git 仓库", "提交历史 · 标签\n工作树与远程地址", blue, "#9ec8eb")
    _box(ax, 2.4, 18.2, 14.9, 10.3, "Python 源码", "模块文件 · import\n顶层定义与导出", blue, "#9ec8eb")
    _box(ax, 2.4, 3.0, 14.9, 10.0, "分析配置", "时间窗口\n版本上限 · 阻尼系数", blue, "#9ec8eb")

    _box(ax, 25.0, 34.0, 21.2, 10.3, "Git 适配器", "git archive 快照\ngit log 历史与标签", teal, "#83cfc0")
    _box(ax, 49.4, 34.0, 21.2, 10.3, "AST 依赖扫描器", "模块发现 · import 解析\n导出符号 · 诊断统计", teal, "#83cfc0")
    _box(ax, 25.0, 18.2, 21.2, 10.3, "模块依赖图", "入度 / 出度 · 强连通分量\nPageRank", teal, "#83cfc0")
    _box(ax, 49.4, 18.2, 21.2, 10.3, "模块历史特征", "提交 · 修复提交\n代码 churn", teal, "#83cfc0")
    _box(ax, 25.0, 3.0, 21.2, 10.0, "跨版本演化", "相邻版本的边集\n导出 API 的 Jaccard 距离", teal, "#83cfc0")
    _box(ax, 49.4, 3.0, 21.2, 10.0, "风险传播", "局部风险基线\n反向依赖幂迭代", teal, "#83cfc0")

    _box(ax, 77.4, 34.0, 14.9, 10.3, "命令行 CLI", "scan / analyze\nvalidate / version", amber, "#e4bd73")
    _box(ax, 77.4, 18.2, 14.9, 10.3, "结构化结果", "JSON 分析数据\nMarkdown 摘要", amber, "#e4bd73")
    _box(ax, 77.4, 3.0, 14.9, 10.0, "交互式报告", "依赖网络 · 风险明细\n演化表格 · 离线运行", amber, "#e4bd73")

    # Primary flows.
    # Primary flows.  Arrows deliberately stay in the gaps between cards so
    # the diagram does not imply that Git history is derived from an AST scan.
    _arrow(ax, (17.5, 39.1), (24.6, 39.1))
    _arrow(ax, (9.85, 28.3), (49.0, 35.0), rad=0.0)
    _arrow(ax, (42.0, 33.7), (55.0, 28.9))
    _arrow(ax, (54.0, 33.7), (40.0, 28.9))
    _arrow(ax, (35.6, 17.8), (35.6, 13.5))
    _arrow(ax, (43.5, 17.8), (54.0, 13.5))
    _arrow(ax, (60.0, 17.8), (60.0, 13.5))
    _arrow(ax, (70.8, 8.0), (77.1, 8.0))
    _arrow(ax, (66.0, 13.7), (77.1, 21.0))
    _save(fig, "fig_architecture.png")


def corpus_scale(benchmark: dict) -> None:
    experiments = benchmark["experiments"]
    names = [item["name"] for item in experiments]
    modules = [item["modules"] for item in experiments]
    edges = [item["edges"] for item in experiments]
    commits = [item["commits"] for item in experiments]
    bugs = [item["bugfix_commits"] for item in experiments]
    y = np.arange(len(names))
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.4), gridspec_kw={"width_ratios": [1.15, 1]})
    ax = axes[0]
    h = 0.36
    b1 = ax.barh(y - h / 2, modules, height=h, color="#2f8f9d", label="模块数")
    b2 = ax.barh(y + h / 2, edges, height=h, color="#edaa4c", label="内部依赖边")
    for bars in (b1, b2):
        ax.bar_label(bars, padding=3, fontsize=8)
    ax.set_yticks(y, names)
    ax.set_xlabel("数量")
    ax.set_title("模块与内部依赖规模")
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    ax.set_xlim(0, max(edges) * 1.15)
    ax.grid(axis="x", color="#e6edf3", linewidth=0.8)
    ax.set_axisbelow(True)
    ax = axes[1]
    b3 = ax.barh(y - h / 2, commits, height=h, color="#8a9cb0", label="提交数")
    b4 = ax.barh(y + h / 2, bugs, height=h, color="#d96b5f", label="启发式缺陷修复提交")
    for bars in (b3, b4):
        ax.bar_label(bars, padding=3, fontsize=8)
    ax.set_yticks(y, names)
    ax.set_xlabel("数量")
    ax.set_title("观察窗口内的提交与修复活动")
    ax.legend(loc="upper right", frameon=False, fontsize=8)
    ax.set_xlim(0, max(commits) * 1.27)
    ax.grid(axis="x", color="#e6edf3", linewidth=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    _save(fig, "fig_corpus_scale.png")


def evolution_edges(benchmark: dict) -> None:
    names = [item["name"] for item in benchmark["experiments"]]
    fig, axes = plt.subplots(2, 3, figsize=(12.0, 7.0))
    for ax, name in zip(axes.flat, names):
        analysis = json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))
        snapshots = analysis["evolution"]["snapshots"]
        x = list(range(len(snapshots)))
        y = [snapshot["edges"] for snapshot in snapshots]
        color = COLORS[name]
        ax.plot(x, y, color=color, linewidth=1.8, marker="o", markersize=4.2)
        ax.fill_between(x, y, min(y) - 5, color=color, alpha=0.08)
        ax.set_title(f"{name} · {analysis['repository']['ref']}", loc="left", fontweight="bold")
        step = 1 if len(snapshots) <= 5 else 2
        ticks = list(range(0, len(snapshots), step))
        if len(snapshots) - 1 not in ticks:
            ticks.append(len(snapshots) - 1)
        ax.set_xticks(ticks, [snapshots[i]["ref"] for i in ticks], rotation=28, ha="right", fontsize=7)
        ax.set_ylim(min(y) - 8, max(y) + 8)
        ax.grid(axis="y", color="#e8eef4", linewidth=0.7)
        ax.set_axisbelow(True)
        ax.set_ylabel("内部依赖边数", fontsize=8)
    fig.suptitle("八个最近稳定版本的依赖边数量", fontsize=14, fontweight="bold", y=1.01)
    fig.tight_layout(h_pad=1.6)
    _save(fig, "fig_evolution_edges.png")


def risk_propagation() -> None:
    all_rows: list[tuple[str, dict]] = []
    for name in COLORS:
        analysis = json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))
        all_rows.extend((name, row) for row in analysis["risk"]["rows"])
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.8), gridspec_kw={"width_ratios": [1.28, 1]})
    ax = axes[0]
    for name in COLORS:
        rows = [row for n, row in all_rows if n == name]
        ax.scatter(
            [row["local_risk"] for row in rows],
            [row["propagated_risk"] for row in rows],
            s=23, alpha=0.82, color=COLORS[name], label=name, edgecolor="white", linewidth=0.35,
        )
    ax.plot([0, 1.05], [0, 1.05], color="#8e9eae", linewidth=1.0, linestyle="--", label="传播前后相同")
    ax.set_xlim(0, 1.04)
    ax.set_ylim(0, 1.04)
    ax.set_xlabel("局部风险（发布时历史窗口）")
    ax.set_ylabel("传播风险")
    ax.set_title("依赖传播对模块风险的重排", loc="left", fontweight="bold")
    ax.legend(frameon=False, ncol=4, fontsize=7.2, loc="upper left")
    ax.grid(color="#edf2f6", linewidth=0.7)
    ax.set_axisbelow(True)
    # Highlight a readable case: Starlette middleware modules lifted by shared dependencies.
    starlette = json.loads((RESULTS / "starlette.json").read_text(encoding="utf-8"))
    moves = [row for row in starlette["risk"]["rows"] if "middleware" in row["module"]]
    moves = sorted(moves, key=lambda row: row["propagated_risk"] - row["local_risk"], reverse=True)[:5]
    ax.scatter(
        [row["local_risk"] for row in moves],
        [row["propagated_risk"] for row in moves],
        s=62, facecolors="none", edgecolors="#c75a45", linewidths=1.3, zorder=5,
    )
    ax = axes[1]
    ordered = sorted(moves, key=lambda row: row["propagated_risk"] - row["local_risk"])
    y = np.arange(len(ordered))
    height = 0.34
    local = [row["local_risk"] for row in ordered]
    propagated = [row["propagated_risk"] for row in ordered]
    bars1 = ax.barh(y - height / 2, local, height=height, color="#c4d0dc", label="局部风险")
    bars2 = ax.barh(y + height / 2, propagated, height=height, color="#cf6c58", label="传播风险")
    ax.bar_label(bars1, fmt="%.3f", padding=2, fontsize=7)
    ax.bar_label(bars2, fmt="%.3f", padding=2, fontsize=7)
    ax.set_yticks(y, [row["module"].replace("starlette.", "") for row in ordered], fontsize=7.5)
    ax.set_xlim(0, max(propagated) * 1.28)
    ax.set_xlabel("风险分数")
    ax.set_title("Starlette 中间件模块的传播抬升", loc="left", fontweight="bold")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.grid(axis="x", color="#eaf0f4", linewidth=0.7)
    ax.set_axisbelow(True)
    fig.tight_layout()
    _save(fig, "fig_risk_scatter.png")


def validation_figure(validation: dict) -> None:
    observations = validation["observations"]
    valid = [o for o in observations if o["metrics"]["local"]["auc"] is not None]
    colors = {"httpx": "#2c7fb8", "click": "#e08b2c", "rich": "#8e5bb5",
              "starlette": "#2a9d8f", "marshmallow": "#d45d79", "urllib3": "#4f6d7a"}
    valid.sort(key=lambda o: o["metrics"]["propagated"]["auc"] - o["metrics"]["local"]["auc"])
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.9), gridspec_kw={"width_ratios": [1.45, 1]})
    ax = axes[0]
    y = np.arange(len(valid))
    for i, observation in enumerate(valid):
        local = observation["metrics"]["local"]["auc"]
        propagated = observation["metrics"]["propagated"]["auc"]
        color = colors.get(observation["repository"], "#5e7387")
        ax.plot([local, propagated], [i, i], color=color, linewidth=1.15, alpha=0.65)
        ax.scatter([local], [i], s=27, color="#8899a9", zorder=3, edgecolor="white", linewidth=0.4)
        ax.scatter([propagated], [i], s=30, color=color, zorder=4, edgecolor="white", linewidth=0.4)
    ax.scatter([], [], s=26, color="#8899a9", label="局部风险")
    ax.scatter([], [], s=30, color="#7c8d9e", label="传播风险")
    labels = [f"{o['repository']} {o['ref']}" for o in valid]
    ax.set_yticks(y, labels, fontsize=7.2)
    ax.set_xlim(0.58, 1.0)
    ax.set_xlabel("AUC（未来 180 天缺陷修复模块识别）")
    ax.set_title("各评估切片的 AUC 配对变化", loc="left", fontweight="bold")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.grid(axis="x", color="#eaf0f4", linewidth=0.7)
    ax.set_axisbelow(True)
    ax = axes[1]
    labels2 = ["AUC", "Precision@k", "Recall@k"]
    local_vals = [
        validation["aggregate"]["local"]["auc_mean"],
        validation["aggregate"]["local"]["precision_at_k_mean"],
        validation["aggregate"]["local"]["recall_at_k_mean"],
    ]
    prop_vals = [
        validation["aggregate"]["propagated"]["auc_mean"],
        validation["aggregate"]["propagated"]["precision_at_k_mean"],
        validation["aggregate"]["propagated"]["recall_at_k_mean"],
    ]
    x = np.arange(len(labels2))
    width = 0.34
    bars1 = ax.bar(x - width / 2, local_vals, width=width, color="#9fb0c0", label="局部风险")
    bars2 = ax.bar(x + width / 2, prop_vals, width=width, color="#2a9d8f", label="传播风险")
    for bars in (bars1, bars2):
        ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=7.4)
    ax.set_xticks(x, labels2)
    ax.set_ylim(0, 1.0)
    ax.set_title("总体指标（15 个有效切片均值）", loc="left", fontweight="bold")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.grid(axis="y", color="#eaf0f4", linewidth=0.7)
    ax.set_axisbelow(True)
    fig.tight_layout()
    _save(fig, "fig_validation.png")


def main() -> int:
    benchmark, validation = _load()
    architecture()
    corpus_scale(benchmark)
    evolution_edges(benchmark)
    risk_propagation()
    validation_figure(validation)
    if (REPORTS / "urllib3.html").exists():
        # Keep this as an optional screenshot source for the dashboard figure.
        pass
    print(f"Wrote figures to {FIGURES}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
