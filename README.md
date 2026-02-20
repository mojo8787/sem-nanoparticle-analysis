# Nanoparticle analysis (SEM/TEM)

Python scripts for particle sizing from SEM/TEM images using **HyperSpy** and **ParticleSpy**.

## Setup

```bash
cd nanomps
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Data layout

Analysis reads from and writes to the **data folder** (sibling `nanomps ` with a space). Expected structure:

```
nanomps /          # data folder
├── images/        # SEM/TEM images (e.g. image.png, image copy 4.png)
├── config/       # image_scales.csv (per-image px_per_um)
├── results/      # outputs: CSVs, analysis & annotated figures, combined_*
├── resenpsproject/
└── ...
```

## Commands

**Single image**

```bash
python analyze_particles.py "/path/to/image.png" --px-per-um 55 -o /path/to/results/run1
```

**All images (using config scales)**

```bash
python run_all_with_correct_scale.py
```

Uses `config/image_scales.csv` to run analysis on each image in `images/` and writes to `results/`. Then combines into `results/combined_particles.csv` and `results/combined_size_distribution.png`.

**Annotated figure from existing CSV**

```bash
python make_annotated_figure.py image.png results_run1_particles.csv --px-per-um 55 -o out --panel
```

**Combine only** (after running analysis per image)

```bash
python combine_results.py
```

## Scripts

| Script | Purpose |
|--------|--------|
| `analyze_particles.py` | Segment + size particles on one image; optional annotated figure |
| `run_all_with_correct_scale.py` | Batch run using config scales; then combine |
| `combine_results.py` | Merge all `results_*_particles.csv` in results/ into one table + summary plot |
| `make_annotated_figure.py` | Draw image with size labels (and optional histogram panel) from CSV |
