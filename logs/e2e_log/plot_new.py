#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""固定布局：12 子图（2 行 × 6 列），每 3 列一组，对应一个日志目录。"""

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

BASE = Path(__file__).parent

LENGTH_LIST = [4096, 6144, 8192]

GROUPS = [
    ("lchm_logs", 32),
    ("lclm_logs", 32),
    ("hchm_logs", 64),
    ("hclm_logs", 64),
]

# 日志目录名 -> 图上显示的组标题（按需修改）
GROUP_DISPLAY_NAMES = {
    "lchm_logs": "(a) 32x L40S GPU, Llama3-8B",
    "lclm_logs": "(b) 32x L40S GPU, Qwen3-14B",
    "hchm_logs": "(c) 32x H200 GPU, Qwen3-14B",
    "hclm_logs": "(d) 32x H200 GPU, Qwen3-32B",
}


def _group_display_title(folder: str) -> str:
    return GROUP_DISPLAY_NAMES.get(folder, folder)

STRATEGY_LIST = ["1f1b", "zbpp", "hanayo", "interleaved", "ours"]
STRATEGY_LABELS = ["1F1B", "ZBPP", "Hanayo", "interleaved 1F1B", "TriPipe"]
COLORS = ["#4A90D9", "#E85D75", "#7CB342", "#FFB74D", "#9575CD"]

# 全局字体偏大
FS_YLABEL = 20
FS_XLABEL = 18
FS_TICK = 16
FS_GROUP = 20
FS_LEGEND = 20
FS_OOM = 18


def parse_file(filename: str):
    events = []
    min_start_time = float("inf")

    try:
        with open(filename, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError:
        return None

    lines = content.strip().split("\n")
    for line in lines:
        line = line.strip()
        if not line:
            continue
        match = re.match(r"rank (\d+),([^:]+):([^,]+),([^,]+)", line)
        if match:
            _r, _t, start_time, _e = match.groups()
            min_start_time = min(min_start_time, float(start_time))

    for line in lines:
        line = line.strip()
        if not line:
            continue
        match = re.match(r"rank (\d+),([^:]+):([^,]+),([^,]+)", line)
        if match:
            _r, _t, start_time, end_time = match.groups()
            start_time = float(start_time)
            end_time = float(end_time)
            adjusted_start = (start_time - min_start_time) * 1000000
            adjusted_end = (end_time - min_start_time) * 1000000
            events.append({"ts": adjusted_start, "dur": adjusted_end - adjusted_start})

    if not events:
        return None
    return events


def get_makespan(events):
    if events is None:
        return None
    return max(e["ts"] + e["dur"] for e in events) / 1e6


def load_results(log_root: Path, length_list, batch_size: int):
    results = {}
    for strategy in STRATEGY_LIST:
        results[strategy] = {}
        for length in length_list:
            log_file = log_root / strategy / f"{length}.txt"
            events = parse_file(str(log_file))
            ms = get_makespan(events)
            if ms is not None:
                results[strategy][length] = batch_size / ms
            else:
                results[strategy][length] = None
    return results


def print_all_values(loaded: list) -> None:
    """在终端打印所有组的 throughput（samples/s），缺失为 N/A。"""
    print("\n======== Throughput (samples/s) ========")
    for folder, results in loaded:
        title = _group_display_title(folder)
        print(f"\n--- {folder}  ({title}) ---")
        header = f"{'strategy':<16}" + "".join(f"{L:>14}" for L in LENGTH_LIST)
        print(header)
        print("-" * (16 + 14 * len(LENGTH_LIST)))
        for s in STRATEGY_LIST:
            parts = [f"{s:<16}"]
            for L in LENGTH_LIST:
                v = results[s].get(L)
                parts.append(f"{v:>14.6f}" if v is not None else f"{'N/A':>14}")
            print("".join(parts))
    print("\n========================================\n")


def plot_subplot(ax, results, length, show_ylabel: bool) -> None:
    x = np.arange(len(STRATEGY_LIST))
    width = 0.6

    values = []
    oom_indices = []
    for strategy in STRATEGY_LIST:
        val = results[strategy].get(length)
        if val is not None:
            values.append(val)
            oom_indices.append(False)
        else:
            values.append(0)
            oom_indices.append(True)

    bars = ax.bar(x, values, width, color=COLORS)

    valid_vals = [v for v in values if v > 0]
    one_f_one_b = values[0] if values and values[0] > 0 else None
    y_min = one_f_one_b * 0.5 if one_f_one_b is not None else 0
    y_max = max(valid_vals) * 1.15 if valid_vals else 1
    if y_min >= y_max:
        y_min = 0
    ax.set_ylim(y_min, y_max)

    for i, (bar, is_oom) in enumerate(zip(bars, oom_indices)):
        if is_oom:
            bar.set_height(0)
            bar.set_visible(False)
            ax.text(
                i,
                y_min + (y_max - y_min) * 0.02,
                "Out of Memory",
                ha="center",
                va="bottom",
                fontsize=FS_OOM,
                rotation=90,
                color="red",
                fontweight="bold",
            )

    # 每行仅最左侧一列显示 y 轴标签
    if show_ylabel:
        ax.set_ylabel("Throughput (samples/s)", fontsize=FS_YLABEL)
    ax.set_xticks([])
    ax.tick_params(axis="x", bottom=False, labelbottom=False)
    ax.tick_params(axis="y", labelsize=FS_TICK)

    # 子图下方：seq len（把 xlabel 往上收一点，给组 sub title 留空间）
    ax.set_xlabel(f"sequenth length={length}", fontsize=FS_XLABEL, labelpad=4)


def _group_subtitle_below(fig, ax_left, ax_right, text: str, *, gap: float = 0.02) -> None:
    """组标题放在该组三张子图 xlabel 下方，并留出固定间隙。

    之前用“轴位置 - 常数”的方式，在 tight_layout/adjust 后相对距离不稳定；
    这里改为读取 xlabel 的真实渲染位置，再把组标题放到其下方 gap。
    """
    p0 = ax_left.get_position()
    p1 = ax_right.get_position()
    xc = (p0.x0 + p1.x1) / 2

    renderer = fig.canvas.get_renderer()
    label_left = ax_left.xaxis.get_label()
    label_right = ax_right.xaxis.get_label()
    bb0 = label_left.get_window_extent(renderer=renderer)
    bb1 = label_right.get_window_extent(renderer=renderer)
    inv = fig.transFigure.inverted()
    y0 = inv.transform((0, min(bb0.y0, bb1.y0)))[1]

    y = y0 - gap
    fig.text(
        xc,
        y,
        text,
        ha="center",
        va="top",
        fontsize=FS_GROUP,
        transform=fig.transFigure,
    )


def main():
    fig, axes = plt.subplots(
        2,
        6,
        figsize=(24, 8),
        gridspec_kw={"wspace": 0.22},
    )

    loaded = []
    for folder, batch in GROUPS:
        root = BASE / folder
        loaded.append((folder, load_results(root, LENGTH_LIST, batch)))

    print_all_values(loaded)

    placements = [
        (0, 0, loaded[0]),
        (0, 3, loaded[1]),
        (1, 0, loaded[2]),
        (1, 3, loaded[3]),
    ]

    for row, col_start, (folder_name, results) in placements:
        for k, length in enumerate(LENGTH_LIST):
            c = col_start + k
            plot_subplot(
                axes[row, c],
                results,
                length,
                show_ylabel=(c == 0),
            )

    # 增大底部留白，避免更低的组标题被裁切
    plt.tight_layout(rect=[0, 0.10, 1, 0.92])
    # 再拉开上下两行间距（tight_layout 后仍可叠加调整）
    fig.subplots_adjust(hspace=0.3)
    fig.canvas.draw()

    for row, col_start, (folder_name, _results) in placements:
        _group_subtitle_below(
            fig,
            axes[row, col_start],
            axes[row, col_start + 2],
            _group_display_title(folder_name),
        )

    legend_handles = [
        Patch(facecolor=c, label=lbl) for c, lbl in zip(COLORS, STRATEGY_LABELS)
    ]
    fig.legend(
        handles=legend_handles,
        loc="upper center",
        ncol=5,
        bbox_to_anchor=(0.5, 0.95),
        fontsize=FS_LEGEND,
        frameon=False,
    )

    out_path = BASE / "plot_new_result.pdf"
    plt.savefig(out_path, format="pdf", bbox_inches="tight")
    print(f"图片已保存至: {out_path}")


if __name__ == "__main__":
    main()
