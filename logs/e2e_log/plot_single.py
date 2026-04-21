#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Union

import matplotlib

matplotlib.use("Agg")  # 非交互式后端，无需显示
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch


@dataclass(frozen=True)
class Panel:
    """一个配置对应一块子图区（其下为 策略名/序列长度.txt）；整图每行放两个 Panel。"""

    folder: Union[str, Path]
    batch_size: int
    title: str = ""

    def row_title(self) -> str:
        return self.title if self.title else str(self.folder)


def _resolve_log_root(base: Path, folder: Union[str, Path]) -> Path:
    p = Path(folder)
    if p.is_absolute():
        return p
    return (base / p).resolve()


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
    # 磁盘上策略子目录名（小写）；图例显示 strategy_labels
    strategy_list = ["1f1b", "zbpp", "hanayo", "interleaved", "ours"]
    strategy_labels = ["1F1B", "ZBPP", "Hanayo", "interleaved", "Ours"]
    length_list = [4096, 6144, 8192]
    colors = ["#4A90D9", "#E85D75", "#7CB342", "#FFB74D", "#9575CD"]

    base = Path(__file__).parent

    # 增删行：每项对应一行子图。folder 可为相对 e2e_log 的路径，或绝对路径
    PANELS: List[Panel] = [
        Panel("8gpu-tp", 8, "(a) 8 GPU, Llama3-8B"),
        Panel("lchm_logs", 32, "(b) 32 GPU, Llama3-8B"),
        Panel("lclm_logs", 32, "(c) 32 GPU, Qwen3-14B"),
        Panel("lclm_logs", 32, "(d) 32 GPU, Qwen3-14B"),
    ]

    if not PANELS:
        raise SystemExit("PANELS 为空，请至少配置一行")

    n_seq = len(length_list)
    panels_per_row = 2
    n_grid_rows = math.ceil(len(PANELS) / panels_per_row)
    panel_w = 3.2 * n_seq + 0.9
    # 右侧留白略减，避免整图过宽导致两列之间“缝”在视觉上过大
    fig_w = panel_w * panels_per_row + 0.55
    fig_h = 2.75 * n_grid_rows + 0.85
    fig = plt.figure(figsize=(fig_w, fig_h))

    outer = fig.add_gridspec(
        n_grid_rows,
        panels_per_row,
        hspace=0.38,
        wspace=-1,
        width_ratios=[1, 1],
    )

    for idx, panel in enumerate(PANELS):
        gr, gc = divmod(idx, panels_per_row)
        sf = fig.add_subfigure(outer[gr, gc])
        row_axes = sf.subplots(1, n_seq)
        if n_seq == 1:
            row_axes = np.array([row_axes])
        else:
            row_axes = np.atleast_1d(row_axes)

        log_root = _resolve_log_root(base, panel.folder)
        results = load_results(log_root, strategy_list, length_list, panel.batch_size)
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

    for idx in range(len(PANELS), n_grid_rows * panels_per_row):
        gr, gc = divmod(idx, panels_per_row)
        fig.add_subfigure(outer[gr, gc]).set_visible(False)

    legend_handles = [
        Patch(facecolor=color, label=label)
        for color, label in zip(colors, strategy_labels)
    ]
    fig.legend(
        handles=legend_handles,
        loc="upper center",
        ncol=5,
        bbox_to_anchor=(0.5, 1.02),
        fontsize=14,
        frameon=False,
    )

    out_path = base / "e2e_result.pdf"
    plt.savefig(out_path, format="pdf", bbox_inches="tight")
    print(f"图片已保存至: {out_path}")


if __name__ == "__main__":
    main()
