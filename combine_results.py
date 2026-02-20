#!/usr/bin/env python3
"""
Combine per-image particle CSVs into one table and plot combined size distribution.
"""

import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main():
    results_dir = Path("/Users/mojo87/Desktop/nanomps ") / "results"
    pattern = "results_*_particles.csv"
    files = sorted(results_dir.glob(pattern))
    if not files:
        print("No results_*_particles.csv files found.")
        return

    diam_col = "equivalent circular diameter"
    dfs = []
    for f in files:
        df = pd.read_csv(f)
        if diam_col not in df.columns:
            continue
        # e.g. results_5um_particles.csv -> 5um -> "5 µm" for labels
        prefix = f.stem.replace("results_", "").replace("_particles", "")
        display_label = prefix.replace("um", " µm") if "um" in prefix else prefix + " µm"
        df["image"] = display_label
        dfs.append(df)

    if not dfs:
        print("No valid CSVs with diameter column.")
        return

    combined = pd.concat(dfs, ignore_index=True)
    combined["diameter_nm"] = combined[diam_col] * 1000
    out_csv = results_dir / "combined_particles.csv"
    combined.to_csv(out_csv, index=False)
    print(f"Saved: {out_csv}")
    print(f"Total particles: {len(combined)} from {combined['image'].nunique()} images")

    # Summary figure: combined histogram + per-image summary
    fig, axes = plt.subplots(2, 1, figsize=(10, 8), height_ratios=[1.2, 1])

    ax1, ax2 = axes
    all_d = combined["diameter_nm"]
    ax1.hist(all_d, bins=40, color="steelblue", edgecolor="white", alpha=0.8, label="All particles")
    ax1.axvline(all_d.mean(), color="coral", linestyle="--", linewidth=2, label=f"Mean {all_d.mean():.0f} nm")
    ax1.set_xlabel("Equivalent diameter (nm)")
    ax1.set_ylabel("Count")
    ax1.set_title("Combined size distribution (all images)")
    ax1.legend()

    # Per-image mean ± std as bar or summary
    summary = combined.groupby("image")["diameter_nm"].agg(["mean", "std", "count"]).reset_index()
    summary = summary.sort_values("mean")
    x = range(len(summary))
    ax2.barh(x, summary["mean"], xerr=summary["std"].fillna(0), capsize=3, color="teal", alpha=0.8)
    ax2.set_yticks(x)
    ax2.set_yticklabels([f"{row['image']} (n={int(row['count'])})" for _, row in summary.iterrows()], fontsize=9)
    ax2.set_xlabel("Mean diameter (nm)")
    ax2.set_title("Mean size per image")
    ax2.set_xlim(0, max(summary["mean"] + summary["std"].fillna(0)) * 1.15)

    plt.tight_layout()
    out_fig = results_dir / "combined_size_distribution.png"
    fig.savefig(str(out_fig), dpi=150, bbox_inches="tight")
    print(f"Saved: {out_fig}")
    plt.close(fig)


if __name__ == "__main__":
    main()
