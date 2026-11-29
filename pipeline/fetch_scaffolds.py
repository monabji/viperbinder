#!/usr/bin/env python3
"""Fetch and clean the binder scaffolds listed in pipeline/scaffolds.json.

Each scaffold is stored as a single protein chain with no waters, ligands or
hydrogens: structures/scaffolds/<id>.pdb. The scaffold files are inputs to the
rigid-body docking step and are never modified afterwards.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "structures" / "scaffolds"
SPEC = ROOT / "pipeline" / "scaffolds.json"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        },
    )
    with urllib.request.urlopen(req, timeout=120) as fh:
        return fh.read()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for sc in json.loads(SPEC.read_text())["scaffolds"]:
        pdb_id = sc["pdb_id"].lower()
        raw = fetch(f"https://files.rcsb.org/download/{pdb_id}.pdb").decode()
        chain = sc["chain"]
        lines, residues, model = [], [], 1
        for line in raw.splitlines():
            rec = line[:6].strip()
            if rec == "MODEL":
                model = int(line[10:14])
                continue
            if rec == "ENDMDL":
                break
            if model != 1 or rec != "ATOM":
                continue
            if line[21] != chain:
                continue
            if line[16] not in (" ", "A"):
                continue
            lines.append(line)
            n = int(line[22:26])
            if not residues or residues[-1] != n:
                residues.append(n)
        body = "\n".join(lines) + "\nEND\n"
        path = OUT / f'{sc["id"]}.pdb'
        path.write_text(body)
        manifest.append(
            {
                "id": sc["id"],
                "pdb_id": sc["pdb_id"],
                "chain": chain,
                "file": str(path.relative_to(ROOT)),
                "n_residues": len(residues),
                "sha256": hashlib.sha256(body.encode()).hexdigest(),
                "downloaded_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )
        print(f'{sc["id"]:12} {sc["pdb_id"]} chain {chain} {len(residues):4} aa -> {path.relative_to(ROOT)}')
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
