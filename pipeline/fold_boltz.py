#!/usr/bin/env python3
"""Fold designed binder-toxin complexes with Boltz-2 and extract metrics.

For every design in runs/<date>/designs/designs.json this script writes a
Boltz YAML (chain A = toxin, chain B = designed binder), runs Boltz-2 on the
GPU, and records:

  * binder pLDDT (mean B-factor of chain B in the predicted complex)
  * pTM and ipTM from the Boltz confidence summary
  * an ipSAE-style PAE interface score (documented in data/methods.md)
  * interface area, heavy-atom contacts and polar contacts from the predicted
    complex
  * the predicted complex PDB

Outputs
  runs/<date>/complexes/<design_id>/<design_id>_model_0.pdb
  runs/<date>/complexes/metrics.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
from Bio.PDB import PDBParser, ShrakeRupley
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs" / date.today().isoformat()
BOLTZ = ROOT / ".venv-boltz" / "bin" / "boltz"
TARGETS = {
    t["id"]: t for t in json.loads((ROOT / "data" / "targets.json").read_text())["targets"]
}


def target_sequence(target: dict) -> str:
    qc = json.loads((ROOT / "data" / "target_qc.json").read_text())
    for rec in qc["targets"]:
        if rec["id"] == target["id"]:
            return rec["sequence"]
    raise KeyError(target["id"])


def write_yaml(path: Path, toxin_seq: str, binder_seq: str) -> None:
    path.write_text(
        "version: 1\n"
        "sequences:\n"
        "  - protein:\n"
        "      id: A\n"
        f"      sequence: {toxin_seq}\n"
        "      msa: empty\n"
        "  - protein:\n"
        "      id: B\n"
        f"      sequence: {binder_seq}\n"
        "      msa: empty\n"
    )


def ipsae_style(pae: np.ndarray, la: int, lb: int, cutoff: float = 15.0) -> float:
    d0 = max(1.0, 1.24 * (min(la, lb) - 15) ** (1 / 3) - 1.8)
    block = pae[:la, la : la + lb]
    weights = 1.0 / (1.0 + (block / d0) ** 2)
    return float(max(weights.max(axis=1).mean(), weights.max(axis=0).mean()))


def parse_structure(path: Path):
    parser = PDBParser(QUIET=True)
    structure = parser.get_structure(path.stem, str(path))
    model = structure[0]
    chains = {}
    for chain in model:
        residues = [r for r in chain if r.id[0] == " "]
        if residues:
            chains[chain.id] = residues
    return chains


def interface_metrics(pdb_path: Path, pae_path: Path | None):
    chains = parse_structure(pdb_path)
    ids = sorted(chains)
    if len(ids) < 2:
        raise ValueError(f"{pdb_path}: expected two chains, found {ids}")
    a, b = ids[0], ids[1]
    res_a, res_b = chains[a], chains[b]
    atoms_a = [x for r in res_a for x in r if x.element != "H"]
    atoms_b = [x for r in res_b for x in r if x.element != "H"]
    xyz_a = np.array([x.coord for x in atoms_a])
    xyz_b = np.array([x.coord for x in atoms_b])
    tree_a = cKDTree(xyz_a)
    dist, _ = tree_a.query(xyz_b)
    contacts = int((dist < 4.5).sum())
    clashes = int((dist < 2.2).sum())

    # SASA on the predicted complex and on each chain alone
    sr = ShrakeRupley()
    parser = PDBParser(QUIET=True)

    def sasa(path, selector=None):
        s = parser.get_structure(path.stem + str(selector), str(path))
        if selector:
            model = s[0]
            for c in list(model):
                if c.id != selector:
                    model.detach_child(c.id)
        sr.compute(s, level="S")
        return sum(atom.sasa for atom in s.get_atoms())

    total_c = sasa(pdb_path)
    total_a = sasa(pdb_path, a)
    total_b = sasa(pdb_path, b)
    iface_area = max(0.0, (total_a + total_b - total_c) / 2.0)

    # polar contacts: N/O pairs within 3.6 A
    polar_a = np.array([x.coord for x in atoms_a if x.element in ("N", "O")])
    polar_b = np.array([x.coord for x in atoms_b if x.element in ("N", "O")])
    polar = 0
    if len(polar_a) and len(polar_b):
        d, _ = cKDTree(polar_a).query(polar_b)
        polar = int((d < 3.6).sum())

    plddt_binder = float(np.mean([x.get_bfactor() for x in atoms_b]))
    plddt_complex = float(np.mean([x.get_bfactor() for x in atoms_a + atoms_b]))

    ipsae = None
    if pae_path is not None and pae_path.exists():
        with np.load(pae_path) as npz:
            pae = npz["pae"]
        if pae.ndim == 3:
            pae = pae[0]
        ipsae = ipsae_style(pae, len(res_a), len(res_b))

    return {
        "plddt": round(plddt_binder, 2),
        "plddt_complex": round(plddt_complex, 2),
        "interface_area": round(float(iface_area), 1),
        "interface_contacts": contacts,
        "clashes": clashes,
        "polar_contacts": polar,
        "ipsae": round(ipsae, 4) if ipsae is not None else None,
        "n_residues_toxin": len(res_a),
        "n_residues_binder": len(res_b),
    }


def find_outputs(out_root: Path, design_id: str):
    base = out_root / f"boltz_results_{design_id}" / "predictions" / design_id
    pdb = base / f"{design_id}_model_0.pdb"
    cif = base / f"{design_id}_model_0.cif"
    conf = base / f"confidence_{design_id}_model_0.json"
    pae = base / f"pae_{design_id}_model_0.npz"
    return (pdb if pdb.exists() else cif), conf, pae


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--sampling-steps", type=int, default=50)
    ap.add_argument("--recycling-steps", type=int, default=1)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    designs = json.loads((RUN / "designs" / "designs.json").read_text())
    if args.only:
        wanted = set(args.only.split(","))
        designs = [d for d in designs if d["design_id"] in wanted]
    if args.limit:
        designs = designs[: args.limit]

    inputs = RUN / "boltz_inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    out_root = RUN / "boltz_out"
    out_root.mkdir(parents=True, exist_ok=True)
    complexes = RUN / "complexes"
    complexes.mkdir(parents=True, exist_ok=True)

    metrics_path = complexes / "metrics.json"
    metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}

    for i, d in enumerate(designs, 1):
        did = d["design_id"]
        if did in metrics and metrics[did].get("status") == "ok":
            print(f"[{i}/{len(designs)}] {did} cached")
            continue
        target = TARGETS[d["target_id"]]
        yaml = inputs / f"{did}.yaml"
        write_yaml(yaml, target_sequence(target), d["sequence"])
        cmd = [
            str(BOLTZ), "predict", str(yaml),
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
        ]
        print(f"[{i}/{len(designs)}] {did} start {d['target_id']} {d['scaffold']}", flush=True)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
        except subprocess.TimeoutExpired:
            metrics[did] = {"status": "timeout", "design_id": did}
            metrics_path.write_text(json.dumps(metrics, indent=2) + "\n")
            print(f"  timeout after {args.timeout}s")
            continue
        if proc.returncode != 0:
            metrics[did] = {"status": "error", "design_id": did, "stderr": proc.stderr[-3000:]}
            metrics_path.write_text(json.dumps(metrics, indent=2) + "\n")
            print(f"  FAILED rc={proc.returncode}: {proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else ''}")
            continue
        pdb, conf, pae = find_outputs(out_root, did)
        if not pdb.exists():
            metrics[did] = {"status": "missing_output", "design_id": did}
            metrics_path.write_text(json.dumps(metrics, indent=2) + "\n")
            print("  no predicted structure")
            continue
        conf_data = json.loads(conf.read_text()) if conf.exists() else {}
        try:
            m = interface_metrics(pdb, pae)
        except Exception as exc:
            metrics[did] = {"status": "parse_error", "design_id": did, "error": str(exc)}
            metrics_path.write_text(json.dumps(metrics, indent=2) + "\n")
            print(f"  parse error: {exc}")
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
        metrics_path.write_text(json.dumps(metrics, indent=2) + "\n")
        print(
            f"  ok plddt={m['plddt']:.1f} ptm={m['ptm']:.2f} iptm={m['iptm']:.2f} "
            f"ipsae={m['ipsae']} area={m['interface_area']:.0f} contacts={m['interface_contacts']}",
            flush=True,
        )

    ok = sum(1 for m in metrics.values() if m.get("status") == "ok")
    print(f"\n{ok}/{len(designs)} designs folded successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())
