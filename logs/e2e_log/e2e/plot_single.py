#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

import matplotlib

matplotlib.use("Agg")  # 非交互式后端，无需显示
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch


@dataclass(frozen=True)
class Panel:
    """一行子图对应的数据目录（相对本脚本所在目录）。"""

    folder: str
    batch_size: int
    title: str = ""

    def row_title(self) -> str:
        return self.title if self.title else self.folder


def parse_file(filename: str):
    """解析日志文件，返回事件列表。空则返回 None（表示 OOM）"""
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
            rank, task_type, start_time, end_time = match.groups()
            start_time = float(start_time)
            min_start_time = min(min_start_time, start_time)

    for line in lines:
        line = line.strip()
        if not line:
            continue
        match = re.match(r"rank (\d+),([^:]+):([^,]+),([^,]+)", line)
        if match:
            rank, task_type, start_time, end_time = match.groups()
            start_time = float(start_time)
            end_time = float(end_time)
            adjusted_start = (start_time - min_start_time) * 1000000
            adjusted_end = (end_time - min_start_time) * 1000000
            duration = adjusted_end - adjusted_start
            events.append({"ts": adjusted_start, "dur": duration})

    if not events:
        return None
    return events


def get_makespan(events):
    """从事件列表计算 makespan（秒）"""
    if events is None:
        return None
    return max(e["ts"] + e["dur"] for e in events) / 1e6


def load_results(base_dir: Path, strategy_list, length_list, batch_size: int):
    """加载某目录下的所有策略和序列长度的 makespan 数据"""
    results = {}
    for strategy in strategy_list:
        results[strategy] = {}
        for length in length_list:
            log_file = base_dir / strategy / f"{length}.txt"
            events = parse_file(str(log_file))
            makespan = get_makespan(events)
            if not makespan is None:
                makespan = batch_size / makespan
            results[strategy][length] = makespan  # None 表示 OOM 或文件不存在
    return results


def plot_subplot(ax, results, strategy_list, length, title, show_ylabel=False):
    """绘制单个子图：柱状图，OOM 用文字替代"""
    x = np.arange(len(strategy_list))
    width = 0.6

    values = []
    oom_indices = []
    for strategy in strategy_list:
        val = results[strategy].get(length)
        if val is not None:
            values.append(val)
            oom_indices.append(False)
        else:
            values.append(0)
            oom_indices.append(True)

    colors = ["#4A90D9", "#E85D75", "#7CB342", "#FFB74D", "#9575CD"]
    bars = ax.bar(x, values, width, color=colors)

    valid_vals = [v for v in values if v > 0]
    one_f_one_b = values[0] if values and values[0] > 0 else None
    y_min = one_f_one_b * 0.5 if one_f_one_b is not None else 0
    y_max = max(valid_vals) * 1.05 if valid_vals else 1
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
                fontsize=12,
                rotation=90,
                color="red",
                fontweight="bold",
            )

    if show_ylabel:
        ax.set_ylabel("Throughput (samples/s)", fontsize=14)
    ax.set_title(title, fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels([])
    ax.tick_params(axis="y", labelsize=14)


def main():
    # 磁盘上策略子目录名（小写）；图例用 strategy_labels
    strategy_list = ["1f1b", "zbpp", "hanayo", "interleaved", "ours"]
    strategy_labels = ["1F1B", "ZBPP", "Hanayo", "interleaved", "Ours"]
    length_list = [4096, 6144, 8192]
    colors = ["#4A90D9", "#E85D75", "#7CB342", "#FFB74D", "#9575CD"]

    base = Path(__file__).parent

    # 增删子图行：每行对应一个文件夹；folder 为相对 base 的路径；batch_size 为吞吐换算用的 batch
    # 也可写 "../8gpu-tp" 引用上级 e2e_log 下的目录
    PANELS: List[Panel] = [
        Panel("hmlc", 8, "(a) HMLC"),
        Panel("lmlc", 8, "(b) LMLC"),
        Panel("hmlc", 8, "(c) HMLC"),
        Panel("lmlc", 8, "(d) LMLC"),
    ]

    if not PANELS:
        raise SystemExit("PANELS 为空，请至少配置一行")

    n_rows = len(PANELS)
    n_cols = len(length_list)
    # 第二项为整图高度：系数越小，每行子图越扁
    fig = plt.figure(figsize=(3.2 * n_cols + 1, 2.5 * n_rows + 0.8))
    subfigs = fig.subfigures(n_rows, 1)
    if n_rows == 1:
        subfigs_list = [subfigs]
    else:
        subfigs_list = list(subfigs)

    for r, panel in enumerate(PANELS):
        sf = subfigs_list[r]
        row_axes = sf.subplots(1, n_cols)
        if n_cols == 1:
            row_axes = np.array([row_axes])
        else:
            row_axes = np.atleast_1d(row_axes)

        results = load_results(
            base / panel.folder, strategy_list, length_list, panel.batch_size
        )
        for c, length in enumerate(length_list):
            plot_subplot(
                row_axes[c],
                results,
                strategy_list,
                length,
                f"sequence length={length}",
                show_ylabel=(c == 0),
            )
        sf.subplots_adjust(bottom=0.12, wspace=0.25)
        sf.suptitle(panel.row_title(), y=0.04, fontsize=14)

    legend_handles = [
        Patch(facecolor=color, label=label)
        for color, label in zip(colors, strategy_labels)
    ]
    fig.legend(
        handles=legend_handles,
        loc="upper center",
        ncol=5,
        bbox_to_anchor=(0.5, 1.05),
        fontsize=14,
        frameon=False,
    )

    out_path = base / "e2e_result.pdf"
    plt.savefig(out_path, format="pdf", bbox_inches="tight")
    print(f"图片已保存至: {out_path}")


if __name__ == "__main__":
    main()
