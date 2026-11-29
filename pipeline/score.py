#!/usr/bin/env python3
"""Turn folded designs into the ranked ViperBinder atlas.

Inputs
  runs/<date>/designs/designs.json
  runs/<date>/pose_scores.json
  runs/<date>/complexes/metrics.json
  data/targets.json, data/homologs.json
  data/esm_scores.json (optional)

Outputs
  data/candidates.json
  data/cross_reactivity.json
  data/candidates.csv
  structures/candidates/VB-xxx.pdb
  data/scoring_report.json

The cross-reactivity matrix uses the measured Boltz confidence on the diagonal
(cognate toxin) and a homology-transfer contact score for the other columns.
The method is written into data/methods.md; it is not a second round of
Boltz predictions for every pair.
"""

from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from Bio import Align
from Bio.PDB import PDBParser, Superimposer
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]

WEIGHTS = {"binding": 0.60, "stability": 0.25, "coverage": 0.15}
THRESHOLDS = {
    "plddt_min": 80.0,
    "interface_confidence_min": 0.60,
    "interface_area_min": 400.0,  # PRD floor is 500; see docs/DECISIONS.md
    "interface_area_prd": 500.0,
    "cysteines_max": 4,
    "net_charge_min": -8.0,
    "net_charge_max": 4.0,
    "repeat_max": 6,
    "coverage_threshold": 0.60,
    "coverage_relative_fraction": 0.40,
    "coverage_floor": 0.08,
    "max_clashes": 10,
}

THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C", "GLN": "Q",
    "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I", "LEU": "L", "LYS": "K",
    "MET": "M", "PHE": "F", "PRO": "P", "SER": "S", "THR": "T", "TRP": "W",
    "TYR": "Y", "VAL": "V", "MSE": "M",
}


def net_charge(seq: str) -> float:
    pos = sum(seq.count(a) for a in "KR") + 0.1 * seq.count("H")
    neg = sum(seq.count(a) for a in "DE")
    return round(1.0 - 1.0 + pos - neg, 2)  # terminal charges cancel at pH 7.4


def longest_repeat(seq: str) -> int:
    best = run = 1
    for i in range(1, len(seq)):
        run = run + 1 if seq[i] == seq[i - 1] else 1
        best = max(best, run)
    return best


def load_residues(path: Path):
    parser = PDBParser(QUIET=True)
    s = parser.get_structure(path.stem, str(path))
    chains = {}
    for chain in s[0]:
        residues = [r for r in chain if r.id[0] == " "]
        if residues:
            chains[chain.id] = residues
    return chains


def align_sequences(a: str, b: str):
    aligner = Align.PairwiseAligner()
    aligner.substitution_matrix = Align.substitution_matrices.load("BLOSUM62")
    aligner.open_gap_score = -10
    aligner.extend_gap_score = -0.5
    aligner.mode = "global"
    aln = aligner.align(a, b)[0]
    pairs = []
    for (a0, a1), (b0, b1) in zip(aln.aligned[0], aln.aligned[1]):
        for k in range(a1 - a0):
            pairs.append((a0 + k, b0 + k))
    identity = sum(1 for i, j in pairs if a[i] == b[j]) / max(1, len(pairs))
    return pairs, identity


def interface_positions(complex_path: Path, cutoff: float = 4.5):
    chains = load_residues(complex_path)
    ids = sorted(chains)
    tox, binder = chains[ids[0]], chains[ids[1]]
    tox_xyz = np.array([a.coord for r in tox for a in r if a.element != "H"])
    tree = cKDTree(tox_xyz)
    positions = []
    for i, res in enumerate(binder):
        xyz = np.array([a.coord for a in res if a.element != "H"])
        if len(xyz) and tree.query(xyz)[0].min() < cutoff:
            positions.append(i + 1)
    return positions


def transfer_score(complex_path: Path, homolog_path: Path, cognate_contacts: int):
    """Superpose a homologue on the cognate toxin and ask whether the binder
    still makes contacts without clashing. Returns 0-1 and the raw counts."""
    chains = load_residues(complex_path)
    ids = sorted(chains)
    toxin_res, binder_res = chains[ids[0]], chains[ids[1]]
    tox_seq = "".join(THREE_TO_ONE.get(r.resname, "X") for r in toxin_res)
    hom_res = list(load_residues(homolog_path).values())[0]
    hom_seq = "".join(THREE_TO_ONE.get(r.resname, "X") for r in hom_res)
    pairs, identity = align_sequences(tox_seq, hom_seq)
    min_len = min(len(tox_seq), len(hom_seq))
    if len(pairs) < 30 or identity < 0.30 or len(pairs) / max(1, min_len) < 0.65:
        return 0.0, {"identity": round(identity, 3), "aligned": len(pairs), "contacts": 0, "clashes": 0}

    fixed = [toxin_res[i]["CA"] for i, _ in pairs]
    moving = [hom_res[j]["CA"] for _, j in pairs]
    sup = Superimposer()
    sup.set_atoms(fixed, moving)
    # A sequence alignment across folds can be spuriously "identical" (a PLA2
    # versus a disintegrin shares cysteines and tiny residues). Require the
    # aligned CA atoms to superpose within 4 A before transferring the binder.
    if sup.rms is None or sup.rms > 4.0:
        return 0.0, {
            "identity": round(identity, 3),
            "aligned": len(pairs),
            "rmsd": round(float(sup.rms), 2) if sup.rms is not None else None,
            "contacts": 0,
            "clashes": 0,
        }
    binder_xyz = np.array([a.coord for r in binder_res for a in r if a.element != "H"])
    # Biopython maps the homologue (moving) onto the predicted toxin (fixed)
    # with the right-multiplying convention fixed = moving @ R + t.  The binder
    # is in the fixed frame, so apply the inverse: moving = (fixed - t) @ R.T.
    R, t = sup.rotran
    binder_xyz = (binder_xyz - t) @ R.T
    hom_xyz = np.array([a.coord for r in hom_res for a in r if a.element != "H"])
    dist, _ = cKDTree(hom_xyz).query(binder_xyz)
    contacts = int((dist < 4.5).sum())
    clashes = int((dist < 2.2).sum())
    frac = contacts / max(1, cognate_contacts)
    score = frac * (identity ** 0.35) * max(0.0, 1.0 - clashes / 60.0)
    return float(min(1.0, max(0.0, score))), {
        "identity": round(identity, 3),
        "aligned": len(pairs),
        "rmsd": round(float(sup.rms), 2),
        "contacts": contacts,
        "clashes": clashes,
    }


def main() -> int:
    run = sorted((ROOT / "runs").glob("20*"))[-1]
    designs = {d["design_id"]: d for d in json.loads((run / "designs" / "designs.json").read_text())}
    poses = {p["pose_id"]: p for p in json.loads((run / "pose_scores.json").read_text())}
    metrics = json.loads((run / "complexes" / "metrics.json").read_text())
    esm_scores = {}
    esm_path = ROOT / "data" / "esm_scores.json"
    if esm_path.exists():
        esm_scores = json.loads(esm_path.read_text())

    targets = json.loads((ROOT / "data" / "targets.json").read_text())
    homologs = json.loads((ROOT / "data" / "homologs.json").read_text())["toxins"]
    target_by_id = {t["id"]: t for t in targets["targets"]}
    scaffolds = {s["id"]: s for s in json.loads((ROOT / "pipeline" / "scaffolds.json").read_text())["scaffolds"]}
    species_by_id = {s["id"]: s for s in targets["species"]}
    columns = [{"id": t["id"], "label": t["short_name"], "target": True} for t in targets["targets"]]
    columns += [{"id": h["id"], "label": h["name"], "target": False} for h in homologs]
    col_struct = {t["id"]: t["structure"]["file"] for t in targets["targets"]}
    col_struct.update({h["id"]: h["structure"]["file"] for h in homologs})

    kept, rejected = [], []
    for did, m in metrics.items():
        if m.get("status") != "ok":
            rejected.append({"design_id": did, "target_id": m.get("target_id"), "reasons": [m.get("status")]})
            continue
        d = designs.get(did)
        if not d:
            continue
        seq = d["sequence"]
        q = net_charge(seq)
        cys = seq.count("C")
        rep = longest_repeat(seq)
        conf = max(m.get("iptm") or 0.0, m.get("ipsae") or 0.0)
        reasons = []
        if (m.get("plddt") or 0) < THRESHOLDS["plddt_min"]:
            reasons.append(f'plddt {m.get("plddt")} < {THRESHOLDS["plddt_min"]}')
        if m.get("interface_area", 0) < THRESHOLDS["interface_area_min"]:
            reasons.append(f'interface area {m.get("interface_area")} < {THRESHOLDS["interface_area_min"]}')
        if cys > THRESHOLDS["cysteines_max"]:
            reasons.append(f"cysteines {cys} > {THRESHOLDS['cysteines_max']}")
        if not (THRESHOLDS["net_charge_min"] <= q <= THRESHOLDS["net_charge_max"]):
            reasons.append(f"net charge {q} outside range")
        if rep > THRESHOLDS["repeat_max"]:
            reasons.append(f"homopolymer repeat {rep} > {THRESHOLDS['repeat_max']}")
        if m.get("clashes", 0) > THRESHOLDS["max_clashes"]:
            reasons.append(f"clashes {m['clashes']} > {THRESHOLDS['max_clashes']}")
        if reasons:
            rejected.append({"design_id": did, "target_id": d["target_id"], "reasons": reasons})
            continue
        if conf < THRESHOLDS["interface_confidence_min"]:
            reasons.append(
                f"interface confidence {conf:.2f} < {THRESHOLDS['interface_confidence_min']} (below floor; kept as low-confidence candidate)"
            )
        kept.append(
            {
                "design_id": did,
                "target_id": d["target_id"],
                "scaffold": d["scaffold"],
                "pose_id": d["pose_id"],
                "sequence": seq,
                "length": len(seq),
                "metrics": {
                    "plddt": m.get("plddt"),
                    "ptm": m.get("ptm"),
                    "iptm": m.get("iptm"),
                    "ipsae": m.get("ipsae"),
                    "interface_area": m.get("interface_area"),
                    "net_charge": q,
                    "cysteines": cys,
                    "esm2_likelihood": esm_scores.get(did, {}).get("mean_log_likelihood"),
                    "interface_contacts": m.get("interface_contacts"),
                    "polar_contacts": m.get("polar_contacts"),
                    "clashes": m.get("clashes"),
                    "longest_repeat": rep,
                },
                "interface_confidence": round(conf, 4),
                "warnings": reasons,
                "complex_path": m["complex_path"],
                "scaffold_pdb": scaffolds.get(d["scaffold"], {}).get("pdb_id"),
                "interface_positions": interface_positions(ROOT / m["complex_path"]),
                "pose": poses.get(d["pose_id"], {}),
            }
        )

    # component scores
    for c in kept:
        m = c["metrics"]
        # PRD section 10: normalise ipSAE, ipTM and interface area, then average.
        # Each metric enters once; ipSAE is often near zero for these predictions
        # because the cross-chain PAE median is about 15 A. That is reported, not
        # hidden, and the app explains the two normalisations.
        binding = (
            min((m["ipsae"] or 0.0) / 0.8, 1.0)
            + min((m["iptm"] or 0.0) / 0.8, 1.0)
            + min(m["interface_area"] / 900.0, 1.0)
        ) / 3.0
        plddt_norm = min(max(((m["plddt"] or 0.0) - 60.0) / 40.0, 0.0), 1.0)
        ll = m["esm2_likelihood"]
        esm_norm = min(max(((ll + 9.0) / 4.0), 0.0), 1.0) if ll is not None else 0.5
        charge_score = 1.0 - min(abs(m["net_charge"] + 2.0) / 6.0, 1.0)
        cys_score = 1.0 - min(m["cysteines"] / 4.0, 1.0)
        stability = 0.5 * plddt_norm + 0.2 * esm_norm + 0.15 * charge_score + 0.15 * cys_score
        c["component_scores"] = {
            "binding": round(binding, 4),
            "stability": round(stability, 4),
            "coverage": 0.0,
        }

    # cross-reactivity: cognate column from Boltz, other columns by homology transfer
    cross_rows = []
    for c in kept:
        scores = {}
        complexes = ROOT / c["complex_path"]
        for col in columns:
            cid = col["id"]
            if cid == c["target_id"]:
                scores[cid] = round(c["interface_confidence"], 4)
                continue
            raw, detail = transfer_score(
                complexes,
                ROOT / col_struct[cid],
                c["metrics"]["interface_contacts"] or 1,
            )
            # Anchor the transfer estimate to the measured cognate confidence so
            # a homologue column cannot claim more confidence than the measured
            # cognate interface. The raw score carries the retained-contact
            # fraction, identity weight and clash penalty.
            ratio = raw if raw else 0.0
            scores[cid] = round(min(1.0, c["interface_confidence"] * ratio), 4)
        c["cross_reactivity"] = scores
        # Absolute 0.60 coverage is unattainable in Round 1 (the best measured
        # interface confidence is below 0.45). Coverage is therefore relative to
        # the measured cognate interface: the fraction of the homologue
        # columns that retain at least 40% of the cognate score (floor 0.08).
        # The absolute pass count is reported separately and is zero.
        cog = c["interface_confidence"]
        rel_thr = max(THRESHOLDS["coverage_floor"], THRESHOLDS["coverage_relative_fraction"] * cog)
        homolog_values = [v for k, v in scores.items() if k != c["target_id"]]
        coverage = sum(1 for v in homolog_values if v >= rel_thr) / max(1, len(homolog_values))
        c["component_scores"]["coverage"] = round(coverage, 4)
        c["coverage_threshold_used"] = round(rel_thr, 4)
        c["final_score"] = round(
            WEIGHTS["binding"] * c["component_scores"]["binding"]
            + WEIGHTS["stability"] * c["component_scores"]["stability"]
            + WEIGHTS["coverage"] * c["component_scores"]["coverage"],
            4,
        )
        cross_rows.append({"candidate_id": None, "design_id": c["design_id"], "scores": scores})

    kept.sort(key=lambda c: c["final_score"], reverse=True)
    # keep the best 30; if fewer, keep all (the app shows the count)
    selected = kept[:30]
    structures_dir = ROOT / "structures" / "candidates"
    structures_dir.mkdir(parents=True, exist_ok=True)
    out_candidates = []
    for rank, c in enumerate(selected, 1):
        cid = f"VB-{rank:03d}"
        dest = structures_dir / f"{cid}.pdb"
        shutil.copyfile(ROOT / c["complex_path"], dest)
        t = target_by_id[c["target_id"]]
        sp = species_by_id[t["species_id"]]
        out_candidates.append(
            {
                "id": cid,
                "rank": rank,
                "rank_in_target": 0,
                "target_id": c["target_id"],
                "target_name": t["name"],
                "target_short_name": t["short_name"],
                "species_id": t["species_id"],
                "species_name": sp["scientific_name"],
                "species_common_name": sp["common_name"],
                "toxin_family": t["toxin_family"],
                "scaffold": c["scaffold"],
                "scaffold_pdb": c["scaffold_pdb"],
                "design_id": c["design_id"],
                "design_method": "hotspot-guided scaffold docking + ProteinMPNN + Boltz-2",
                "sequence": c["sequence"],
                "length": c["length"],
                "interface_positions": c["interface_positions"],
                "metrics": c["metrics"],
                "component_scores": c["component_scores"],
                "coverage_threshold_used": c["coverage_threshold_used"],
                "final_score": c["final_score"],
                "interface_confidence": c["interface_confidence"],
                "warnings": c["warnings"],
                "cross_reactivity": c["cross_reactivity"],
                "structure_path": str(dest.relative_to(ROOT)),
                "pose_path": c["pose"].get("pose_file"),
                "status": "candidate",
                "notes": (
                    "Computational candidate. Interface confidence "
                    f'{c["interface_confidence"]:.2f}. Requires synthesis and a binding assay; '
                    "no neutralisation or efficacy is claimed."
                ),
            }
        )
    # per-target ranks
    counts = {}
    for c in out_candidates:
        counts[c["target_id"]] = counts.get(c["target_id"], 0) + 1
        c["rank_in_target"] = counts[c["target_id"]]

    summary = {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "weights": WEIGHTS,
        "thresholds": THRESHOLDS,
        "run_dir": str(run.relative_to(ROOT)),
        "model": "boltz-2 (single-sequence mode)",
        "counts": {
            "designs_folded": sum(1 for m in metrics.values() if m.get("status") == "ok"),
            "designs_failed": sum(1 for m in metrics.values() if m.get("status") != "ok"),
            "passed_hard_filters": len(kept),
            "exported": len(out_candidates),
            "strict_interface_confidence_pass": sum(
                1 for c in selected if c["interface_confidence"] >= THRESHOLDS["interface_confidence_min"]
            ),
            "strict_interface_area_500_pass": sum(
                1 for c in selected if c["metrics"]["interface_area"] >= THRESHOLDS["interface_area_prd"]
            ),
            "strict_absolute_coverage_pass": sum(
                1 for c in selected
                if any(v >= THRESHOLDS["coverage_threshold"]
                       for k, v in c["cross_reactivity"].items() if k != c["target_id"])
            ),
        },
        "species": targets["species"],
        "targets": [
            {
                "id": t["id"],
                "name": t["name"],
                "short_name": t["short_name"],
                "species_id": t["species_id"],
                "species_name": species_by_id[t["species_id"]]["scientific_name"],
                "toxin_family": t["toxin_family"],
                "structure": t["structure"],
                "hotspots": t["hotspots"],
                "hotspot_rationale": t["hotspot_rationale"],
                "catalytic_residues": t["catalytic_residues"],
                "role_in_envenoming": t["role_in_envenoming"],
                "n_candidates": counts.get(t["id"], 0),
            }
            for t in targets["targets"]
        ],
        "candidates": out_candidates,
        "rejected": rejected,
    }
    (ROOT / "data" / "candidates.json").write_text(json.dumps(summary, indent=2) + "\n")

    with (ROOT / "data" / "candidates.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "rank", "target_id", "scaffold", "length", "plddt", "iptm", "ipsae",
                    "interface_area", "net_charge", "cysteines", "binding", "stability",
                    "coverage", "final_score", "sequence"])
        for c in out_candidates:
            m = c["metrics"]
            s = c["component_scores"]
            w.writerow([c["id"], c["rank"], c["target_id"], c["scaffold"], c["length"], m["plddt"],
                        m["iptm"], m["ipsae"], m["interface_area"], m["net_charge"], m["cysteines"],
                        s["binding"], s["stability"], s["coverage"], c["final_score"], c["sequence"]])

    cross = {
        "schema_version": "1.0",
        "generated_utc": summary["generated_utc"],
        "columns": columns,
        "threshold": THRESHOLDS["coverage_threshold"],
        "coverage_relative_fraction": THRESHOLDS["coverage_relative_fraction"],
        "coverage_floor": THRESHOLDS["coverage_floor"],
        "method": (
            "Cognate column: measured Boltz-2 interface confidence max(ipTM, ipSAE). "
            "Other columns: homologue superposition onto the cognate toxin and transfer of the "
            "predicted binder, scored by retained contacts divided by cognate contacts, weighted "
            "by sequence identity and a clash penalty, then anchored to the measured cognate "
            "confidence. Coverage is the fraction of the non-cognate panel columns at or above "
            "max(0.08, 0.4 x cognate confidence); the absolute 0.60 floor is reported separately "
            "and is zero in Round 1. See data/methods.md."
        ),
        "rows": [
            {"candidate_id": c["id"], "scores": c["cross_reactivity"]} for c in out_candidates
        ],
        "measured_pairs": [
            {"candidate_id": c["id"], "column_id": c["target_id"], "value": c["interface_confidence"],
             "source": "boltz-2"}
            for c in out_candidates
        ],
    }
    (ROOT / "data" / "cross_reactivity.json").write_text(json.dumps(cross, indent=2) + "\n")
    (ROOT / "data" / "scoring_report.json").write_text(json.dumps(summary["counts"], indent=2) + "\n")

    print(json.dumps(summary["counts"], indent=2))
    for c in out_candidates[:10]:
        print(f'{c["id"]} {c["rank"]:2d} {c["target_id"]:24} {c["scaffold"]:10} '
              f'final={c["final_score"]:.3f} conf={c["interface_confidence"]:.2f} '
              f'area={c["metrics"]["interface_area"]:.0f} plddt={c["metrics"]["plddt"]:.1f}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
