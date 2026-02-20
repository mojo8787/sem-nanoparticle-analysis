#!/usr/bin/env python3
"""
Nanoparticle analysis from SEM/TEM images using HyperSpy + ParticleSpy.
Falls back to scikit-image if ParticleSpy is not installed.
"""

import argparse
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe

# Prefer best-practice stack: HyperSpy + ParticleSpy
try:
    import hyperspy.api as hs
    import particlespy.api as ps
    from particlespy.segptcls import process as seg_process
    HAS_PARTICLE_SPY = True
except ImportError:
    HAS_PARTICLE_SPY = False

# Fallback
from skimage import io, filters, morphology, measure
from skimage.util import img_as_float


def _run_particlespy(
    image_path: str,
    px_per_um: Optional[float],
    output_prefix: Optional[str],
    min_size: int = 15,
    gaussian: float = 1.0,
    threshold: str = "otsu",
    invert: bool = True,
) -> None:
    """Run analysis with HyperSpy + ParticleSpy."""
    path = Path(image_path)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(1)

    print("Using HyperSpy + ParticleSpy")
    print(f"Loading: {path}")
    sig = hs.load(str(path))
    # Ensure 2D signal (single image)
    if sig.data.ndim > 2:
        sig = sig.sum(axis=tuple(range(2, sig.data.ndim)))
    if sig.data.ndim == 3 and sig.data.shape[-1] in (3, 4):
        sig.data = sig.data[:, :, :3].mean(axis=2)
    if sig.data.ndim != 2:
        print("Expected 2D image.", file=sys.stderr)
        sys.exit(1)

    # Calibration: scale in µm per pixel
    if px_per_um is not None and px_per_um > 0:
        scale_um = 1.0 / px_per_um
        for ax in sig.axes_manager.signal_axes:
            ax.scale = scale_um
            ax.units = "µm"
        unit = "µm"
    else:
        unit = "px"

    # Parameters for automated segmentation (no GUI)
    params = ps.parameters()
    params.generate(
        threshold=threshold,
        watershed=False,
        invert=invert,
        min_size=min_size,
        gaussian=gaussian,
        store_im=False,
    )

    # Segmentation mask / labeled image for plotting
    labeled = seg_process(sig, params)
    n = len(np.unique(labeled)) - 1  # exclude 0 (background)
    if n == 0:
        print("No particles detected. Try --no-invert or different --min-size.")
        return

    # Full particle analysis (diameters, areas, etc.)
    particles = ps.particle_analysis(sig, params)
    n = len(particles.list)

    # Extract equivalent circular diameter (ParticleSpy: 'circdiam' in µm or px)
    import math
    diameters = []
    for p in particles.list:
        prop = p.properties.get("circdiam")
        if prop is not None and "value" in prop:
            diameters.append(prop["value"])
        else:
            a = p.properties.get("area", {}).get("value")
            if a is not None:
                diameters.append(2 * (a / math.pi) ** 0.5)
            else:
                diameters.append(np.nan)
    diameters = np.array(diameters)
    diameters = diameters[~np.isnan(diameters)]

    if len(diameters) == 0:
        print("Could not read particle sizes from ParticleSpy output.")
        return

    print(f"Particles found: {n}")
    print(f"Equivalent diameter: min={diameters.min():.3f} {unit}, max={diameters.max():.3f} {unit}, mean={np.mean(diameters):.3f} {unit}")

    # Optional: save particle table to CSV
    if output_prefix:
        try:
            import pandas as pd
            rows = []
            for i, p in enumerate(particles.list):
                row = {"particle": i + 1}
                for k, v in p.properties.items():
                    if isinstance(v, dict) and "value" in v:
                        row[k] = v["value"]
                rows.append(row)
            df = pd.DataFrame(rows)
            out = Path(output_prefix)
            out.parent.mkdir(parents=True, exist_ok=True)
            csv_path = str(out) + "_particles.csv"
            df.to_csv(csv_path, index=False)
            print(f"Saved: {csv_path}")
        except Exception as e:
            print(f"Could not save CSV: {e}")

    # Plots
    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    axes[0].imshow(sig.data, cmap="gray")
    axes[0].set_title("Original")
    axes[0].axis("off")

    axes[1].imshow(labeled, cmap="nipy_spectral")
    axes[1].set_title(f"Segmentation ({n} particles)")
    axes[1].axis("off")

    axes[2].hist(diameters, bins=min(30, max(n // 5, 5)), color="steelblue", edgecolor="black", alpha=0.8)
    axes[2].set_xlabel(f"Equivalent diameter ({unit})")
    axes[2].set_ylabel("Count")
    axes[2].set_title("Size distribution")
    plt.tight_layout()

    if output_prefix:
        out = Path(output_prefix)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(str(out) + "_analysis.png", dpi=150, bbox_inches="tight")
        print(f"Saved: {output_prefix}_analysis.png")
        plt.close(fig)

    # Annotated illustration: image with size labels on each particle
    px_per_um = (1.0 / sig.axes_manager.signal_axes[0].scale) if sig.axes_manager.signal_axes[0].scale else None
    if px_per_um and px_per_um > 0 and n <= 80:  # annotate if not too many
        fig2, ax2 = plt.subplots(1, 1, figsize=(10, 10))
        ax2.imshow(sig.data, cmap="gray")
        ax2.axis("off")
        for i, p in enumerate(particles.list):
            x_um = p.properties.get("x", {}).get("value")
            y_um = p.properties.get("y", {}).get("value")
            d_um = p.properties.get("circdiam", {}).get("value")
            if x_um is None or y_um is None or d_um is None:
                continue
            col_px = y_um * px_per_um
            row_px = x_um * px_per_um
            d_nm = d_um * 1000
            label = f"{d_nm:.0f} nm"
            ax2.annotate(
                label,
                xy=(col_px, row_px),
                fontsize=7,
                color="lime",
                ha="center",
                va="center",
                path_effects=[pe.withStroke(linewidth=2, foreground="black")],
            )
        ax2.set_title("SEM image with particle sizes (nm)", fontsize=12)
        if output_prefix:
            fig2.savefig(str(Path(output_prefix)) + "_annotated.png", dpi=150, bbox_inches="tight")
            print(f"Saved: {output_prefix}_annotated.png")
            plt.close(fig2)
        else:
            plt.show()


def _run_fallback(
    image_path: str,
    px_per_um: Optional[float],
    output_prefix: Optional[str],
) -> None:
    """Fallback: scikit-image only."""
    path = Path(image_path)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(1)

    print("Using scikit-image (install hyperspy and particlespy for full stack)")
    img = io.imread(str(path))
    if img.ndim == 3:
        img = img[:, :, :3].mean(axis=2)
    img = img_as_float(img)

    thresh = filters.threshold_otsu(img)
    binary = img > thresh
    if binary.sum() > binary.size // 2:
        binary = ~binary
    binary = morphology.remove_small_objects(binary, max_size=15)
    binary = morphology.remove_small_holes(binary, max_size=15)

    labeled = measure.label(binary)
    regions = measure.regionprops(labeled)
    areas_px = np.array([r.area for r in regions])
    equiv_diam_px = 2 * np.sqrt(areas_px / np.pi)
    unit = "px"
    if px_per_um and px_per_um > 0:
        equiv_diam_px = equiv_diam_px / px_per_um
        unit = "µm"
    n = len(areas_px)
    print(f"Particles found: {n}")
    if n > 0:
        print(f"Equivalent diameter: min={equiv_diam_px.min():.3f} {unit}, max={equiv_diam_px.max():.3f} {unit}, mean={np.mean(equiv_diam_px):.3f} {unit}")

    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    axes[0].imshow(img, cmap="gray")
    axes[0].set_title("Original")
    axes[0].axis("off")
    axes[1].imshow(labeled, cmap="nipy_spectral")
    axes[1].set_title(f"Segmentation ({n} particles)")
    axes[1].axis("off")
    axes[2].hist(equiv_diam_px, bins=min(30, max(n // 5, 5)), color="steelblue", edgecolor="black", alpha=0.8)
    axes[2].set_xlabel(f"Equivalent diameter ({unit})")
    axes[2].set_ylabel("Count")
    axes[2].set_title("Size distribution")
    plt.tight_layout()
    if output_prefix:
        Path(output_prefix).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(str(output_prefix) + "_analysis.png", dpi=150, bbox_inches="tight")
        print(f"Saved: {output_prefix}_analysis.png")
        plt.close(fig)
    else:
        plt.show()


def main():
    ap = argparse.ArgumentParser(description="Nanoparticle analysis from SEM/TEM images")
    ap.add_argument("image", nargs="?", default="image copy 4.png", help="Path to image")
    ap.add_argument("--px-per-um", type=float, default=None, help="Pixels per µm (scale bar)")
    ap.add_argument("--save", "-o", dest="output_prefix", default=None, help="Output prefix for figure and CSV")
    ap.add_argument("--min-size", type=int, default=15, help="Min particle area (px); default 15")
    ap.add_argument("--gaussian", type=float, default=1.0, help="Gaussian smoothing sigma; default 1")
    ap.add_argument("--invert", action="store_true", help="Invert threshold (for dark particles on bright background)")
    ap.add_argument("--fallback", action="store_true", help="Force scikit-image fallback even if ParticleSpy is installed")
    args = ap.parse_args()

    if HAS_PARTICLE_SPY and not args.fallback:
        _run_particlespy(
            args.image,
            px_per_um=args.px_per_um,
            output_prefix=args.output_prefix,
            min_size=args.min_size,
            gaussian=args.gaussian,
            invert=args.invert,
        )
    else:
        _run_fallback(args.image, args.px_per_um, args.output_prefix)


if __name__ == "__main__":
    main()
