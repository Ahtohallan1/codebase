#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')  # 非交互式后端，无需显示
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch


def parse_file(filename: str):
    """解析日志文件，返回事件列表。空则返回 None（表示 OOM）"""
    events = []
    min_start_time = float('inf')

    try:
        with open(filename, 'r', encoding='utf-8') as f:
            content = f.read()
    except FileNotFoundError:
        return None

    lines = content.strip().split('\n')
    for line in lines:
        line = line.strip()
        if not line:
            continue
        match = re.match(r'rank (\d+),([^:]+):([^,]+),([^,]+)', line)
        if match:
            rank, task_type, start_time, end_time = match.groups()
            start_time = float(start_time)
            min_start_time = min(min_start_time, start_time)

    for line in lines:
        line = line.strip()
        if not line:
            continue
        match = re.match(r'rank (\d+),([^:]+):([^,]+),([^,]+)', line)
        if match:
            rank, task_type, start_time, end_time = match.groups()
            start_time = float(start_time)
            end_time = float(end_time)
            adjusted_start = (start_time - min_start_time) * 1000000
            adjusted_end = (end_time - min_start_time) * 1000000
            duration = adjusted_end - adjusted_start
            events.append({'ts': adjusted_start, 'dur': duration})

    if not events:
        return None
    return events


def get_makespan(events):
    """从事件列表计算 makespan（秒）"""
    if events is None:
        return None
    return max(e['ts'] + e['dur'] for e in events) / 1e6


def load_results(base_dir: Path, strategy_list, length_list):
    """加载某目录下的所有策略和序列长度的 makespan 数据"""
    results = {}
    for strategy in strategy_list:
        results[strategy] = {}
        for length in length_list:
            log_file = base_dir / strategy / f"{length}.txt"
            events = parse_file(str(log_file))
            makespan = get_makespan(events)
            batch = 8 if "8" in base_dir.name else 32
            if not makespan is None:
                makespan = batch / makespan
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

    colors = ['#4A90D9', '#E85D75', '#7CB342', '#FFB74D', '#9575CD']
    bars = ax.bar(x, values, width, color=colors)

    # y 轴从 1f1b 高度的一半开始；若 1f1b 不可用则从 0 开始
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
            ax.text(i, y_min + (y_max - y_min) * 0.02, 'Out of Memory', ha='center', va='bottom',
                    fontsize=12, rotation=90, color='red', fontweight='bold')

    if show_ylabel:
        ax.set_ylabel('Throughput (samples/s)', fontsize=14)
    ax.set_title(title, fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels([])
    ax.tick_params(axis='y', labelsize=14)


def main():
    strategy_list = ["1F1B", "ZBPP", "Hanayo", "interleaved", "Ours"]
    length_list = [2048, 4096, 6144, 8192]
    colors = ['#4A90D9', '#E85D75', '#7CB342', '#FFB74D', '#9575CD']

    base = Path(__file__).parent
    results_8gpu = load_results(base / "8gpu-tp", strategy_list, length_list)
    results_32gpu = load_results(base / "32gpu-tp2", strategy_list, length_list)

    fig = plt.figure(figsize=(16, 6))
    subfigs = fig.subfigures(2, 1)

    top_subfig = subfigs[0]
    bottom_subfig = subfigs[1]
    top_axes = top_subfig.subplots(1, 4)
    bottom_axes = bottom_subfig.subplots(1, 4)

    # 第一行：8gpu-tp
    for col, length in enumerate(length_list):
        plot_subplot(
            top_axes[col],
            results_8gpu,
            strategy_list,
            length,
            f"sequence length={length}",
            show_ylabel=(col == 0),
        )

    # 第二行：32gpu-tp2
    for col, length in enumerate(length_list):
        plot_subplot(
            bottom_axes[col],
            results_32gpu,
            strategy_list,
            length,
            f"sequence length={length}",
            show_ylabel=(col == 0),
        )

    # 为每行底部的 suptitle 留出空间
    top_subfig.subplots_adjust(bottom=0.1, wspace=0.25)
    bottom_subfig.subplots_adjust(bottom=0.1, wspace=0.25)
    top_subfig.suptitle("(a) 8 GPU, Llama3-8B", y=0.04, fontsize=14)
    bottom_subfig.suptitle("(b) 32 GPU, Qwen3-14B", y=0.04, fontsize=14)

    legend_handles = [
        Patch(facecolor=color, label=label)
        for color, label in zip(colors, strategy_list)
    ]
    fig.legend(
        handles=legend_handles,
        loc='upper center',
        ncol=5,
        bbox_to_anchor=(0.5, 1.05),
        fontsize=14,
        frameon=False
    )

    out_path = base / "e2e_result.pdf"
    plt.savefig(out_path, format='pdf', bbox_inches='tight')
    print(f"图片已保存至: {out_path}")


if __name__ == "__main__":
    main()
