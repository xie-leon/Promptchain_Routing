"""OEE / FPY bar chart generation for analysis reports."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from analyzer import get_metric_value

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def empty_chart(message: str = "本次分析未包含该指标") -> Figure:
    fig, ax = plt.subplots(figsize=(8, 3))
    ax.text(0.5, 0.5, message, ha="center", va="center", transform=ax.transAxes)
    ax.set_axis_off()
    return fig


def plot_metric_barchart(
    records: list[dict],
    metric_key: str,
    target_percent: float,
    *,
    title: str | None = None,
) -> Figure:
    if not records:
        return empty_chart(f"无 {metric_key} 数据")

    sorted_records = sorted(
        records,
        key=lambda r: (r.get("year", 0), r.get("month", 0), r.get("factory_name", "")),
    )

    periods: list[tuple[int, int]] = []
    period_labels: list[str] = []
    for r in sorted_records:
        key = (r["year"], r["month"])
        if key not in periods:
            periods.append(key)
            period_labels.append(f"{r['year']}-{r['month']:02d}")

    factories = sorted({r["factory_name"] for r in sorted_records})
    data = {
        (r["factory_name"], r["year"], r["month"]): round(
            get_metric_value(r, metric_key) * 100, 2
        )
        for r in sorted_records
    }

    x = list(range(len(periods)))
    n = len(factories)
    width = min(0.8 / max(n, 1), 0.35)

    fig, ax = plt.subplots(figsize=(max(8, len(periods) * 1.6), 5))

    for i, factory in enumerate(factories):
        values = [data.get((factory, y, m), 0.0) for y, m in periods]
        offset = (i - (n - 1) / 2) * width
        positions = [xi + offset for xi in x]
        colors = ["#e74c3c" if v < target_percent else "#3498db" for v in values]
        ax.bar(positions, values, width=width * 0.9, label=factory, color=colors)
        for pos, val in zip(positions, values):
            ax.text(pos, val + 0.3, f"{val:.1f}%", ha="center", va="bottom", fontsize=8)

    ax.axhline(
        y=target_percent,
        color="#e67e22",
        linestyle="--",
        linewidth=2,
        label=f"目标 {target_percent:.2f}%",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(period_labels)
    ax.set_ylabel(f"{metric_key} (%)")
    ax.set_xlabel("月份")
    ax.set_title(title or f"各工厂月度 {metric_key} 对比")
    y_max = max(max(data.values(), default=target_percent), target_percent)
    ax.set_ylim(0, min(105, y_max + 8))
    ax.legend(loc="upper right", fontsize=9)
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    fig.tight_layout()
    return fig


def plot_oee_barchart(records: list[dict], target_percent: float = 85.0) -> Figure:
    return plot_metric_barchart(records, "OEE", target_percent)


def plot_fpy_barchart(records: list[dict], target_percent: float = 99.2) -> Figure:
    return plot_metric_barchart(records, "FPY", target_percent)
