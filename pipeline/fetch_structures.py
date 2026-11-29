#!/usr/bin/env python3
"""Fetch and clean the toxin structures used by ViperBinder.

Sources
-------
* Experimental structures from RCSB PDB (https://www.rcsb.org).
* Predicted structures from the AlphaFold Protein Structure Database
  (https://alphafold.ebi.ac.uk) for species with no experimental structure.

The script keeps only the selected protein chain, drops waters, ligands and
hydrogens, renumbers nothing, and records a SHA-256 for every output file.
Run from the repository root:

    python pipeline/fetch_structures.py

Outputs
-------
structures/<target_id>.pdb      cleaned single-chain PDB
structures/fetch_manifest.json  source, access date, hash, residue range
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STRUCT = ROOT / "structures"
TARGETS = ROOT / "data" / "targets.json"

THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C", "GLN": "Q",
    "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I", "LEU": "L", "LYS": "K",
    "MET": "M", "PHE": "F", "PRO": "P", "SER": "S", "THR": "T", "TRP": "W",
    "TYR": "Y", "VAL": "V", "MSE": "M", "SEC": "U", "PYL": "O",
}


def fetch(url: str) -> bytes:
    # AlphaFold DB (Google Cloud Storage) rejects unknown user agents.
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as fh:
        return fh.read()


def download_target(t: dict) -> dict:
    tid = t["id"]
    st = t["structure"]
    out = STRUCT / f"{tid}.pdb"
    if st["source"].lower() == "rcsb":
        pdb_id = st["pdb_id"].lower()
        url = f"https://files.rcsb.org/download/{pdb_id}.pdb"
        try:
            raw = fetch(url).decode()
        except Exception:
            url = f"https://files.rcsb.org/download/{pdb_id}.cif"
            raw = fetch(url).decode()
            raise SystemExit(
                f"{pdb_id}: only mmCIF available; use a PDB-format entry or add mmCIF parsing"
            )
    elif st["source"].lower() == "alphafold":
        acc = st.get("uniprot") or t["uniprot"]
        ver = st.get("afdb_version", 6)
        url = f"https://alphafold.ebi.ac.uk/files/AF-{acc}-F1-model_v{ver}.pdb"
        raw = fetch(url).decode()
    else:
        raise SystemExit(f"unknown structure source {st['source']}")

    chain = st["chain"]
    keep = tuple(st.get("residue_range", [0, 999999]))
    lines, seen, model = [], [], 1
    for line in raw.splitlines():
        rec = line[:6].strip()
        if rec == "MODEL":
            model = int(line[10:14])
            continue
        if rec == "ENDMDL":
            break  # first model only (NMR ensembles)
        if rec not in ("ATOM", "HETATM"):
            continue
        if model != 1:
            continue
        if rec == "HETATM" and line[17:20].strip() not in ("MSE",):
            continue
        if line[21] != chain:
            continue
        resseq = int(line[22:26])
        if not (keep[0] <= resseq <= keep[1]):
            continue
        if line[17:20].strip() == "MSE":
            line = "ATOM  " + line[6:17] + "MET" + line[20:]
        lines.append(line)
        seen.append((resseq, line[17:20].strip()))

    if not lines:
        raise SystemExit(f"{tid}: no atoms selected for chain {chain}")

    residues = []
    for resseq, resname in seen:
        if not residues or residues[-1][0] != resseq:
            residues.append((resseq, resname))
    seq = "".join(THREE_TO_ONE.get(r[1], "X") for r in residues)
    body = "\n".join(lines) + "\nEND\n"
    out.write_text(body)
    digest = hashlib.sha256(body.encode()).hexdigest()

    return {
        "target_id": tid,
        "structure_file": str(out.relative_to(ROOT)),
        "source": st["source"],
        "pdb_id": st.get("pdb_id"),
        "uniprot": st.get("uniprot") or t.get("uniprot"),
        "chain": chain,
        "residue_range": st.get("residue_range"),
        "n_residues": len(residues),
        "residue_numbering": [residues[0][0], residues[-1][0]],
        "sequence": seq,
        "sha256": digest,
        "downloaded_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "url": url,
    }


def main() -> int:
    targets = json.loads(TARGETS.read_text())
    homologs_path = ROOT / "data" / "homologs.json"
    records = list(targets["targets"])
    if homologs_path.exists():
        records += json.loads(homologs_path.read_text())["toxins"]
    STRUCT.mkdir(exist_ok=True)
    manifest = []
    for t in records:
        meta = download_target(t)
        manifest.append(meta)
        print(
            f'{meta["target_id"]:22} {meta["source"]:10} {meta["pdb_id"] or meta["uniprot"]:8} '
            f'{meta["n_residues"]:4} aa  {meta["residue_numbering"]}'
        )
    (STRUCT / "fetch_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"wrote {STRUCT / 'fetch_manifest.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
