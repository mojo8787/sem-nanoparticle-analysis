#!/usr/bin/env python3
"""
Run particle analysis on all SEM images using per-image scale from image_scales.csv.
Then combine results. Skips image copy 5 (XPS spectrum).
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd

# Data folder: images in images/, config in config/, results written to results/
DATA_DIR = Path("/Users/mojo87/Desktop/nanomps ")
SCRIPT_DIR = Path("/Users/mojo87/Desktop/nanomps")
ANALYZE_SCRIPT = SCRIPT_DIR / "analyze_particles.py"
SCALES_CSV = DATA_DIR / "config" / "image_scales.csv"
IMAGES_DIR = DATA_DIR / "images"
RESULTS_DIR = DATA_DIR / "results"


def main():
    if not SCALES_CSV.exists():
        print("Create config/image_scales.csv with columns: image, display_name, view_field_um, px_per_um")
        sys.exit(1)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(SCALES_CSV)
    for _, row in df.iterrows():
        name = row["image"].strip()
        display_name = row.get("display_name", name).strip()
        # Output prefix from display_name: "5 µm" -> 5um, "10 µm" -> 10um
        prefix = display_name.replace(" µm", "um").replace(" ", "").strip()
        px = float(row["px_per_um"])
        img_path = IMAGES_DIR / name
        if not img_path.exists():
            print(f"Skip (not found): {name}")
            continue
        out_base = str(RESULTS_DIR / f"results_{prefix}")
        cmd = [
            sys.executable,
            str(ANALYZE_SCRIPT),
            str(img_path),
            "--px-per-um", str(px),
            "-o", out_base,
        ]
        print(f"Running: {display_name} ({name}, px_per_um={px}) ...")
        subprocess.run(cmd, cwd=str(SCRIPT_DIR), check=False)

    # Re-combine
    combine = SCRIPT_DIR / "combine_results.py"
    if combine.exists():
        print("Combining results ...")
        subprocess.run([sys.executable, str(combine)], cwd=str(SCRIPT_DIR), check=True)


if __name__ == "__main__":
    main()
