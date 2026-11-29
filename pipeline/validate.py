#!/usr/bin/env python3
"""Validate the exported atlas against data/schema.md and the phase checks.

Exit code 0 only if every check passes. Writes data/validation.md.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))


def main() -> int:
    targets = json.loads((ROOT / "data" / "targets.json").read_text())
    homologs = json.loads((ROOT / "data" / "homologs.json").read_text())
    qc = json.loads((ROOT / "data" / "target_qc.json").read_text())
    data = json.loads((ROOT / "data" / "candidates.json").read_text())
    matrix = json.loads((ROOT / "data" / "cross_reactivity.json").read_text())

    check("five targets", len(targets["targets"]) == 5, f'{len(targets["targets"])} targets')
    check("three species", len(targets["species"]) == 3, f'{len(targets["species"])} species')
    check("six to ten homologues", 6 <= len(homologs["toxins"]) <= 10,
          f'{len(homologs["toxins"])} homologues')
    check("matrix columns = targets + homologues",
          len(matrix["columns"]) == len(targets["targets"]) + len(homologs["toxins"]),
          f'{len(matrix["columns"])} columns')

    species_ids = {s["id"] for s in targets["species"]}
    target_ids = set()
    for t in targets["targets"]:
        target_ids.add(t["id"])
        check(f'target {t["id"]}: species exists', t["species_id"] in species_ids)
        check(f'target {t["id"]}: 3-8 hotspots', 3 <= len(t["hotspots"]) <= 8, f'{len(t["hotspots"])}')
        check(f'target {t["id"]}: rationale written', len(t.get("hotspot_rationale", "")) > 80)
        check(f'target {t["id"]}: structure file exists',
              (ROOT / t["structure"]["file"]).exists(), t["structure"]["file"])
        if t["structure"]["source"].lower() == "alphafold":
            check(f'target {t["id"]}: AF model confidence >= 80',
                  t["structure"].get("mean_plddt", 0) >= 80,
                  str(t["structure"].get("mean_plddt")))
    check("target ids unique", len(target_ids) == len(targets["targets"]))

    for rec in qc["targets"]:
        check(f'qc {rec["id"]}: pass', rec["pass"], json.dumps(rec["checks"]))
        for h in rec["hotspots"]:
            check(f'qc {rec["id"]}: hotspot {h["found"]}{h["resseq"]}', h["name_matches"])
        check(f'qc {rec["id"]}: no waters/ligands', not rec["hetero"], ",".join(rec["hetero"]))

    cands = data["candidates"]
    check("at least 30 candidates", len(cands) >= 30, f"{len(cands)} candidates")
    check("rank unique and contiguous", [c["rank"] for c in cands] == list(range(1, len(cands) + 1)))
    check("ids unique", len({c["id"] for c in cands}) == len(cands))
    check("all targets have candidates", {c["target_id"] for c in cands} == target_ids,
          str(sorted({c["target_id"] for c in cands})))

    weights = data["weights"]
    check("weights sum to 1", abs(sum(weights.values()) - 1) < 1e-9, str(weights))
    columns = [c["id"] for c in matrix["columns"]]

    for c in cands:
        cid = c["id"]
        check(f'{cid}: id format', bool(re.fullmatch(r"VB-\d{3}", cid)), cid)
        check(f'{cid}: sequence alphabet', set(c["sequence"]) <= set("ACDEFGHIKLMNPQRSTVWY"),
              "".join(sorted(set(c["sequence"]) - set("ACDEFGHIKLMNPQRSTVWY"))))
        check(f'{cid}: length matches sequence', c["length"] == len(c["sequence"]))
        m = c["metrics"]
        for key in ("plddt", "ptm", "iptm", "ipsae", "interface_area", "net_charge",
                    "cysteines", "esm2_likelihood", "interface_contacts", "polar_contacts"):
            check(f'{cid}: metric {key} present', key in m)
        if m["plddt"] is not None:
            check(f'{cid}: pLDDT range', 0 <= m["plddt"] <= 100, str(m["plddt"]))
        if m["iptm"] is not None:
            check(f'{cid}: ipTM range', 0 <= m["iptm"] <= 1, str(m["iptm"]))
        if m["ipsae"] is not None:
            check(f'{cid}: ipSAE range', 0 <= m["ipsae"] <= 1, str(m["ipsae"]))
        check(f'{cid}: interface area positive', m["interface_area"] > 0, str(m["interface_area"]))
        check(f'{cid}: net charge plausible', -20 <= m["net_charge"] <= 20, str(m["net_charge"]))
        check(f'{cid}: cysteine count matches', m["cysteines"] == c["sequence"].count("C"))
        for key in ("binding", "stability", "coverage"):
            check(f'{cid}: {key} range', 0 <= c["component_scores"][key] <= 1,
                  str(c["component_scores"][key]))
        expected = (
            weights["binding"] * c["component_scores"]["binding"]
            + weights["stability"] * c["component_scores"]["stability"]
            + weights["coverage"] * c["component_scores"]["coverage"]
        )
        check(f'{cid}: final score reproducible', abs(expected - c["final_score"]) < 1e-3,
              f'{expected:.4f} vs {c["final_score"]}')
        check(f'{cid}: structure file exists', (ROOT / c["structure_path"]).exists(), c["structure_path"])
        check(f'{cid}: cross-reactivity keys', set(c["cross_reactivity"]) == set(columns))
        check(f'{cid}: cross-reactivity range',
              all(0 <= v <= 1 for v in c["cross_reactivity"].values()))
        check(f'{cid}: interface positions in range',
              all(1 <= p <= c["length"] for p in c.get("interface_positions", [])))

    final_scores = [c["final_score"] for c in cands]
    check("ranking descending", final_scores == sorted(final_scores, reverse=True))

    check("all rejected records have reasons",
          all(r.get("reasons") for r in data.get("rejected", [])))
    check("sources.md has links and access dates",
          "https://" in (ROOT / "data" / "sources.md").read_text()
          and "Accessed" in (ROOT / "data" / "sources.md").read_text())
    methods_text = (ROOT / "data" / "methods.md").read_text().lower()
    check("methods.md has caveat",
          "does not provide a therapeutic" in methods_text or "not a therapeutic" in methods_text)

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    lines = ["# Validation report", "",
             f"Checks: {len(RESULTS)} · passed: {passed} · failed: {len(RESULTS) - passed}", "",
             "| Check | Result | Detail |", "|---|---|---|"]
    for name, ok, detail in RESULTS:
        lines.append(f'| {name} | {"pass" if ok else "FAIL"} | {detail} |')
    (ROOT / "data" / "validation.md").write_text("\n".join(lines) + "\n")

    failures = [r for r in RESULTS if not r[1]]
    print(f"{len(RESULTS)} checks, {passed} pass, {len(failures)} fail")
    for name, _, detail in failures:
        print(f"  FAIL {name}: {detail}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
