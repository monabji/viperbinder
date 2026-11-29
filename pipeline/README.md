# Pipeline

Everything in this folder runs offline on the build machine. The AWS deployment
serves the exported JSON and structures; it does not run design or folding.

## Environment

| Item | Value |
|---|---|
| Machine | 32-core Linux workstation, 30 GB RAM |
| GPU | NVIDIA GeForce RTX 5070 Laptop, 8 GB VRAM (Blackwell, sm_120) |
| Python | 3.11.17 in `.venv` (design/scoring) and `.venv-boltz` (Boltz) |
| PyTorch | 2.11.0 + cu128 |
| CUDA driver | 615.78, CUDA 13.4 UMD |
| Boltz | 2.2.1, model `boltz2`, single-sequence mode (`msa: empty`) |
| ProteinMPNN | v_48_020 weights, commit `8907e6671bfbfc92303b5f79c4b5e6ce47cdef57` |
| AlphaFold DB | model v6 |
| Biopython / SciPy / NumPy | 1.84 / 1.13.1 / 1.26.4 |
| Seeds | docking 20261129; ProteinMPNN 37 + pose index; Boltz 1 |

`fair-esm` (ESMFold 3B) was installed and tested but **does not fit in 8 GB of
VRAM**; loading the model raises `torch.OutOfMemoryError`. Boltz-2 was used for
complex prediction instead. This is recorded in `docs/DECISIONS.md`.

The AlphaFold DB endpoint rejects unknown user agents; `fetch_structures.py`
sends a browser user agent deliberately.

## Commands

```bash
# 0. install (once)
python3.11 -m venv .venv
.venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cu128
.venv/bin/pip install -r pipeline/requirements.txt
python3.11 -m venv .venv-boltz
.venv-boltz/bin/pip install torch --index-url https://download.pytorch.org/whl/cu128
.venv-boltz/bin/pip install boltz
git clone https://github.com/dauparas/ProteinMPNN.git tools/ProteinMPNN

# 1. structures and QC
python pipeline/fetch_structures.py
python pipeline/fetch_scaffolds.py
python pipeline/prepare_targets.py

# 2. design
python pipeline/dock.py --top-per-target 12
python pipeline/design_mpnn.py --per-target 10 --poses-per-target 8 --seqs-per-pose 4

# 3. fold and score
python pipeline/fold_boltz.py --sampling-steps 50 --recycling-steps 2
python pipeline/esm_likelihood.py
python pipeline/score.py
python pipeline/validate.py

# 4. serve locally
uvicorn api.app:app --reload --port 8000
python -m http.server 8080   # from the repository root, then open /web/
```

## What each script does

| Script | Output |
|---|---|
| `fetch_structures.py` | `structures/<target>.pdb`, `structures/fetch_manifest.json` (URL, SHA-256, access date) |
| `fetch_scaffolds.py` | `structures/scaffolds/*.pdb`, manifest |
| `prepare_targets.py` | `data/target_qc.json`, `data/targets.md`, `structures/images/*.svg` |
| `dock.py` | `runs/<date>/poses/*.pdb`, `runs/<date>/pose_scores.json` |
| `design_mpnn.py` | `runs/<date>/designs/*`, `designs.json`, `sequences.fa` |
| `fold_boltz.py` | `runs/<date>/complexes/*.pdb`, `metrics.json` |
| `esm_likelihood.py` | `data/esm_scores.json` |
| `score.py` | `data/candidates.json`, `data/cross_reactivity.json`, `data/candidates.csv` |
| `validate.py` | `data/validation.md`, non-zero exit on failure |

## Reproducibility

- Docking is deterministic given `--seed` (SciPy `Rotation.random` and the pair
  matcher use seeded generators). The random triplet/pair subsampling is seeded
  per scaffold from the run seed.
- ProteinMPNN is seeded per pose.
- Boltz-2 is seeded and run with `--no_kernels` for deterministic GPU behaviour.
- Input structures are pinned by SHA-256 in `structures/fetch_manifest.json` and
  `structures/scaffolds/manifest.json`.
- The exact output of this run is committed under `runs/2026-11-29/`, so a
  reviewer can compare a rerun without re-downloading weights.

## Hardware note

Boltz-2 at 50 sampling steps and 2 recycling steps folds a ~200-residue complex
in about 16–25 s on the 8 GB RTX 5070 Laptop, in single-sequence mode. The 30
suggestion-step run is faster but slightly less confident; both were tested and
the 50-step setting is what the exported atlas uses.

## Known limits

- The design step is scaffold docking, not RFdiffusion. See `docs/DECISIONS.md`.
- Boltz runs with an explicit empty MSA (`msa: empty`). This is the
  single-sequence mode; a full MSA would change the confidence values.
- The cross-reactivity matrix is not 30 × 8 independent folding runs. It is one
  measured column per candidate plus a homology-transfer estimate for the rest;
  the method and its limits are in `data/methods.md`.
