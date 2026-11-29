#!/usr/bin/env python3
"""Recompute ipSAE from saved Boltz PAE matrices without re-running Boltz.

The first fold pass used a simpler PAE interface score. This script applies the
published ipSAE formula (pipeline/ipsae.py) to every saved PAE file and updates
runs/<date>/complexes/metrics.json in place. score.py must be re-run afterwards.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from Bio.PDB import PDBParser

from ipsae import ipsae

ROOT = Path(__file__).resolve().parents[1]
RUN = sorted((ROOT / "runs").glob("20*"))[-1]


def chain_lengths(pdb: Path):
    parser = PDBParser(QUIET=True)
    s = parser.get_structure("x", str(pdb))
    chains = []
    for chain in s[0]:
        residues = [r for r in chain if r.id[0] == " "]
        if residues:
            chains.append(len(residues))
    return chains


def find_pae(did: str):
    candidates = [
        RUN / "boltz_batch_out" / "boltz_results_boltz_batch" / "predictions" / did / f"pae_{did}_model_0.npz",
        RUN / "boltz_out" / f"boltz_results_{did}" / "predictions" / did / f"pae_{did}_model_0.npz",
    ]
    for c in candidates:
        if c.exists():
            return c
    matches = list(RUN.glob(f"**/predictions/{did}/pae_{did}_model_0.npz"))
    return matches[0] if matches else None


def main() -> int:
    path = RUN / "complexes" / "metrics.json"
    metrics = json.loads(path.read_text())
    updated = 0
    for did, m in metrics.items():
        if m.get("status") != "ok":
            continue
        pae_path = find_pae(did)
        pdb = ROOT / m["complex_path"]
        if pae_path is None or not pdb.exists():
            print(f"  {did}: missing PAE or complex")
            continue
        with np.load(pae_path) as npz:
            pae = npz["pae"]
        lengths = chain_lengths(pdb)
        if len(lengths) != 2:
            print(f"  {did}: {len(lengths)} chains")
            continue
        value = ipsae(pae, lengths[0], lengths[1])
        old = m.get("ipsae")
        m["ipsae"] = round(float(value), 4)
        m["ipsae_method"] = "Dunbrack 2025, cutoff 10 A, max directional"
        updated += 1
        if did in ("D001", "D008", "D010"):
            print(f"  {did}: {old} -> {m['ipsae']:.3f}")
    path.write_text(json.dumps(metrics, indent=2) + "\n")
    print(f"updated {updated} records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
