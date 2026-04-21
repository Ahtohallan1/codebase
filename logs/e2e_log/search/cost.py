#!/usr/bin/env python3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


if __name__ == "__main__":
    old_time = [0, 0.072, 0.436, 12.086, 1800, 1800, 1800, 1800]
    new_time = [0, 0.076, 0.199, 0.385, 0.61, 0.714, 0.79, 1.029]
    num_nodes = [1, 2, 3, 4, 5, 6, 7, 8]

    plt.figure(figsize=(8, 5))
    plt.plot(num_nodes, old_time, marker="o", linewidth=2, label="old_time")
    plt.plot(num_nodes, new_time, marker="s", linewidth=2, label="new_time")

    plt.xlabel("num_nodes")
    plt.ylabel("time")
    plt.title("Old vs New Time")
    plt.yscale("log")
    # plt.ylim(0, 1000)
    plt.grid(True, linestyle="--", alpha=0.4)
    plt.legend()
    plt.tight_layout()
    plt.savefig("search_time.pdf", dpi=300)