#!/usr/bin/env python3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import re
from pathlib import Path
from typing import Optional


if __name__ == "__main__":
    def parse_search_log(path: Path):
        end_time_ms_by_mb: dict[int, float] = {}
        solver_time_s_by_mb: dict[int, float] = {}

        last_solver_time_s: Optional[float] = None
        solver_re = re.compile(r"^\s*Solver time:\s*([0-9]*\.?[0-9]+)\s*seconds\s*$")
        end_re = re.compile(r"^\s*MB\s+(\d+)\s+end time:\s*([0-9]*\.?[0-9]+)\s*$")

        for line in path.read_text(encoding="utf-8").splitlines():
            m = solver_re.match(line)
            if m:
                last_solver_time_s = float(m.group(1))
                continue

            m = end_re.match(line)
            if m:
                mb = int(m.group(1))
                end_time_ms_by_mb[mb] = float(m.group(2))
                if last_solver_time_s is not None:
                    solver_time_s_by_mb[mb] = last_solver_time_s
                continue

        return end_time_ms_by_mb, solver_time_s_by_mb

    def build_list_from_mb_map(m: dict[int, float], max_mb: int, fill: float) -> list[float]:
        return [m.get(i, fill) for i in range(1, max_mb + 1)]

    def cumulative_with_cap(per_mb_s: list[Optional[float]], cap_s: float) -> list[float]:
        out: list[float] = []
        cur = 0.0
        for v in per_mb_s:
            if v is None:
                cur = cap_s
            else:
                cur = min(cap_s, cur + float(v))
            out.append(cur)
        return out

    base_end_ms_by_mb, base_solver_s_by_mb = parse_search_log(Path("search_logs/base.txt"))
    our_end_ms_by_mb, our_solver_s_by_mb = parse_search_log(Path("search_logs/our.txt"))

    max_mb = max(
        max(base_end_ms_by_mb.keys(), default=0),
        max(our_end_ms_by_mb.keys(), default=0),
    )

    bar_old_time = build_list_from_mb_map(base_end_ms_by_mb, max_mb, fill=0.0)
    bar_new_time = build_list_from_mb_map(our_end_ms_by_mb, max_mb, fill=0.0)
    bar_num_nodes = list(range(1, max_mb + 1))
    bar_num_nodes_display = [n * 24 for n in bar_num_nodes]

    bar_old_time = [t / 1e3 for t in bar_old_time]
    bar_new_time = [t / 1e3 for t in bar_new_time]

    base_solver_per_mb = [base_solver_s_by_mb.get(i) for i in range(1, max_mb + 1)]
    our_solver_per_mb = [our_solver_s_by_mb.get(i) for i in range(1, max_mb + 1)]
    line_old_time = cumulative_with_cap(base_solver_per_mb, cap_s=60.0)
    line_new_time = cumulative_with_cap(our_solver_per_mb, cap_s=60.0)

    x = np.arange(len(bar_num_nodes))
    width = 0.35

    fig, ax1 = plt.subplots(figsize=(8, 4))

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
    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(handles1 + handles2, labels1 + labels2, loc="best", fontsize=14)

    # ax1.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig("figure14.pdf", dpi=300)