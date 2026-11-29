#!/usr/bin/env python3
"""Hotspot-guided rigid-body docking of stable scaffold domains to toxin targets.

This is the Round 1 design step that replaces a GPU diffusion run. It is a
deterministic, CPU-only, structure-based search:

  1. The hotspot residues define a patch on the toxin surface and an outward
     normal (PCA of the hotspot CA coordinates, oriented away from the toxin
     centroid).
  2. Each scaffold is rotated through a fixed quasi-uniform set of rotations
     (scipy Rotation.random, seeded) and translated along the normal so that
     its closest atom sits 4 A above the hotspot centroid.
  3. Every placement is scored on hotspot coverage, contact count, a clash
     penalty and a burial proxy.
  4. The best placements are refined with a real Shrake-Rupley interface area
     and a packing score, then written as two-chain PDBs for ProteinMPNN.

The output is a set of binder backbones in the target frame, not a claim of
experimental binding. See data/methods.md for the limits.

Usage:
    python pipeline/dock.py [--rotations 3000] [--targets daboia_pla2,...]
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
from Bio.PDB import PDBParser, ShrakeRupley
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
STRUCT = ROOT / "structures"
SCAFFOLDS = json.loads((ROOT / "pipeline" / "scaffolds.json").read_text())["scaffolds"]
TARGETS = json.loads((ROOT / "data" / "targets.json").read_text())["targets"]
RUN = ROOT / "runs" / date.today().isoformat()
POSES = RUN / "poses"

CONTACT_CUT = 4.5
CLASH_CUT = 2.6
GAP = 4.0


def heavy_atoms(residues):
    return [a for r in residues for a in r if a.element != "H"]


def load_residues(path: Path):
    parser = PDBParser(QUIET=True)
    structure = parser.get_structure(path.stem, str(path))
    return [r for r in structure[0].get_residues() if r.id[0] == " "]


def hotspot_frame(target):
    residues = load_residues(ROOT / target["structure"]["file"])
    by_num = {r.id[1]: r for r in residues}
    hs = [by_num[h["resseq"]] for h in target["hotspots"]]
    ca = np.array([r["CA"].coord for r in hs])
    centroid = ca.mean(axis=0)
    protein_centroid = np.array([r["CA"].coord for r in residues]).mean(axis=0)
    centered = ca - centroid
    _, _, vh = np.linalg.svd(centered, full_matrices=False)
    normal = vh[-1]
    if np.dot(normal, centroid - protein_centroid) < 0:
        normal = -normal
    normal = normal / np.linalg.norm(normal)
    tmp = np.array([0.0, 0.0, 1.0])
    if abs(np.dot(tmp, normal)) > 0.9:
        tmp = np.array([1.0, 0.0, 0.0])
    t1 = np.cross(normal, tmp)
    t1 /= np.linalg.norm(t1)
    t2 = np.cross(normal, t1)
    return residues, hs, centroid, normal, t1, t2


def scaffold_coords(scaffold):
    parser = PDBParser(QUIET=True)
    structure = parser.get_structure(
        scaffold["id"], str(ROOT / "structures" / "scaffolds" / f'{scaffold["id"]}.pdb')
    )
    residues = [r for r in structure[0].get_residues() if r.id[0] == " "]
    atoms = heavy_atoms(residues)
    xyz = np.array([a.coord for a in atoms], dtype=np.float64)
    centroid = xyz.mean(axis=0)
    return residues, atoms, xyz - centroid, structure


def score_pose(scaffold_xyz, tree_all, tree_hs, hs_sets, center):
    moved = scaffold_xyz + center
    n_clash = int(tree_all.query_ball_point(moved, CLASH_CUT, return_length=True).sum())
    hs_hits = tree_hs.query_ball_point(moved, CONTACT_CUT)
    contacts = sum(len(c) for c in hs_hits)
    if contacts == 0:
        return None
    covered = sum(1 for idxs in hs_sets if any(len(hs_hits[j]) > 0 for j in idxs))
    near = int(tree_all.query_ball_point(moved, 7.0, return_length=True).sum())
    coverage = covered / len(hs_sets)
    score = 0.55 * coverage + 0.25 * min(contacts / 50.0, 1.0) + 0.20 * min(near / 120.0, 1.0)
    score -= 0.02 * n_clash
    if n_clash > 8:
        score -= 0.5
    return score, n_clash, contacts, covered, center


def refine_pose(rotated, center, tree_all, tree_hs, hs_sets, rng, rounds=3, trials=40):
    """Local rigid-body hill climb: small rotations and translations that
    increase hotspot contacts without introducing clashes."""
    best = score_pose(rotated, tree_all, tree_hs, hs_sets, center)
    if best is None:
        return rotated, center, None
    best_rot, best_center = rotated, center
    for _ in range(rounds):
        for _ in range(trials):
            axis = rng.normal(size=3)
            axis /= np.linalg.norm(axis)
            angle = np.deg2rad(rng.uniform(-6.0, 6.0))
            R = Rotation.from_rotvec(axis * angle)
            trial_rot = R.apply(rotated)
            trial_center = center + rng.normal(scale=1.2, size=3)
            trial = score_pose(trial_rot, tree_all, tree_hs, hs_sets, trial_center)
            if trial is None:
                continue
            # prefer contacts, then coverage, with a hard clash penalty
            key = trial[2] + 20.0 * (trial[3] / len(hs_sets)) - 8.0 * trial[1]
            best_key = best[2] + 20.0 * (best[3] / len(hs_sets)) - 8.0 * best[1]
            if key > best_key and trial[1] <= 8:
                best, best_rot, best_center = trial, trial_rot, trial_center
    return best_rot, best_center, best


def atom_line(serial, atom, res, chain_id, xyz):
    return (
        f"ATOM  {serial:5d} {atom.get_name():<4} {res.resname:>3} {chain_id}"
        f"{res.id[1]:4d}    {xyz[0]:8.3f}{xyz[1]:8.3f}{xyz[2]:8.3f}"
        f"  1.00  0.00          {atom.element:>2}"
    )


def write_complex_fast(path: Path, binder_residues, binder_index, binder_xyz, target_residues):
    lines = []
    serial = 1
    for chain_id, residues in (("A", target_residues), ("B", binder_residues)):
        for res in residues:
            for atom in res:
                if atom.element == "H":
                    continue
                xyz = binder_xyz[binder_index[id(atom)]] if chain_id == "B" else atom.coord
                lines.append(atom_line(serial, atom, res, chain_id, xyz))
                serial += 1
    path.write_text("\n".join(lines) + "\nEND\n")


def interface_area(binder_residues, binder_index, binder_xyz, target_residues, tmp: Path):
    complex_path = tmp / "complex.pdb"
    write_complex_fast(complex_path, binder_residues, binder_index, binder_xyz, target_residues)
    lines = complex_path.read_text().splitlines()
    (tmp / "a.pdb").write_text("\n".join(l for l in lines if l.startswith("ATOM") and l[21] == "A") + "\nEND\n")
    (tmp / "b.pdb").write_text("\n".join(l for l in lines if l.startswith("ATOM") and l[21] == "B") + "\nEND\n")
    sr = ShrakeRupley()
    parser = PDBParser(QUIET=True)
    sasa = {}
    for name, path in (("c", complex_path), ("a", tmp / "a.pdb"), ("b", tmp / "b.pdb")):
        s = parser.get_structure(name, str(path))
        sr.compute(s, level="S")
        sasa[name] = sum(atom.sasa for atom in s.get_atoms())
    return max(0.0, (sasa["a"] + sasa["b"] - sasa["c"]) / 2.0)


def packing_score(binder_xyz, tree_all, cutoff=4.5):
    counts = tree_all.query_ball_point(binder_xyz, cutoff, return_length=True)
    n = np.asarray(counts)
    if n.size == 0:
        return 0.0
    return float((n >= 3).sum() / n.size)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rotations", type=int, default=3000)
    ap.add_argument("--targets", default="")
    ap.add_argument("--top-per-target", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--min-coverage", type=int, default=2)
    ap.add_argument("--max-clashes", type=int, default=8)
    ap.add_argument("--merge", action="store_true", help="keep existing pose_scores.json records for other targets")
    args = ap.parse_args()

    wanted = set(args.targets.split(",")) if args.targets else None
    POSES.mkdir(parents=True, exist_ok=True)
    tmp = RUN / "_tmp"
    tmp.mkdir(exist_ok=True)
    existing_scores = []
    if args.merge and (RUN / "pose_scores.json").exists():
        existing_scores = json.loads((RUN / "pose_scores.json").read_text())
    run_scores = []

    scaffold_cache = {}
    for sc in SCAFFOLDS:
        sres, satoms, sxyz, sstructure = scaffold_coords(sc)
        idx = {id(a): i for i, a in enumerate(satoms)}
        ShrakeRupley().compute(sstructure, level="A")
        scaffold_cache[sc["id"]] = (sres, satoms, sxyz, idx, sstructure)

    for target in TARGETS:
        if wanted and target["id"] not in wanted:
            continue
        residues, hs, H, N, t1, t2 = hotspot_frame(target)
        target_atoms = heavy_atoms(residues)
        target_xyz = np.array([a.coord for a in target_atoms])
        tree_all = cKDTree(target_xyz)
        hs_atoms = heavy_atoms(hs)
        hs_xyz = np.array([a.coord for a in hs_atoms])
        tree_hs = cKDTree(hs_xyz)
        hs_sets = [
            [i for i, a in enumerate(hs_atoms) if a.get_parent().id[1] == h.id[1]] for h in hs
        ]
        print(f"\n{target['id']}: {len(residues)} aa, {len(target_atoms)} heavy atoms, "
              f"{len(hs)} hotspots", flush=True)

        candidates = []
        hs_ca = [(h["CA"].coord, h) for h in hs]
        for scaffold in SCAFFOLDS:
            sres, satoms, sxyz, idx, sstructure = scaffold_cache[scaffold["id"]]
            scentroid = sxyz.mean(axis=0)
            surface = []
            for i, atom in enumerate(satoms):
                if atom.sasa < 8.0:
                    continue
                vec = sxyz[i] - scentroid
                nv = np.linalg.norm(vec)
                if nv < 1e-6:
                    continue
                surface.append((i, vec / nv))
            # local surface-triangle pairs: cheap and interface-facing
            pairs = []
            for ai in range(len(surface)):
                ia, na = surface[ai]
                for bi in range(ai + 1, len(surface)):
                    ib, nb = surface[bi]
                    d = float(np.linalg.norm(sxyz[ia] - sxyz[ib]))
                    if 6.0 <= d <= 22.0 and float(np.dot(na, nb)) > 0.3:
                        pairs.append((ia, na, ib, d))
            print(f"  {scaffold['id']:10} surface atoms {len(surface):3d} pairs {len(pairs):5d}", flush=True)
            rng_scaffold = np.random.default_rng(args.seed + sum(map(ord, scaffold["id"])))
            for hi in range(len(hs_ca)):
                for hj in range(hi + 1, len(hs_ca)):
                    ci, ri = hs_ca[hi]
                    cj, rj = hs_ca[hj]
                    dij = float(np.linalg.norm(cj - ci))
                    if not (6.0 <= dij <= 24.0):
                        continue
                    # target frame: x along the hotspot pair, z opposite the patch normal
                    xt = cj - ci
                    xt = xt - np.dot(xt, N) * N
                    if np.linalg.norm(xt) < 1e-6:
                        continue
                    xt = xt / np.linalg.norm(xt)
                    zt = -N
                    yt = np.cross(zt, xt)
                    Ft = np.column_stack([xt, yt, zt])
                    matched = [p for p in pairs if abs(p[3] - dij) <= 1.8]
                    if not matched:
                        continue
                    if len(matched) > 150:
                        matched = [matched[i] for i in rng_scaffold.choice(len(matched), 150, replace=False)]
                    for ia, na, ib, ds in matched:
                        xs = sxyz[ib] - sxyz[ia]
                        xs = xs - np.dot(xs, na) * na
                        if np.linalg.norm(xs) < 1e-6:
                            continue
                        xs = xs / np.linalg.norm(xs)
                        zs = na
                        ys = np.cross(zs, xs)
                        Fs = np.column_stack([xs, ys, zs])
                        R = Ft @ Fs.T
                        base = sxyz @ R.T
                        pos0 = base[ia]
                        for spin_deg in range(0, 360, 30):
                            spin = Rotation.from_rotvec(N * np.deg2rad(spin_deg))
                            rotated = spin.apply(base - pos0) + pos0
                            for gap in (3.4, 4.4, 5.4):
                                center = ci + N * gap - pos0
                                trial = score_pose(rotated, tree_all, tree_hs, hs_sets, center)
                                if trial is None:
                                    continue
                                score, n_clash, contacts, covered, c = trial
                                if n_clash > args.max_clashes or covered < args.min_coverage:
                                    continue
                                candidates.append(
                                    {
                                        "scaffold": scaffold["id"],
                                        "score": float(score),
                                        "clashes": int(n_clash),
                                        "contacts": int(contacts),
                                        "hotspot_coverage": covered / len(hs_sets),
                                        "center": c.tolist(),
                                        "binder_xyz": (rotated + c).tolist(),
                                    }
                                )
            print(f"  {scaffold['id']:10} kept {len(candidates)}", flush=True)

        candidates.sort(key=lambda c: c["score"], reverse=True)
        chosen, per_scaf = [], {}
        for c in candidates:
            if per_scaf.get(c["scaffold"], 0) >= 4:
                continue
            chosen.append(c)
            per_scaf[c["scaffold"]] = per_scaf.get(c["scaffold"], 0) + 1
            if len(chosen) >= 30:
                break

        refined = []
        rng_refine = np.random.default_rng(args.seed + 7)
        for c in chosen:
            sres, satoms, _, idx, _ = scaffold_cache[c["scaffold"]]
            xyz = np.array(c["binder_xyz"])
            center_guess = xyz.mean(axis=0)
            pose_rot, pose_center, best = refine_pose(
                xyz - center_guess, center_guess, tree_all, tree_hs, hs_sets, rng_refine
            )
            if best is not None:
                xyz = pose_rot + pose_center
                c = dict(c)
                c.update(
                    {
                        "score": float(best[0]),
                        "clashes": int(best[1]),
                        "contacts": int(best[2]),
                        "hotspot_coverage": best[3] / len(hs_sets),
                        "binder_xyz": xyz.tolist(),
                    }
                )
            area = interface_area(sres, idx, xyz, residues, tmp)
            pack = packing_score(xyz, tree_all)
            composite = (
                0.20 * c["hotspot_coverage"]
                + 0.45 * min(area / 900.0, 1.0)
                + 0.20 * min(c["contacts"] / 50.0, 1.0)
                + 0.15 * pack
                - 0.05 * c["clashes"]
            )
            c2 = dict(c)
            c2.update({"interface_area": round(float(area), 1), "packing": round(float(pack), 3),
                       "composite": round(float(composite), 4)})
            refined.append(c2)
        refined.sort(key=lambda c: c["composite"], reverse=True)

        for rank, c in enumerate(refined[: args.top_per_target]):
            sres, satoms, _, idx, _ = scaffold_cache[c["scaffold"]]
            xyz = np.array(c["binder_xyz"])
            pose_id = f'{target["id"]}__{c["scaffold"]}__{rank:02d}'
            path = POSES / f"{pose_id}.pdb"
            write_complex_fast(path, sres, idx, xyz, residues)
            sc = next(s for s in SCAFFOLDS if s["id"] == c["scaffold"])
            run_scores.append(
                {
                    "pose_id": pose_id,
                    "target_id": target["id"],
                    "scaffold": c["scaffold"],
                    "scaffold_pdb": sc["pdb_id"],
                    "rank_in_target": rank,
                    "geometric_score": round(c["score"], 4),
                    "composite": c["composite"],
                    "interface_area": c["interface_area"],
                    "packing": c["packing"],
                    "hotspot_coverage": c["hotspot_coverage"],
                    "contacts": c["contacts"],
                    "clashes": c["clashes"],
                    "pose_file": str(path.relative_to(ROOT)),
                    "seed": args.seed,
                    "rotations": args.rotations,
                }
            )
            print(f'  pose {rank:02d} {c["scaffold"]:10} area={c["interface_area"]:6.1f} '
                  f'pack={c["packing"]:.2f} cov={c["hotspot_coverage"]:.2f}', flush=True)

    if args.merge:
        processed = {t["id"] for t in TARGETS if not wanted or t["id"] in wanted}
        all_scores = [r for r in existing_scores if r["target_id"] not in processed] + run_scores
    else:
        all_scores = run_scores
    (RUN / "pose_scores.json").write_text(json.dumps(all_scores, indent=2) + "\n")
    print(f"\nwrote {len(all_scores)} poses to {POSES}")
    print(f"wrote {RUN / 'pose_scores.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
