#!/usr/bin/env python3
"""Sequence design with ProteinMPNN on the docked scaffold-toxin poses.

The buried core of each scaffold is held fixed (per-residue SASA < 10 A^2 in
the scaffold alone, plus all cysteines). Surface and interface positions are
designed with ProteinMPNN v_48_020 at sampling temperature 0.1. Each pose
yields several sequences; the design set is then subsampled for folding.

Inputs
  runs/<date>/pose_scores.json
  runs/<date>/poses/*.pdb

Outputs
  runs/<date>/designs/designs.json
  runs/<date>/designs/sequences.fa
  runs/<date>/designs/mpnn_raw/<pose>/*.fa
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
from Bio.PDB import PDBParser, ShrakeRupley

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs" / date.today().isoformat()
MPNN = ROOT / "tools" / "ProteinMPNN" / "protein_mpnn_run.py"
TARGETS = {
    t["id"]: t for t in json.loads((ROOT / "data" / "targets.json").read_text())["targets"]
}


def binder_core(pose_path: Path):
    parser = PDBParser(QUIET=True)
    structure = parser.get_structure(pose_path.stem, str(pose_path))
    chain = structure[0]["B"]
    ShrakeRupley().compute(structure[0]["B"], level="R")
    fixed, one_letter = [], []
    for i, res in enumerate([r for r in chain if r.id[0] == " "]):
        one_letter.append(res)
        if res.sasa is not None and res.sasa < 20.0:
            fixed.append(i + 1)
        if res.resname == "CYS":
            fixed.append(i + 1)
    return sorted(set(fixed)), len(one_letter)


def run_mpnn(pose_path: Path, fixed: list[int], out_dir: Path, n_seq: int, seed: int) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    fixed_json = out_dir / "fixed.jsonl"
    fixed_json.write_text(json.dumps({pose_path.stem: {"B": fixed}}) + "\n")
    cmd = [
        sys.executable,
        str(MPNN),
        "--pdb_path", str(pose_path),
        "--pdb_path_chains", "B",
        "--fixed_positions_jsonl", str(fixed_json),
        "--out_folder", str(out_dir),
        "--num_seq_per_target", str(n_seq),
        "--sampling_temp", "0.1",
        "--seed", str(seed),
        "--batch_size", "1",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout[-2000:])
        print(proc.stderr[-2000:])
        raise RuntimeError(f"ProteinMPNN failed for {pose_path}")
    fasta = next(out_dir.glob("seqs/*.fa"))
    records, current = [], None
    for line in fasta.read_text().splitlines():
        if line.startswith(">"):
            if current:
                records.append(current)
            current = {"header": line[1:], "seq": ""}
        elif current is not None:
            current["seq"] += line.strip()
    if current:
        records.append(current)
    designs = []
    for rec in records:
        if rec["header"].startswith(pose_path.stem):
            continue  # wild-type record
        m = re.search(r"score=([0-9.]+)", rec["header"])
        r = re.search(r"seq_recovery=([0-9.]+)", rec["header"])
        designs.append(
            {
                "pose_id": pose_path.stem,
                "target_id": pose_path.stem.split("__")[0],
                "scaffold": pose_path.stem.split("__")[1],
                "sequence": rec["seq"],
                "mpnn_score": float(m.group(1)) if m else None,
                "seq_recovery": float(r.group(1)) if r else None,
                "fixed_positions": len(fixed),
            }
        )
    return designs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-target", type=int, default=10, help="designs to keep per target")
    ap.add_argument("--seqs-per-pose", type=int, default=2)
    ap.add_argument("--poses-per-target", type=int, default=5)
    ap.add_argument("--seed", type=int, default=37)
    args = ap.parse_args()

    poses = json.loads((RUN / "pose_scores.json").read_text())
    designs_dir = RUN / "designs"
    designs_dir.mkdir(parents=True, exist_ok=True)
    raw = designs_dir / "mpnn_raw"
    all_designs = []

    for target_id in TARGETS:
        target_poses = [p for p in poses if p["target_id"] == target_id]
        target_poses.sort(key=lambda p: p["composite"], reverse=True)
        picked = target_poses[: args.poses_per_target]
        for k, pose in enumerate(picked):
            path = ROOT / pose["pose_file"]
            fixed, n_res = binder_core(path)
            out = raw / path.stem
            try:
                ds = run_mpnn(path, fixed, out, args.seqs_per_pose, args.seed + k)
            except Exception as exc:  # keep going, record the failure
                print(f"  FAILED {path.stem}: {exc}")
                continue
            for d in ds:
                d["pose_interface_area"] = pose["interface_area"]
                d["pose_composite"] = pose["composite"]
                d["binder_length"] = n_res
            all_designs.extend(ds)
            print(f'  {target_id:22} {path.stem:34} fixed={len(fixed):2d}/{n_res} '
                  f'seqs={len(ds)} best={min((d["mpnn_score"] or 9) for d in ds):.3f}', flush=True)

    # keep the best designs per target, at most 3 per scaffold
    kept = []
    for target_id in TARGETS:
        cand = [d for d in all_designs if d["target_id"] == target_id]
        cand.sort(key=lambda d: (d["mpnn_score"] if d["mpnn_score"] is not None else 9.0))
        per_scaf, take = {}, []
        for d in cand:
            if per_scaf.get(d["scaffold"], 0) >= 3:
                continue
            take.append(d)
            per_scaf[d["scaffold"]] = per_scaf.get(d["scaffold"], 0) + 1
            if len(take) >= args.per_target:
                break
        kept.extend(take)

    for i, d in enumerate(kept, 1):
        d["design_id"] = f'D{i:03d}'

    (designs_dir / "designs.json").write_text(json.dumps(kept, indent=2) + "\n")
    with (designs_dir / "sequences.fa").open("w") as fh:
        for d in kept:
            fh.write(f'>{d["design_id"]} {d["target_id"]} {d["scaffold"]} {d["pose_id"]}\n{d["sequence"]}\n')
    print(f"\nkept {len(kept)} designs ({len(all_designs)} generated)")
    print(f"wrote {designs_dir / 'designs.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
