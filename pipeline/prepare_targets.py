#!/usr/bin/env python3
"""Validate the target structures and hotspot sets, then render one image each.

Checks (Phase 1 acceptance):
  * the file parses and contains exactly one protein chain;
  * every hotspot residue exists, has the declared name and is a real residue;
  * the hotspot set has 3-8 residues and spans a compact patch (<= 32 A CA-CA);
  * waters and non-protein hetero atoms are absent;
  * the structure is not a low-confidence model unless flagged as AlphaFold.

Writes:
  data/target_qc.json        machine-readable QC report
  data/targets.md            human-readable hotspot notes
  structures/images/*.svg    CA-trace portrait with hotspots marked
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from Bio.PDB import PDBParser, ShrakeRupley

ROOT = Path(__file__).resolve().parents[1]
STRUCT = ROOT / "structures"
IMAGES = STRUCT / "images"

THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C", "GLN": "Q",
    "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I", "LEU": "L", "LYS": "K",
    "MET": "M", "PHE": "F", "PRO": "P", "SER": "S", "THR": "T", "TRP": "W",
    "TYR": "Y", "VAL": "V", "MSE": "M",
}


def load_targets():
    targets = json.loads((ROOT / "data" / "targets.json").read_text())["targets"]
    homologs = json.loads((ROOT / "data" / "homologs.json").read_text())["toxins"]
    return targets, homologs


def qc_structure(path: Path, record: dict, require_hotspots: bool = True) -> dict:
    parser = PDBParser(QUIET=True)
    structure = parser.get_structure(record["id"], str(path))
    model = structure[0]
    chains = [c for c in model if any(r.id[0] == " " for r in c)]
    chain = chains[0]
    residues = [r for r in chain if r.id[0] == " "]
    hetero = sorted({r.resname for r in model.get_residues() if r.id[0] != " "})
    sr = ShrakeRupley()
    sr.compute(structure, level="R")
    by_num = {r.id[1]: r for r in residues}

    hotspot_report = []
    hotspots = record.get("hotspots", [])
    for hs in hotspots:
        n = hs["resseq"]
        ok = n in by_num
        residue = by_num.get(n)
        match = bool(ok and residue.resname == hs["resname"])
        hotspot_report.append(
            {
                "resseq": n,
                "expected": hs["resname"],
                "found": residue.resname if ok else None,
                "name_matches": match,
                "sasa_a2": round(float(residue.sasa), 1) if ok else None,
                "role": hs.get("role"),
            }
        )

    cas = np.array([r["CA"].coord for r in residues])
    center = cas.mean(axis=0)
    hs_cas = np.array([by_num[h["resseq"]]["CA"].coord for h in hotspots if h["resseq"] in by_num])
    patch_span = None
    if len(hs_cas) >= 2:
        patch_span = float(
            max(np.linalg.norm(a - b) for i, a in enumerate(hs_cas) for b in hs_cas[i + 1 :])
        )
    bfactors = [a.get_bfactor() for r in residues for a in r]
    mean_b = float(np.mean(bfactors)) if bfactors else None

    seq = "".join(THREE_TO_ONE.get(r.resname, "X") for r in residues)
    missing = []
    prev = None
    for r in residues:
        n = r.id[1]
        if prev is not None and n > prev + 1:
            missing.append([prev + 1, n - 1])
        prev = n

    source = record.get("structure", {}).get("source", "")
    checks = {
        "single_chain": len(chains) == 1,
        "no_waters": "HOH" not in hetero,
        "no_ligands": hetero == [],
        "confidence_ok": (
            source.lower() != "alphafold"
            or record.get("structure", {}).get("mean_plddt", 0) >= 80
        ),
    }
    if require_hotspots:
        checks.update(
            {
                "hotspots_present": all(h["name_matches"] for h in hotspot_report),
                "hotspot_count_3_to_8": 3 <= len(hotspots) <= 8,
                "compact_patch": patch_span is not None and patch_span <= 32.0,
            }
        )

    return {
        "id": record["id"],
        "file": str(path.relative_to(ROOT)),
        "source": source,
        "method": record.get("structure", {}).get("method"),
        "n_residues": len(residues),
        "residue_range": [residues[0].id[1], residues[-1].id[1]],
        "sequence": seq,
        "sequence_length": len(seq),
        "hetero": hetero,
        "missing_residue_runs": missing,
        "mean_bfactor": round(mean_b, 2) if mean_b is not None else None,
        "hotspots": hotspot_report,
        "hotspot_patch_span_a": round(patch_span, 1) if patch_span else None,
        "centroid": [round(float(x), 2) for x in center],
        "checks": checks,
        "pass": all(checks.values()),
    }


def render(record: dict, qc: dict, out: Path) -> None:
    parser = PDBParser(QUIET=True)
    structure = parser.get_structure(record["id"], str(ROOT / qc["file"]))
    residues = [r for r in structure[0].get_residues() if r.id[0] == " "]
    cas = np.array([r["CA"].coord for r in residues])
    hs = {h["resseq"] for h in qc["hotspots"]}

    # project onto the plane of largest spread so the patch is visible
    centered = cas - cas.mean(axis=0)
    _, _, vh = np.linalg.svd(centered, full_matrices=False)
    proj = centered @ vh[:2].T

    fig, ax = plt.subplots(figsize=(4.2, 4.2), dpi=220)
    ax.plot(proj[:, 0], proj[:, 1], color="#6C8A5A", lw=1.6, alpha=0.75, zorder=1)
    ax.scatter(proj[:, 0], proj[:, 1], s=10, color="#101A16", alpha=0.45, zorder=2)
    mask = np.array([r.id[1] in hs for r in residues])
    ax.scatter(proj[mask, 0], proj[mask, 1], s=46, color="#B5452A", edgecolor="#F1EADF",
               linewidth=0.8, zorder=3)
    for r in residues:
        if r.id[1] in hs:
            p = proj[residues.index(r)]
            ax.annotate(f"{THREE_TO_ONE.get(r.resname, 'X')}{r.id[1]}", p, fontsize=5.6,
                        color="#101A16", xytext=(3, 3), textcoords="offset points")
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor("#F1EADF")
    fig.tight_layout(pad=0.1)
    fig.savefig(out, facecolor="#F1EADF", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    targets, homologs = load_targets()
    IMAGES.mkdir(parents=True, exist_ok=True)
    report = {"targets": [], "homologs": []}
    for record in targets:
        qc = qc_structure(ROOT / record["structure"]["file"], record)
        render(record, qc, IMAGES / f"{record['id']}.svg")
        report["targets"].append(qc)
        print(
            f'{qc["id"]:24} {qc["n_residues"]:4} aa  hotspots={len(qc["hotspots"])} '
            f'span={qc["hotspot_patch_span_a"]}  pass={qc["pass"]}  {qc["checks"]}'
        )
    for record in homologs:
        qc = qc_structure(ROOT / record["structure"]["file"], record, require_hotspots=False)
        report["homologs"].append(qc)
        print(f'{qc["id"]:24} {qc["n_residues"]:4} aa  homolog pass={qc["pass"]}')

    (ROOT / "data" / "target_qc.json").write_text(json.dumps(report, indent=2) + "\n")

    lines = ["# Target and hotspot notes", ""]
    lines.append(
        "Generated by `pipeline/prepare_targets.py`. Residue numbers are PDB/model numbering. "
        "Solvent accessibility is Shrake-Rupley on the single chain, in A^2."
    )
    lines.append("")
    for qc, record in zip(report["targets"], targets):
        st = record["structure"]
        lines += [
            f"## {record['name']} (`{record['id']}`)",
            "",
            f"- Species: {record['species_id'].replace('_', ' ')}",
            f"- Family: {record['toxin_family']}",
            f"- Structure: {st['method']}"
            + (f", {st.get('resolution_a')} A" if st.get("resolution_a") else "")
            + f" ({st['source']}"
            + (f" {st.get('pdb_id')}" if st.get("pdb_id") else "")
            + (f" {st.get('afdb_id')}" if st.get("afdb_id") else "")
            + ")",
            f"- Chain and construct: {st['construct']}",
            f"- Residues in file: {qc['n_residues']}",
        ]
        if qc["mean_bfactor"] is not None:
            label = "mean pLDDT" if st["source"].lower() == "alphafold" else "mean B-factor"
            lines.append(f"- {label}: {qc['mean_bfactor']}")
        lines.append(
            "- Hotspots: "
            + ", ".join(
                f"{h['found']}{h['resseq']} ({h['role'].lower()}, SASA {h['sasa_a2']} A^2)"
                for h in qc["hotspots"]
            )
        )
        lines.append(f"- Patch span (max CA-CA): {qc['hotspot_patch_span_a']} A")
        lines.append("")
        lines.append(record["hotspot_rationale"])
        lines.append("")
    (ROOT / "data" / "targets.md").write_text("\n".join(lines))

    failed = [q for q in report["targets"] + report["homologs"] if not q["pass"]]
    print(f"\n{len(report['targets'])} targets, {len(report['homologs'])} homologs, failures={len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
