#!/usr/bin/env python3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


if __name__ == "__main__":
    # 柱状图数据（左 y 轴）
    bar_old_time = [1383.887, 1535.797, 1687.707, 1919.24, 2328.223, 2628.115, 0, 0]
    bar_new_time = [1383.887, 1535.797, 1704.153, 1939.714, 2328.223, 2707.153, 3053.845, 3437.098]
    bar_num_nodes = [1, 2, 3, 4, 5, 6, 7, 8]
    # 仅放大 x 轴刻度显示值，不改变柱子/折线的位置
    bar_num_nodes_display = [n * 24 for n in bar_num_nodes]

    bar_old_time = [t / 1e3 for t in bar_old_time]
    bar_new_time = [t / 1e3 for t in bar_new_time]
    # for idx in range(len(bar_old_time)):
        # print(1 - bar_old_time[idx] / bar_new_time[idx])

    # 折线图数据（右 y 轴），来自 cost.py，取前 5 个与柱状图对齐
    line_old_time = [0.01, 0.030, 0.220, 1.368, 3.055, 29.44, 60, 60]
    line_new_time_tmp = [0.01, 0.082, 0.048, 0.067, 0.114, 0.162, 0.225, 0.188]
    line_new_time = [0.01]
    for i in range(len(line_new_time_tmp)-1):
        line_new_time.append(line_new_time_tmp[i] + line_new_time[-1])

    x = np.arange(len(bar_num_nodes))
    width = 0.35

    fig, ax1 = plt.subplots(figsize=(8, 4))

    # 左边柱状图
    bar_old_time_plot = [np.nan if t == 0 else t for t in bar_old_time]
    ax1.bar(
        x - width / 2,
        bar_old_time_plot,
        width=width,
        label="baseline execution time",
        color="#66B2FF",
        alpha=1.0,
        edgecolor="black",
        linewidth=1.0,
    )
    ax1.bar(
        x + width / 2,
        bar_new_time,
        width=width,
        label="TriPipe execution time",
        color="#FFB570",
        alpha=1.0,
        edgecolor="black",
        linewidth=1.0,
    )
    for i, t in enumerate(bar_old_time):
        if t == 0:
            ax1.text(
                x[i] - width / 2,
                0,
                "Cannot finish within one hour",
                rotation=90,
                va="bottom",
                ha="center",
                fontsize=12,
                fontweight="bold",
                color="#4383F6",
                clip_on=False,
            )
    # ax1.set_xlabel("Number of microbatches",fontsize=14)
    ax1.set_xlabel("Number of tasks",fontsize=14)
    ax1.set_ylabel("Execution Time (s)", fontsize=14)
    ax1.tick_params(axis="y", labelsize=12)
    ax1.set_xticks(x)
    ax1.set_xticklabels(bar_num_nodes_display, fontsize=12)

    # 右边折线图（与柱状图共用 x 位置，避免偏移）
    ax2 = ax1.twinx()
    ax2.plot(
        x,
        line_old_time,
        marker="o",
        linewidth=2,
        label="baseline search time",
        color="#34A754",
    )
    ax2.plot(
        x,
        line_new_time,
        marker="s",
        linewidth=2,
        label="TriPipe search time",
        color="#CC0000",
    )
    ax2.set_ylabel("Search Time (s)", fontsize=14)
    ax2.tick_params(axis="y", labelsize=12)
    ax2.set_ylim(-1, 50)
    # ax2.set_yscale("log")
    # ax2.set_yticks([0.1, 1, 10, 100, 1000])

    # 合并图例
    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(handles1 + handles2, labels1 + labels2, loc="best", fontsize=14)

    # ax1.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig("search_perf_and_time.pdf", dpi=300)