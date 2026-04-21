#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from typing import List, Dict, Any, Optional
import os
import argparse

comm_bound = 0.020

def parse_file(filename: str) -> List[Dict[str, Any]]:
    events = []
    min_start_time = float('inf')
    
    with open(filename, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
                
            match = re.match(r'rank (\d+),([^:]+):([^,]+),([^,]+)', line)
            if match:
                rank, task_type, start_time, end_time = match.groups()
                start_time = float(start_time)
                min_start_time = min(min_start_time, start_time)
    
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
                
                adjusted_start = (start_time - min_start_time)
                adjusted_end = (end_time - min_start_time)
                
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
    parts = task_type.split('-')
    if len(parts) >= 3:
        task_prefix = parts[0]  # F, B, W
        task_suffix = parts[2]  # 0, 1
        color_key = f"{task_prefix}-{task_suffix}"
    else:
        color_key = task_type
    
    color_mapping = {
        "F-0": "#4383F6",      
        "F-1": "#66B2FF",      
        "B-0": "#34A754",      
        "B-1": "#97D077",      
        "W-0": "#EA6B66",      
        "W-1": "#FFB570",      
        "COMM": "#9E9E9E",     
    }
    
    return color_mapping.get(color_key, "#000000")

def plot_strategy_timeline(ax, events: List[Dict[str, Any]], strategy_name: str, max_time: float):

    pids = sorted(set(event["pid"] for event in events))
    num_pids = len(pids)
    
    pid_to_y = {pid: num_pids - 1 - i for i, pid in enumerate(pids)}
    
    for event in events:
        pid = event["pid"]
        start = event["start"]
        duration = event["duration"]
        task_type = event["task_type"]
        color = get_task_color(task_type)
        
        y_pos = pid_to_y[pid]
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
    
    ax.set_yticks(range(num_pids))
    ax.set_yticklabels([f"rank {pid}" for pid in reversed(pids)])
    ax.tick_params(axis="y", labelsize=22)
    ax.tick_params(axis="x", labelsize=22)
    
    name_map = {}
    name_map["2048-mid"] = "deadlock-free"
    name_map["2048-opt"] = "overlap"
    name_map["4096-mid"] = "deadlock-free"
    name_map["4096-opt"] = "overlap"

    ax.set_title(f"{name_map[strategy_name]}", fontsize=24)
    
    ax.set_xlim(0, max_time)
    
    ax.grid(True, alpha=0.3, axis='x')
    
    return ax


def filter_events_by_max_start(events: List[Dict[str, Any]], max_start: Optional[float]) -> List[Dict[str, Any]]:
    if max_start is None:
        return events
    return [e for e in events if e.get("start", float("inf")) <= max_start]


def add_comm_time(events):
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
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--max-start",
        type=float,
        default=0.6,
    )
    args = parser.parse_args()

    strategy_list = ["4096-mid", "4096-opt"]

    all_events = {}
    max_time = 0
    
    for strategy in strategy_list:
        log_file = f"comm_logs/{strategy}.txt"
        if not os.path.exists(log_file):
            continue
        
        events = parse_file(log_file)
        events = add_comm_time(events)
        events = filter_events_by_max_start(events, args.max_start)
        if not events:
            continue
        all_events[strategy] = events
        
        strategy_max_time = max(event["end"] for event in events)
        max_time = max(max_time, strategy_max_time)
    
    strategies_present = [s for s in strategy_list if s in all_events]
    num_strategies = len(strategies_present)
    fig, axes = plt.subplots(
        1,
        num_strategies,
        figsize=(7 * num_strategies, 6),
        sharex=True,
    )
    
    if num_strategies == 1:
        axes = [axes]
    
    for idx, strategy in enumerate(strategies_present):
        events = all_events[strategy]
        plot_strategy_timeline(axes[idx], events, strategy, max_time)
        if idx > 0:
            axes[idx].tick_params(axis="y", left=False, labelleft=False)
    
    fig.supxlabel("Timeline (s)", fontsize=24)
    
    legend_elements = [
        mpatches.Patch(color="#4383F6", label="F (stage 0-3)"),
        mpatches.Patch(color="#66B2FF", label="F (stage 4-7)"),
        mpatches.Patch(color="#9E9E9E", label="overlapped comm."),
        mpatches.Patch(color="#B5739D", label="non-overlapped comm."),
    ]
    fig.legend(handles=legend_elements, loc='upper center', bbox_to_anchor=(0.5, 1.1), ncol=6, fontsize=22)
    
    plt.tight_layout()

    output_file = "figure16.pdf"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')

if __name__ == "__main__":
    main()
