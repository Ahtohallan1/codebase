#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import re
import os
from typing import List, Dict, Any, Optional

# 在受限环境下避免 Matplotlib 写入用户主目录
os.environ.setdefault("MPLCONFIGDIR", os.path.join(os.path.dirname(__file__), ".mplconfig"))

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

def parse_file(filename: str) -> List[Dict[str, Any]]:
    """
    解析zbv.txt文件，返回Chrome tracing格式的事件列表
    """
    events = []
    min_start_time = float('inf')
    
    # 第一遍：找到最小开始时间
    with open(filename, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
                
            # 解析格式：rank <x>,<Type name>: <begin time>,<end time>
            match = re.match(r'rank (\d+),([^:]+):([^,]+),([^,]+)', line)
            if match:
                rank, task_type, start_time, end_time = match.groups()
                start_time = float(start_time)
                min_start_time = min(min_start_time, start_time)
    
    # 第二遍：生成事件
    with open(filename, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
                
            match = re.match(r'rank (\d+),([^:]+):([^,]+),([^,]+)', line)
            if match:
                rank, task_type, start_time, end_time = match.groups()
                start_time = float(start_time)
                end_time = float(end_time)
                
                # 调整时间，从0开始
                adjusted_start = (start_time - min_start_time) * 1000000  # 转换为微秒
                adjusted_end = (end_time - min_start_time) * 1000000
                duration = adjusted_end - adjusted_start
                
                # 解析任务类型，提取前缀和后缀用于颜色分类
                parts = task_type.split('-')
                if len(parts) >= 3:
                    task_prefix = parts[0]  # F, B, W
                    task_suffix = parts[2]  # 0, 1
                    color_key = f"{task_prefix}-{task_suffix}"  # F-0, F-1, B-0, B-1, W-0, W-1
                else:
                    color_key = task_type
                
                # 映射到Chrome tracing支持的cname颜色
                color_mapping = {
                    "F-0": "background_memory_dump",      # 蓝色
                    "F-1": "background_memory_dump",     # 绿色
                    "B-0": "good",     # 橙色
                    "B-1": "good",       # 红色
                    "W-0": "thread_state_iowait", # 紫色
                    "W-1": "thread_state_iowait"       # 灰色
                }
                
                chrome_cname = color_mapping.get(color_key, "thread_state_unknown")
                
                # 创建Chrome tracing事件
                event = {
                    "name": task_type,  # 只显示任务类型名称
                    "cname": chrome_cname,  # 使用Chrome tracing支持的cname
                    "ph": "X",  # Complete event
                    "ts": adjusted_start,
                    "dur": duration,
                    "pid": int(rank),  # 使用rank作为进程ID
                    "tid": 1,  # 线程ID，这里统一设为1
                    "args": {
                        "rank": int(rank),
                        "task_type": task_type,
                        "original_start": start_time,
                        "original_end": end_time
                    }
                }
                events.append(event)
    
    return events


def get_comm_ratio(events):
    warmup = 0
    last_rank = 0
    max_time = 0
    
    for event in events:
        if event["pid"] < 3 and event["name"] == 'F-0-0':
            warmup += event["dur"]
        if event["pid"] == 3:
            last_rank += event["dur"]
            max_time = max(max_time, event["ts"] + event["dur"])
    
    comm_time = max_time - warmup - last_rank
    return comm_time / 1e6


if __name__ == "__main__":
    # 画一张柱状图：三簇(4096/6144/8192)，每簇三柱(baseline/deadlock-free/overlap)
    # baseline 无数值，用文字“deadlock issue”替代
    length_list = [4096, 6144, 8192]
    deadlock_free_key = "mid"
    overlap_key = "opt"

    # 收集通信时间（秒）
    results: Dict[str, Dict[int, Optional[float]]] = {
        deadlock_free_key: {},
        overlap_key: {},
    }
    for strategy in [deadlock_free_key, overlap_key]:
        for length in length_list:
            log_file = f"{length}-{strategy}.txt"
            try:
                events = parse_file(log_file)
                results[strategy][length] = get_comm_ratio(events)
            except FileNotFoundError:
                results[strategy][length] = None

    x = np.arange(len(length_list))
    bar_w = 0.24
    pos_baseline = x - bar_w
    pos_deadlock_free = x
    pos_overlap = x + bar_w

    deadlock_free_vals = [results[deadlock_free_key][L] for L in length_list]
    overlap_vals = [results[overlap_key][L] for L in length_list]

    # 缺失值按0画，并标注N/A
    deadlock_free_heights = [v if v is not None else 0.0 for v in deadlock_free_vals]
    overlap_heights = [v if v is not None else 0.0 for v in overlap_vals]

    fig, ax = plt.subplots(figsize=(8.5, 4.2))

    # baseline：不画柱子，只占位（透明），确保三簇对齐
    ax.bar(pos_baseline, [0.0] * len(length_list), width=bar_w, color="none", edgecolor="none")

    b1 = ax.bar(
        pos_deadlock_free,
        deadlock_free_heights,
        width=bar_w,
        label="deadlock-free",
        color="#66B2FF",
        edgecolor="black",
        linewidth=0.6,
    )
    b2 = ax.bar(
        pos_overlap,
        overlap_heights,
        width=bar_w,
        label="overlap",
        color="#FFB570",
        edgecolor="black",
        linewidth=0.6,
    )

    ax.set_xticks(x)
    ax.set_xticklabels([str(L) for L in length_list], fontsize=16)
    ax.tick_params(axis="y", labelsize=14)
    ax.set_xlabel("Sequence length", fontsize=18)
    ax.set_ylabel("non-overlapped comm. time (s)", fontsize=16)
    ax.grid(True, alpha=0.25, axis="y")

    # baseline 文本列：每个簇的 baseline 位置写“deadlock issue”
    ymax = max([0.0] + deadlock_free_heights + overlap_heights)
    text_y = max(0.02, 0.06 * ymax)  # 避免贴着x轴
    for i in range(len(length_list)):
        ax.text(
            pos_baseline[i],
            text_y,
            "deadlock issue",
            ha="center",
            va="bottom",
            fontsize=18,
            color="#cc0000",
            fontweight="bold",
            rotation=90,
        )

    # 对缺失值标注 N/A
    for rect, v in zip(b1, deadlock_free_vals):
        if v is None:
            ax.text(rect.get_x() + rect.get_width() / 2, text_y, "N/A", ha="center", va="bottom", fontsize=12)
    for rect, v in zip(b2, overlap_vals):
        if v is None:
            ax.text(rect.get_x() + rect.get_width() / 2, text_y, "N/A", ha="center", va="bottom", fontsize=12)

    baseline_proxy = mpatches.Patch(facecolor="none", edgecolor="#cc0000", linewidth=2.0, label="baseline")
    ax.legend(handles=[baseline_proxy, b1, b2], fontsize=16, frameon=False, loc="upper left")
    plt.tight_layout()
    output_file = "comm_bar.pdf"
    plt.savefig(output_file, dpi=300, bbox_inches="tight")
    print(f"图表已保存到: {output_file}")