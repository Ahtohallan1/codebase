#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')  # 非交互式后端，无需显示
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import blended_transform_factory


def parse_file(filename: str):
    """解析日志文件，返回 (events, max_reserved_mb)。

    events 为空表示 OOM 或无有效 timeline，但若日志中有 max reserved 行仍会解析显存。
    文件不存在则返回 None。
    max_reserved_mb 为 None 表示日志中未出现显存行。
    """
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

    max_reserved = 0.0
    found_mem = False
    for line in lines:
        line = line.strip()
        if not line:
            continue
        match = re.match(r'rank (\d+),([^:]+):([^,]+),([^,]+)', line)
        if match and min_start_time != float('inf'):
            rank, task_type, start_time, end_time = match.groups()
            start_time = float(start_time)
            end_time = float(end_time)
            adjusted_start = (start_time - min_start_time) * 1000000
            adjusted_end = (end_time - min_start_time) * 1000000
            duration = adjusted_end - adjusted_start
            events.append({'ts': adjusted_start, 'dur': duration})
        m_mem = re.search(r'max reserved:\s*([\d.]+)', line, re.I)
        if m_mem:
            found_mem = True
            max_reserved = max(max_reserved, float(m_mem.group(1)))

    mem_mb = max_reserved if found_mem else None
    return events, mem_mb


def get_makespan(events):
    """从事件列表计算 makespan（秒）；无事件则为 None（OOM）"""
    if not events:
        return None
    return max(e['ts'] + e['dur'] for e in events) / 1e6


def load_results(base_dir: Path, strategy_list, length_list):
    """加载 makespan 与各策略最大显存（GB，由日志 MB 除以 1024）"""
    results = {}
    memory_gb = {}
    for strategy in strategy_list:
        results[strategy] = {}
        memory_gb[strategy] = {}
        for length in length_list:
            log_file = base_dir / strategy / f"{length}.txt"
            parsed = parse_file(str(log_file))
            if parsed is None:
                events, max_r_mb = None, None
            else:
                events, max_r_mb = parsed
            makespan = get_makespan(events)
            batch = 8 if "8" in base_dir.name else 32
            if not makespan is None:
                makespan = batch / makespan
            results[strategy][length] = makespan  # None 表示 OOM 或文件不存在
            # OOM 时仍可能从日志读到 max_reserved
            memory_gb[strategy][length] = (
                max_r_mb / 1024.0 if max_r_mb is not None else None
            )
    return results, memory_gb


def get_bubble_ratio(strategy, length, config):
    """返回 bubble 占比 [0,1]；无对应配置时返回 None。"""
    s = strategy.lower()
    if s == "1f1b":
        return 0.273
    if s == "zbpp":
        return 0.111
    if s == "interleaved":
        return 0.158
    if s == "hanayo":
        return 0.261
    if s == "ours":
        if config == "8gpu-tp":
            return 0.059
        if config == "32gpu-tp2":
            return 0.059 if length <= 4096 else 0.111
    return None


def get_comm_volume(strategy, length, config):
    """通信量（与公式一致，单位 GB）。"""
    strategy = strategy.lower()
    hidden_size = 4096 if config == "8gpu-tp" else 5120
    if strategy == '1f1b':
        return 96 * length * hidden_size * 2 / (1024 * 1024 * 1024)
    elif strategy == 'zbpp':
        return 96 * length * hidden_size * 2 / (1024 * 1024 * 1024)
    elif strategy == 'interleaved':
        return 192 * length * hidden_size * 2 / (1024 * 1024 * 1024)
    elif strategy == 'hanayo':
        return 192 * length * hidden_size * 2 / (1024 * 1024 * 1024)
    elif strategy == 'ours':
        return 192 * length * hidden_size * 2 / (1024 * 1024 * 1024)


def plot_subplot(
    ax,
    results,
    memory_gb,
    strategy_list,
    length,
    config,
    title,
    show_ylabel=False,
    show_ylabel_right=False,
):
    """绘制单个子图：柱状图 + 右轴折线（各策略 max_reserved，GB）"""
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
    span = y_max - y_min

    for i, (bar, is_oom) in enumerate(zip(bars, oom_indices)):
        if is_oom:
            bar.set_height(0)
            bar.set_visible(False)
            ax.text(i, y_min + span * 0.02, 'Out of Memory', ha='center', va='bottom',
                    fontsize=12, rotation=90, color='red', fontweight='bold')

    for i, strategy in enumerate(strategy_list):
        r = get_bubble_ratio(strategy, length, config)
        if r is None:
            continue
        ax.text(
            i,
            y_min,
            f"{r:.1%}",
            ha="center",
            va="top",
            fontsize=12,
            color="0.2",
        )

    # 为底部百分数留出空间，避免被裁切
    ax.set_ylim(y_min - span * 0.08, y_max)

    if show_ylabel:
        ax.set_ylabel('Throughput (samples/s)', fontsize=14)
    ax.set_title(title, fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels([])
    ax.tick_params(axis='y', labelsize=14)

    mem_y = [
        float(memory_gb[strategy].get(length))
        if memory_gb[strategy].get(length) is not None
        else np.nan
        for strategy in strategy_list
    ]
    ax2 = ax.twinx()
    ax2.plot(x, mem_y, color='#2C3E50', marker='s', markersize=5, linewidth=1.5, clip_on=False)
    if show_ylabel_right:
        ax2.set_ylabel('Peak memory (GB)', fontsize=14)
    ax2.tick_params(axis='y', labelsize=14)
    ax2.set_ylim(0, 50)

    # 每个柱子上方、贴近子图上沿：通信量（GB）
    trans_top = blended_transform_factory(ax.transData, ax.transAxes)
    for i, strategy in enumerate(strategy_list):
        vol = get_comm_volume(strategy, length, config)
        if vol is None:
            continue
        ax.text(
            i,
            0.98,
            f"{vol:.2f}",
            transform=trans_top,
            ha="center",
            va="top",
            fontsize=10,
            color="0.2",
            zorder=10,
            clip_on=False,
        )


def main():
    strategy_list = ["1F1B", "ZBPP", "Hanayo", "interleaved", "Ours"]
    strategy_names = ['1F1B', 'ZBPP', 'Hanayo', 'Interleaved 1F1B', 'TriPipe']
    length_list = [2048, 4096, 6144, 8192]
    colors = ['#4A90D9', '#E85D75', '#7CB342', '#FFB74D', '#9575CD']

    base = Path(__file__).parent
    results_8gpu, mem_8gpu = load_results(base / "8gpu-tp", strategy_list, length_list)
    results_32gpu, mem_32gpu = load_results(base / "32gpu-tp2", strategy_list, length_list)

    fig = plt.figure(figsize=(18, 6))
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
            mem_8gpu,
            strategy_list,
            length,
            "8gpu-tp",
            f"sequence length={length}",
            show_ylabel=(col == 0),
            show_ylabel_right=(col == len(length_list) - 1),
        )

    # 第二行：32gpu-tp2
    for col, length in enumerate(length_list):
        plot_subplot(
            bottom_axes[col],
            results_32gpu,
            mem_32gpu,
            strategy_list,
            length,
            "32gpu-tp2",
            f"sequence length={length}",
            show_ylabel=(col == 0),
            show_ylabel_right=(col == len(length_list) - 1),
        )

    # 为每行底部的 suptitle 留出空间；wspace 加大以免相邻子图左右 y 轴（含 twinx）挤在一起
    top_subfig.subplots_adjust(bottom=0.1, wspace=0.3)
    bottom_subfig.subplots_adjust(bottom=0.1, wspace=0.3)
    top_subfig.suptitle("(a) 8 GPU, Llama3-8B", y=0.04, fontsize=14)
    bottom_subfig.suptitle("(b) 32 GPU, Qwen3-14B", y=0.04, fontsize=14)

    legend_handles = [
        Patch(facecolor=color, label=label)
        for color, label in zip(colors, strategy_names)
    ]
    legend_handles.append(
        Line2D([0], [0], color='#2C3E50', marker='s', markersize=8, linewidth=1.5, label='Peak memory (GB)')
    )
    fig.legend(
        handles=legend_handles,
        loc='upper center',
        ncol=6,
        bbox_to_anchor=(0.5, 1.08),
        fontsize=14,
        frameon=False
    )

    out_path = base / "e2e_result.pdf"
    plt.savefig(out_path, format='pdf', bbox_inches='tight')
    print(f"图片已保存至: {out_path}")


if __name__ == "__main__":
    main()
