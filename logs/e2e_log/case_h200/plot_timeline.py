#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from typing import List, Dict, Any
import os

def parse_file(filename: str) -> List[Dict[str, Any]]:
    """
    解析txt文件，返回事件列表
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
                
                # 调整时间，从0开始（转换为秒）
                adjusted_start = (start_time - min_start_time)
                adjusted_end = (end_time - min_start_time)
                
                # 创建事件
                event = {
                    "name": task_type,
                    "start": adjusted_start,
                    "end": adjusted_end,
                    "duration": adjusted_end - adjusted_start,
                    "pid": int(rank),
                    "task_type": task_type
                }
                events.append(event)
    
    return events

def get_task_color(task_type: str) -> str:
    """
    根据任务类型返回颜色
    """
    parts = task_type.split('-')
    if len(parts) >= 3:
        task_prefix = parts[0]  # F, B, W
        task_suffix = parts[2]  # 0, 1
        color_key = f"{task_prefix}-{task_suffix}"
    else:
        color_key = task_type
    
    color_mapping = {
        "F-0": "#4383F6",      # 蓝色
        "F-1": "#66B2FF",       # 绿色
        "B-0": "#34A754",       # 橙色
        "B-1": "#97D077",       # 红色
        "W-0": "#EA6B66",       # 紫色
        "W-1": "#FFB570"        # 灰色
    }
    
    return color_mapping.get(color_key, "#000000")

def plot_strategy_timeline(ax, events: List[Dict[str, Any]], strategy_name: str, max_time: float):
    """
    在给定的axes上绘制一个strategy的时序图
    """
    # 获取所有pid并排序
    pids = sorted(set(event["pid"] for event in events))
    num_pids = len(pids)
    
    # 为每个pid分配y位置（从上往下，从小到大）
    # pid 0在最上面，pid最大值在最下面
    pid_to_y = {pid: num_pids - 1 - i for i, pid in enumerate(pids)}
    
    # 绘制每个事件
    for event in events:
        pid = event["pid"]
        start = event["start"]
        duration = event["duration"]
        task_type = event["task_type"]
        color = get_task_color(task_type)
        
        y_pos = pid_to_y[pid]
        # 使用barh绘制水平条形图
        ax.barh(y_pos, duration, left=start, height=0.6, 
                color=color, edgecolor='black', linewidth=0.5, alpha=0.8)

        if event['comm_start'] is not None:
            comm_color = '#9E9E9E' if event['comm_overlapped'] else '#B5739D'
            if 'F' in task_type:
                ax.barh(y_pos+0.5, event['start'] - event['comm_start'], left=event['comm_start'], height=0.4, 
                        color=comm_color)
            elif 'B' in task_type:
                ax.barh(y_pos-0.5, event['start'] - event['comm_start'], left=event['comm_start'], height=0.4, 
                        color=comm_color)
    
    # 设置y轴标签
    ax.set_yticks(range(num_pids))
    ax.set_yticklabels([f"rank {num_pids - 1 - pid}" for pid in pids])
    ax.tick_params(axis='both', labelsize=14)
    # ax.set_ylabel("进程ID", fontsize=10)
    
    name_map = {}
    name_map["zbpp"] = "ZBPP"
    name_map["ours-12"] = "TriPipe"
    ax.set_title(f"{name_map[strategy_name]}", fontsize=14)
    # 设置x轴范围
    ax.set_xlim(0, max_time)
    
    # 添加网格
    ax.grid(True, alpha=0.3, axis='x')
    
    return ax


def add_comm_time(events):
    comm_bound = 0.020
    def get_pre_event(event, events):
        task_type, mb, chunk = event["name"].split("-")
        mb, chunk = int(mb), int(chunk)
        rank = event["pid"]
        pre_name = None
        pre_rank = None
        if task_type == 'F':
            if rank == 0 and chunk == 0:
                pre_name, pre_rank = None, None
            elif rank > 0:
                pre_name = event['name']
                pre_rank = rank - 1
            else:
                pre_name = f"F-{mb}-{chunk-1}"
                pre_rank = 3
        elif task_type == 'B':
            if rank == 3 and chunk == 1:
                pre_name, pre_rank = None, None
            elif rank < 3:
                pre_name = event['name']
                pre_rank = rank + 1
            else:
                pre_name = f"B-{mb}-{chunk+1}"
                pre_rank = 0
        
        for e in events:
            if e["name"] == pre_name and e["pid"] == pre_rank:
                return e
        return None

    def is_overlapped(start, end, events, pid):
        for event in events:
            if event["pid"] == pid:
                overlap = max(0, min(end, event['end']) - max(start, event['start']))
                if overlap / (end - start) > 0.5:
                    return True
        return False
    
    for event in events:
        pre_event = get_pre_event(event, events)
        if pre_event is not None:
            event["comm_start"] = max(pre_event['end'], event['start'] - comm_bound)
            event["comm_overlapped"] = is_overlapped(event["comm_start"], event["start"], events, event["pid"])
        else:
            event["comm_start"] = None
            
    return events


def main():
    strategy_list = ["zbpp", "ours-12"]
    # strategy_list = ["ours-12"]
    
    # 解析所有strategy的数据
    all_events = {}
    max_time = 0
    
    for strategy in strategy_list:
        log_file = f"{strategy}.txt"
        if not os.path.exists(log_file):
            print(f"警告: 文件 {log_file} 不存在")
            continue
        
        events = parse_file(log_file)
        events = add_comm_time(events)
        all_events[strategy] = events
        
        # 计算最大时间
        strategy_max_time = max(event['end'] for event in events)
        max_time = max(max_time, strategy_max_time)
    
    # 创建图表
    num_strategies = len(all_events)
    fig, axes = plt.subplots(num_strategies, 1, figsize=(16, 2.5 * num_strategies), 
                             sharex=True)
    
    # 如果只有一个strategy，确保axes是列表
    if num_strategies == 1:
        axes = [axes]
    
    # 绘制每个strategy
    for idx, strategy in enumerate(strategy_list):
        if strategy not in all_events:
            continue
        
        events = all_events[strategy]
        plot_strategy_timeline(axes[idx], events, strategy, max_time)
    
    # 设置共享x轴标签（只在最下面的子图显示）
    axes[-1].set_xlabel("Timeline (s)", fontsize=14, loc='right')
    # 往上微调，让label更贴近x轴线
    axes[-1].xaxis.set_label_coords(1.0, -0.05)
    
    # 创建图例
    legend_elements = [
        mpatches.Patch(color="#4383F6", label="F(stage 0-3)"),
        mpatches.Patch(color="#66B2FF", label="F(stage 4-7)"),
        mpatches.Patch(color="#34A754", label="B(stage 0-3)"),
        mpatches.Patch(color="#97D077", label="B(stage 4-7)"),
        mpatches.Patch(color="#EA6B66", label="W(stage 0-3)"),
        mpatches.Patch(color="#FFB570", label="W(stage 4-7)"),
        mpatches.Patch(color="#9E9E9E", label="overlapped comm"),
        mpatches.Patch(color="#B5739D", label="non-overlapped comm"),
        
    ]
    fig.legend(handles=legend_elements, loc='upper center', bbox_to_anchor=(0.5, 1.05), ncol=8, fontsize=12)
    
    # 调整布局
    plt.tight_layout()

    # 保存图片
    output_file = "timeline_comparison.pdf"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"图表已保存到: {output_file}")
    
    # 显示图表
    # plt.show()

if __name__ == "__main__":
    main()
