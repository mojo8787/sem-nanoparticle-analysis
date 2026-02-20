#!/usr/bin/env python3
"""
Create an annotated illustration from an SEM image + results CSV.
Draws the image with particle sizes (nm) at each centroid. Optional: 2-panel
figure with size distribution. Uses matplotlib + patheffects for readable labels.
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np
import pandas as pd
from skimage import io


def load_image(path: str) -> np.ndarray:
    img = io.imread(path)
    if img.ndim == 3:
        img = img[:, :, :3].mean(axis=2)
    return img


def main():
    ap = argparse.ArgumentParser(description="Annotate SEM image with particle sizes from CSV")
    ap.add_argument("image", help="Path to SEM image")
    ap.add_argument("csv", help="Path to results_particles.csv (or similar)")
    ap.add_argument("--px-per-um", type=float, required=True, help="Pixels per µm (scale)")
    ap.add_argument("-o", "--output", default=None, help="Output path (default: image_annotated.png)")
    ap.add_argument("--panel", action="store_true", help="Add size-distribution panel beside image")
    ap.add_argument("--fontsize", type=float, default=7, help="Label font size")
    args = ap.parse_args()

    image_path = Path(args.image)
    csv_path = Path(args.csv)
    if not image_path.exists():
        raise SystemExit(f"Image not found: {image_path}")
    if not csv_path.exists():
        raise SystemExit(f"CSV not found: {csv_path}")

    img = load_image(str(image_path))
    df = pd.read_csv(csv_path)

    # CSV from our script: x, y in µm; "equivalent circular diameter" or "circdiam" in µm
    diam_col = "equivalent circular diameter" if "equivalent circular diameter" in df.columns else None
    if diam_col is None and "circdiam" in df.columns:
        diam_col = "circdiam"
    if diam_col is None:
        raise SystemExit("CSV must contain 'equivalent circular diameter' or 'circdiam'")
    if "x" not in df.columns or "y" not in df.columns:
        raise SystemExit("CSV must contain 'x' and 'y' columns (µm)")

    px_per_um = args.px_per_um
    # Convert µm to pixel: col = y_um * px_per_um, row = x_um * px_per_um (image row = x axis in our CSV)
    col_px = (df["y"].values * px_per_um).astype(float)
    row_px = (df["x"].values * px_per_um).astype(float)
    diam_um = df[diam_col].values
    diam_nm = diam_um * 1000

    if args.panel:
        fig, axes = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={"width_ratios": [1.2, 1]})
        ax_img, ax_hist = axes
    else:
        fig, ax_img = plt.subplots(1, 1, figsize=(10, 10))

    ax_img.imshow(img, cmap="gray")
    ax_img.axis("off")

    for i in range(len(df)):
        ax_img.annotate(
            f"{diam_nm[i]:.0f} nm",
            xy=(col_px[i], row_px[i]),
            fontsize=args.fontsize,
            color="lime",
            ha="center",
            va="center",
            path_effects=[pe.withStroke(linewidth=2, foreground="black")],
        )

    ax_img.set_title("SEM image with particle sizes (nm)", fontsize=12)

    if args.panel:
        ax_hist.hist(
            diam_nm,
            bins=min(25, max(len(diam_nm) // 4, 3)),
            color="teal",
            edgecolor="white",
            alpha=0.85,
        )
        ax_hist.set_xlabel("Equivalent diameter (nm)")
        ax_hist.set_ylabel("Count")
        ax_hist.set_title("Size distribution")
        ax_hist.axvline(np.mean(diam_nm), color="orange", linestyle="--", label=f"Mean {np.mean(diam_nm):.0f} nm")
        ax_hist.legend()

    plt.tight_layout()

    out = Path(args.output) if args.output else image_path.parent / (image_path.stem + "_annotated.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out), dpi=150, bbox_inches="tight")
    print(f"Saved: {out}")
    plt.close(fig)


if __name__ == "__main__":
    main()
