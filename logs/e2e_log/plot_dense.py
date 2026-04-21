#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch


@dataclass(frozen=True)
class Point:
    throughput: Optional[float]  # samples/s
    status: str  # "ok" | "oom" | "missing"


@dataclass(frozen=True)
class Panel:
    folder: str
    batch_size: int
    title: str


def _parse_events(filename: Path) -> Optional[List[Dict[str, float]]]:
    """
    解析日志文件为事件列表（仅用于计算 makespan）。
    - 文件不存在：返回 None
    - 文件存在但无有效事件：返回 []（视为 OOM/无数据）
    """
    try:
        content = filename.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None

    lines = [ln.strip() for ln in content.strip().split("\n") if ln.strip()]
    if not lines:
        return []

    min_start = float("inf")
    for line in lines:
        m = re.match(r"rank (\d+),([^:]+):([^,]+),([^,]+)", line)
        if not m:
            continue
        _rank, _task, start_time, _end_time = m.groups()
        min_start = min(min_start, float(start_time))

    if min_start == float("inf"):
        return []

    events: List[Dict[str, float]] = []
    for line in lines:
        m = re.match(r"rank (\d+),([^:]+):([^,]+),([^,]+)", line)
        if not m:
            continue
        _rank, _task, start_time, end_time = m.groups()
        start = float(start_time) - min_start
        end = float(end_time) - min_start
        events.append({"ts": start, "dur": end - start})
    return events


def _makespan_s(events: List[Dict[str, float]]) -> Optional[float]:
    if not events:
        return None
    return max(e["ts"] + e["dur"] for e in events)


def _load_folder(
    base_dir: Path,
    strategies: List[str],
    lengths: List[int],
    batch_size: int,
) -> Dict[str, Dict[int, Point]]:
    out: Dict[str, Dict[int, Point]] = {s: {} for s in strategies}
    for s in strategies:
        for L in lengths:
            log_path = base_dir / s / f"{L}.txt"
            events = _parse_events(log_path)
            if events is None:
                out[s][L] = Point(throughput=None, status="missing")
                continue
            ms = _makespan_s(events)
            if ms is None or ms <= 0:
                out[s][L] = Point(throughput=None, status="oom")
                continue
            out[s][L] = Point(throughput=batch_size / ms, status="ok")
    return out


def _plot_grouped_bar(
    ax: plt.Axes,
    data: Dict[str, Dict[int, Point]],
    strategies: List[str],
    strategy_labels: Dict[str, str],
    lengths: List[int],
    title: str,
    show_ylabel: bool,
) -> None:
    x = np.arange(len(lengths))
    n = len(strategies)
    total_width = 0.82
    w = total_width / n

    colors = {
        "1f1b": "#4A90D9",
        "zbpp": "#E85D75",
        "hanayo": "#7CB342",
        "interleaved": "#FFB74D",
        "ours": "#9575CD",
    }

    ymax = 0.0
    for i, s in enumerate(strategies):
        offset = (i - (n - 1) / 2.0) * w
        heights = []
        statuses = []
        for L in lengths:
            p = data[s][L]
            heights.append(p.throughput if p.throughput is not None else 0.0)
            statuses.append(p.status)
        bars = ax.bar(x + offset, heights, width=w * 0.95, color=colors.get(s, "0.6"))
        for j, (bar, st) in enumerate(zip(bars, statuses)):
            if st == "ok":
                ymax = max(ymax, float(bar.get_height()))
                continue
            bar.set_height(0.0)
            bar.set_alpha(0.0)
            label = "OOM" if st == "oom" else "N/A"
            ax.text(
                x[j] + offset,
                0,
                label,
                ha="center",
                va="bottom",
                fontsize=10,
                rotation=90,
                color="red" if st == "oom" else "0.35",
                fontweight="bold" if st == "oom" else "normal",
            )

    ax.set_title(title, fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels([str(L) for L in lengths], fontsize=12)
    ax.tick_params(axis="y", labelsize=12)
    ax.grid(True, axis="y", alpha=0.25)
    if show_ylabel:
        ax.set_ylabel("Throughput (samples/s)", fontsize=13)

    if ymax <= 0:
        ax.set_ylim(0, 1)
    else:
        ax.set_ylim(0, ymax * 1.18)


def _plot_panels(
    panels: List[Panel],
    *,
    base_dir: Path,
    lengths: List[int],
    strategies: List[str],
    strategy_labels: Dict[str, str],
    ncols: int = 2,
) -> plt.Figure:
    if not panels:
        raise SystemExit("PANELS 为空：请至少配置一个子图面板")
    if ncols <= 0:
        raise SystemExit(f"ncols 必须 > 0：收到 {ncols}")

    n = len(panels)
    nrows = int(math.ceil(n / ncols))
    fig_w = 14 if ncols == 2 else max(8, 6 * ncols)
    # 每行子图高度（英寸）；调小以更紧凑
    fig_h = 3.6 * nrows
    fig, axes = plt.subplots(nrows, ncols, figsize=(fig_w, fig_h), sharey=False)

    axes_list = list(axes.ravel()) if isinstance(axes, np.ndarray) else [axes]

    for idx, panel in enumerate(panels):
        ax = axes_list[idx]
        data = _load_folder(base_dir / panel.folder, strategies, lengths, batch_size=panel.batch_size)
        _plot_grouped_bar(
            ax,
            data,
            strategies,
            strategy_labels,
            lengths,
            title=panel.title,
            show_ylabel=(idx % ncols == 0),
        )

    for j in range(n, len(axes_list)):
        axes_list[j].axis("off")

    legend_handles = [
        Patch(
            facecolor={
                "1f1b": "#4A90D9",
                "zbpp": "#E85D75",
                "hanayo": "#7CB342",
                "interleaved": "#FFB74D",
                "ours": "#9575CD",
            }[s],
            label=strategy_labels.get(s, s),
        )
        for s in strategies
    ]
    fig.legend(
        handles=legend_handles,
        loc="upper center",
        ncol=len(strategies),
        bbox_to_anchor=(0.5, 1.02),
        fontsize=12,
        frameon=False,
    )
    fig.supxlabel("Sequence length", fontsize=13, y=0.01)
    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    return fig


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out",
        type=str,
        default=str(Path(__file__).parent / "dense_result.pdf"),
        help="输出文件路径（仅支持 .pdf）",
    )
    args = parser.parse_args()

    base = Path(__file__).parent
    lengths = [2048, 4096, 6144, 8192]
    strategies = ["1f1b", "zbpp", "hanayo", "interleaved", "ours"]
    strategy_labels = {
        "1f1b": "1F1B",
        "zbpp": "ZBPP",
        "hanayo": "Hanayo",
        "interleaved": "Interleaved 1F1B",
        "ours": "Ours",
    }

    out_path = Path(args.out)
    if out_path.suffix.lower() != ".pdf":
        raise SystemExit(f"--out 仅支持 .pdf：收到 {out_path}")

    # 在这里随便增删子图：每行两个子图自动排版
    PANELS: List[Panel] = [
        Panel(folder="8gpu-tp", batch_size=8, title="(a) 8 GPU, TP"),
        Panel(folder="32gpu-tp2", batch_size=32, title="(b) 32 GPU, TP=2"),
        Panel(folder="8gpu-tp", batch_size=8, title="(a) 8 GPU, TP"),
        Panel(folder="32gpu-tp2", batch_size=32, title="(b) 32 GPU, TP=2"),
    ]
    fig = _plot_panels(
        PANELS,
        base_dir=base,
        lengths=lengths,
        strategies=strategies,
        strategy_labels=strategy_labels,
        ncols=2,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    print(f"图片已保存至: {out_path}")


if __name__ == "__main__":
    main()
