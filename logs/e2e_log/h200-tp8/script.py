#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import re
from typing import List, Dict, Any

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

if __name__ == "__main__":
    strategy_list = ["1f1b", "zbpp", "interleaved", "hanayo", "ours"]
    length_list = [2048, 4096, 6144, 8192]
    
    

    # 收集所有makespan数据
    results = {}
    for strategy in strategy_list:
        results[strategy] = {}
        for length in length_list:
            log_file = f"{strategy}/{length}.txt"
            try:
                events = parse_file(log_file)
                if not events:
                    results[strategy][length] = "OOM"
                else:
                    makespan = max(event['ts'] + event['dur'] for event in events) / 1e6
                    results[strategy][length] = makespan
            except FileNotFoundError:
                results[strategy][length] = None
    
    # 打印表格（每列的值除以 ours 的值）
    # 表头
    header = f"{'Strategy':<15}"
    for length in length_list:
        header += f"{str(length):>12}"
    print(header)
    print("-" * len(header))
    
    # 数据行
    for strategy in strategy_list:
        row = f"{strategy:<15}"
        for length in length_list:
            val = results[strategy][length]
            if val == "OOM":
                row += f"{'OOM':>12}"
            elif val is not None:
                ours_val = results["ours"][length]
                if ours_val is not None and ours_val != "OOM" and ours_val > 0:
                    ratio = val / ours_val
                    row += f"{ratio:>12.3f}"
                else:
                    row += f"{'N/A':>12}"
            else:
                row += f"{'N/A':>12}"
        print(row)