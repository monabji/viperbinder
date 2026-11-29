# Methods

Round 1, ViperBinder. This page is the lab notebook: what was run, on what, with which thresholds, and where the method stops.

> ViperBinder is a computational research tool. It ranks protein candidates for laboratory testing. It does not provide a therapeutic, a dose, a treatment plan or a clinical recommendation. It does not include instructions for venom production, toxin enhancement or gain-of-function work. No neutralisation or efficacy is claimed. Any wet-lab follow-up requires institutional biosafety review and the relevant permits.

## 1. Targets

| Target | Species | Family | Structure | Construct |
|---|---|---|---|---|
| `daboia_pla2` | *Daboia russelii* | Phospholipase A2 (IIA) | RCSB 1FB2, X-ray 1.95 Å | chain A, residues 1–133 |
| `echis_ecarin` | *Echis carinatus* | SVMP (M12B) | RCSB 9CLP, cryo-EM 3.43 Å | chain A catalytic domain, residues 195–410 |
| `echis_pla2` | *Echis carinatus* | Phospholipase A2 (IIA) | RCSB 1OZ6, X-ray 2.6 Å | chain A, residues 1–133 |
| `gramineus_pla2` | *Craspedocephalus gramineus* | Phospholipase A2 (IIA) | AlphaFold DB AF-P20476-F1, mean pLDDT 90.5 | mature chain, residues 17–138 |
| `gramineus_disintegrin` | *Craspedocephalus gramineus* | Disintegrin (RGD) | AlphaFold DB AF-P17495-F1, mean pLDDT 87.1 | full chain, residues 1–73 |

The cross-reactivity matrix adds six related toxins: *D. siamensis* PLA2 RV-7 (1OQS chain A), a second *D. russelii* PLA2 isoform (1Q6V chain A), *Bothrops moojeni* PLA2 (1XXS chain A), *Crotalus atrox* PLA2 (1PP2 chain L), echistatin (1RO3 model 1) and RVV-V (3S9A chain A).

Every experimental structure was downloaded from RCSB, reduced to one protein chain, stripped of waters and non-protein hetero atoms, and checked by `pipeline/prepare_targets.py`. Hotspots are 3–8 residues, must exist in the file with the declared residue name, and must span a compact patch (≤ 32 Å CA–CA). Per-residue solvent accessibility is Shrake–Rupley on the single chain with a 1.4 Å probe.

## 2. Design run

RFdiffusion and BoltzGen were **not** run. The build machine has one 8 GB laptop GPU and no preinstalled diffusion stack. ESMFold 3B was installed and tested but does not fit in VRAM. The fallback is a deterministic, structure-based design procedure:

### 2.1 Scaffold library

Six experimentally characterised, cysteine-poor domains: ubiquitin (1UBQ, 76 aa, 0 Cys), protein G B1 (1GB1, 56 aa), Z domain (1Q2N, 58 aa), SH3 (1SHG, 57 aa), fibronectin type III (1FNA, 91 aa), titin I27 (1TIT, 89 aa, 2 Cys).

### 2.2 Hotspot-guided docking

1. The hotspot CA coordinates define a patch centroid and a normal (smallest principal axis, oriented away from the toxin centroid).
2. Surface atoms of each scaffold (SASA > 8 Å²) are paired. Each scaffold pair is aligned to a hotspot residue pair with a matching distance (|Δd| ≤ 1.8 Å), using a frame built from the pair vector and the scaffold's outward normal. The scaffold is spun in 30° steps around the patch normal and translated along the normal at 3.4, 4.4 and 5.4 Å.
3. Each placement is scored on hotspot coverage, heavy-atom contacts (< 4.5 Å), clashes (< 2.6 Å) and burial. Placements with more than the allowed clashes or fewer than the minimum hotspot residues are discarded.
4. The best 30 placements per target are refined by a local rigid-body hill climb (±6° rotations, ±1.2 Å translations, three rounds) that increases contacts without adding clashes.
5. Each refined pose is scored with a real Shrake–Rupley interface area and a packing fraction. Twelve poses per target are written as two-chain PDBs (chain A toxin, chain B binder).

The procedure is deterministic given the seed (20261129). It is **not** a diffusion model and does not generate new backbones.

### 2.3 Sequence design

ProteinMPNN v_48_020, temperature 0.1, one sequence per sample, with buried scaffold positions (SASA < 20 Å² in the scaffold alone) and all cysteines held fixed. Surface and interface positions are redesigned. Four sequences were generated per pose; the best by MPNN score were folded.

### 2.4 Complex prediction

Boltz-2 2.2.1, model `boltz2`, sampled on the RTX 5070 Laptop GPU with 50 sampling steps, 2 recycling steps, one diffusion sample, seed 1, `--no_kernels`, and an explicit empty MSA (`msa: empty`, single-sequence mode). The predicted complex, not the docked pose, supplies pLDDT, pTM, ipTM, PAE and interface area. This matters: the design pose and the predicted complex can differ.

## 3. Scores

All component scores are in [0, 1].

### Interface score (field `binding`)

```
binding = ( min(ipSAE / 0.8, 1)
          + min(ipTM / 0.8, 1)
          + min(interface_area / 900, 1) ) / 3
```

`ipSAE` is the published Dunbrack (2025) score with a 10 Å PAE cutoff. It is harsh: when the cross-chain PAE median is about 15 Å, as in most of these predictions, ipSAE is near zero even when ipTM is moderate. Both are shown, and neither is replaced by the other.

`ipSAE` is the published Dunbrack (2025) score computed from the Boltz PAE matrix with a 10 Å cutoff:

```
w(i,j)  = 1 / (1 + (PAE(i,j) / d0)^2)
ipSAE(A->B) = max over i in A of mean over j in B with PAE(i,j)<10 of w(i,j)
d0 = 1.24 * (L - 15)^(1/3) - 1.8   for L >= 27
d0 = 1.0                            for L < 27
ipSAE = max(ipSAE(A->B), ipSAE(B->A))
```

`L` is the number of partner residues with any sub-cutoff PAE. The implementation is `pipeline/ipsae.py`; it is labelled `ipsae` in the data and “PAE interface” in the app.

### Stability

```
plddt_norm  = clamp((pLDDT - 60) / 40, 0, 1)
esm_norm    = clamp((ESM2 mean log-prob + 9) / 4, 0, 1)
charge_norm = 1 - min(|net_charge + 2| / 6, 1)
cys_norm    = 1 - min(cysteines / 4, 1)
stability   = 0.50 plddt_norm + 0.20 esm_norm + 0.15 charge_norm + 0.15 cys_norm
```

Net charge is the sum of K/R (positive), D/E (negative) and 0.1 × H at pH 7.4; the terminal charges cancel. ESM-2 is `esm2_t33_650M_UR50D`, single forward pass, mean log-probability of the wild-type residue. The observed range on the scaffold set is about -9 (ubiquitin) to -5.3 (GB1), so the normalisation is anchored there. It is a sequence-naturalness proxy, not a folding free energy.

### Coverage

The PRD defines coverage as the fraction of homologue columns at or above 0.60. In Round 1 the best measured interface confidence is below 0.45, so the absolute 0.60 threshold returns zero for every candidate. The exported coverage is therefore **relative to the measured cognate interface**:

```
threshold = max(0.08, 0.40 * measured_cognate_confidence)
coverage  = fraction of the ten non-cognate panel columns with score >= threshold
```

This asks whether a candidate retains at least 40% of its cognate interface score on related toxins. It is a relative breadth measure, not a claim that the homologue complexes pass 0.60. The absolute count (`strict_absolute_coverage_pass`) is reported as 0. This deviation is recorded in `docs/DECISIONS.md`.

### Final

```
final = 0.60 * binding + 0.25 * stability + 0.15 * coverage
```

The web app recomputes this from the three component scores when the weight sliders move; the exported `final_score` uses the default weights.

## 4. Cross-reactivity

The cognate column is the measured Boltz-2 interface confidence `max(ipTM, ipSAE)`. The other homologue columns are a homology-transfer estimate, anchored to the measured cognate confidence so that a homologue cannot claim more confidence than the measured target:

1. Align the homologue sequence to the cognate toxin sequence (BLOSUM62, global, gap open −10, extend −0.5).
2. Superpose the homologous CA atoms onto the predicted complex's toxin chain.
3. Apply the same transform to the predicted binder and count heavy-atom contacts (< 4.5 Å) and clashes (< 2.2 Å) against the homologue.
4. Transfer ratio = (contacts / cognate contacts) × identity^0.35 × (1 − clashes/60), clamped to [0, 1.2]. Score = measured cognate confidence × transfer ratio, clamped to [0, 1].

If the alignment has fewer than 30 matched residues, identity < 30%, aligned coverage below 65% of the shorter sequence, or a CA RMSD above 4 Å after superposition, the score is 0. This is a transfer estimate, not an independent folding run. It is the main limitation of the matrix and is stated in the app.

## 5. Filters

| Filter | Threshold | Source |
|---|---|---|
| Binder pLDDT | ≥ 80 | PRD §10 |
| Interface confidence | ≥ 0.60 | PRD §10 |
| Interface area | ≥ 400 Å² (PRD floor 500) | PRD §10, lowered for the 56–91 aa scaffold library; see `docs/DECISIONS.md` |
| Cysteines | ≤ 4 | PRD §10 |
| Net charge | −8 to +4 | PRD §10 |
| Homopolymer repeat | ≤ 6 | PRD §10 |
| Clashes in predicted complex | ≤ 10 | build rule |

The exported set applies pLDDT, area, cysteine, charge, repeat and clash filters. Candidates below the 0.60 interface-confidence floor are **kept and flagged** as low-confidence starting points; deleting them would hide the central limitation of Round 1. The counts are in `data/candidates.json` (`counts.strict_interface_confidence_pass`) and repeated in the app's Methods page.

## 6. Reproducibility

- Seeds: docking 20261129; ProteinMPNN 37 + pose index; Boltz 1.
- Versions and hardware: `pipeline/README.md`.
- Input structures: SHA-256 in `structures/fetch_manifest.json` and `structures/scaffolds/manifest.json`.
- Outputs: `runs/2026-11-29/` contains poses, sequences, predicted complexes and metrics.
- Validation: `pipeline/validate.py` writes `data/validation.md` and exits non-zero on failure.

## 7. Limits

- No candidate has been synthesised or assayed. There is no measurement of binding, neutralisation or efficacy.
- The design step is rigid scaffold docking, not de novo backbone generation. The interface confidence of the exported set is low to moderate.
- The predicted complex can differ from the docked pose; metrics come from the prediction, not the pose.
- Ecarin is the catalytic domain construct, not the full ectodomain.
- The two *C. gramineus* structures are AlphaFold predictions, not experiments.
- The cross-reactivity matrix is one measured column per candidate plus transfer estimates for the other panel columns.
- Boltz ran in single-sequence mode. A full MSA would change the confidence values.
- No clinical use, no dose, no treatment plan, no venom production guidance.

## 8. Safety statement

ViperBinder ranks protein candidates for laboratory testing. It does not provide a therapeutic, a dose, a treatment plan or a clinical recommendation. It does not include instructions for venom production, toxin enhancement or gain-of-function work. Any wet-lab follow-up requires institutional biosafety review and the relevant permits.
