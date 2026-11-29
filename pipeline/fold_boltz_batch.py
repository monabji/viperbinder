#!/usr/bin/env python3
"""Batch variant of fold_boltz.py: one Boltz process for many designs.

Boltz reloads its checkpoint for every input file, which dominates the runtime
for small complexes. Running a directory of YAMLs in one process loads the
checkpoint once. Outputs land under

  runs/<date>/boltz_batch_out/boltz_results_boltz_batch/predictions/<id>/

This script keeps the same metrics and resume behaviour as fold_boltz.py.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from fold_boltz import (  # noqa: E402
    BOLTZ,
    ROOT,
    RUN,
    TARGETS,
    interface_metrics,
    target_sequence,
    write_yaml,
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--sampling-steps", type=int, default=50)
    ap.add_argument("--recycling-steps", type=int, default=2)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=7200)
    args = ap.parse_args()

    designs = json.loads((RUN / "designs" / "designs.json").read_text())
    if args.only:
        wanted = set(args.only.split(","))
        designs = [d for d in designs if d["design_id"] in wanted]
    metrics_path = RUN / "complexes" / "metrics.json"
    metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
    todo = [d for d in designs if metrics.get(d["design_id"], {}).get("status") != "ok"]
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        print("all designs already folded")
        return 0

    batch = RUN / "boltz_batch"
    batch.mkdir(parents=True, exist_ok=True)
    for d in todo:
        write_yaml(batch / f'{d["design_id"]}.yaml', target_sequence(TARGETS[d["target_id"]]), d["sequence"])
    out_root = RUN / "boltz_batch_out"
    out_root.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(BOLTZ), "predict", str(batch),
        "--out_dir", str(out_root),
        "--accelerator", "gpu",
        "--devices", "1",
        "--sampling_steps", str(args.sampling_steps),
        "--recycling_steps", str(args.recycling_steps),
        "--diffusion_samples", "1",
        "--output_format", "pdb",
        "--no_kernels",
        "--seed", str(args.seed),
        "--write_full_pae",
        "--override",
    ]
    print(f"folding {len(todo)} designs in one process", flush=True)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        print("boltz batch timed out")
        return 1
    if proc.returncode != 0:
        print(proc.stdout[-3000:])
        print(proc.stderr[-3000:])
        return 1

    base = out_root / "boltz_results_boltz_batch" / "predictions"
    complexes = RUN / "complexes"
    complexes.mkdir(exist_ok=True)
    ok = 0
    for d in todo:
        did = d["design_id"]
        pdir = base / did
        pdb = pdir / f"{did}_model_0.pdb"
        conf = pdir / f"confidence_{did}_model_0.json"
        pae = pdir / f"pae_{did}_model_0.npz"
        if not pdb.exists():
            metrics[did] = {"status": "missing_output", "design_id": did, "target_id": d["target_id"]}
            print(f"  {did}: no output")
            continue
        conf_data = json.loads(conf.read_text()) if conf.exists() else {}
        try:
            m = interface_metrics(pdb, pae)
        except Exception as exc:
            metrics[did] = {"status": "parse_error", "design_id": did, "error": str(exc)}
            print(f"  {did}: parse error {exc}")
            continue
        dest = complexes / f"{did}.pdb"
        shutil.copyfile(pdb, dest)
        m.update(
            {
                "status": "ok",
                "design_id": did,
                "target_id": d["target_id"],
                "scaffold": d["scaffold"],
                "pose_id": d["pose_id"],
                "sequence": d["sequence"],
                "ptm": round(float(conf_data.get("ptm", 0.0)), 4),
                "iptm": round(float(conf_data.get("iptm", 0.0)), 4),
                "confidence_score": round(float(conf_data.get("confidence_score", 0.0)), 4),
                "complex_plddt": round(float(conf_data.get("complex_plddt", 0.0)), 2),
                "pair_chains_iptm": conf_data.get("pair_chains_iptm"),
                "complex_path": str(dest.relative_to(ROOT)),
                "model": "boltz-2",
            }
        )
        metrics[did] = m
        ok += 1
        print(f'  {did} plddt={m["plddt"]:.1f} iptm={m["iptm"]:.2f} area={m["interface_area"]:.0f}', flush=True)
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n")
    print(f"\n{ok}/{len(todo)} folded; {sum(1 for v in metrics.values() if v.get('status')=='ok')} total")
    return 0 if ok == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
