# ViperBinder — Build summary

**Round 1, Campus to Cloud Hackathon (AWS).** What was built, how, and where it stops.

> ViperBinder is a computational research tool. It ranks protein candidates for laboratory testing. It does not provide a therapeutic, a dose, a treatment plan or a clinical recommendation. No neutralisation or efficacy is claimed. Laboratory validation is required.

## What ships

- A static atlas: target selector, weight sliders, filters, sortable candidate ledger, candidate detail with a 3D predicted complex, sequence, metric cards, eleven-column cross-reactivity heatmap, shortlist, share link and printable report.
- 30 ranked candidates across five toxins and three species.
- A FastAPI service for filters and shortlists, packaged as a Lambda container with a Function URL and a DynamoDB table.
- The reproducible offline pipeline and the exported data.

## AWS services and why (deployment package)

| Service | Role | Why this service |
|---|---|---|
| S3 | Static site, JSON, candidate structures | A few megabytes; static hosting is the cheapest reliable option |
| CloudFront + OAC | HTTPS, global delivery, private bucket | HTTPS is required for the demo; OAC keeps the bucket private |
| Lambda (container) + Function URL | Filter and shortlist API | Scale-to-zero, always-free request volume, no server to patch |
| DynamoDB (on-demand) | Shortlists | 25 GB always free; single-key access pattern |
| CloudWatch | Lambda errors, CloudFront 5xx, logs | Free alarm allowance covers the demo |
| AWS Budgets | $20 monthly alarm | Required before the first deploy |

No GPU runs on AWS. There is no RDS, NAT Gateway, Textract or Bedrock. Lambda is 1024 MB with a 30 s timeout. The design run happens offline.

## The offline design run

The original plan was RFdiffusion or BoltzGen backbones, ProteinMPNN sequences and Boltz-2 complexes. This build machine has one 8 GB laptop GPU. ESMFold 3B did not fit in VRAM, and the diffusion stack was not installed in the available time. Substituting a different generator and calling it RFdiffusion would have been false, so the build uses a real, deterministic fallback:

1. **Structures.** Five targets: 1FB2 (D. russelii PLA2), 9CLP chain A residues 195–410 (E. carinatus ecarin catalytic domain), 1OZ6 (E. carinatus PLA2), and AlphaFold DB models P20476 and P17495 (C. gramineus PLA2 and trigramin). Each is reduced to one protein chain; waters and ligands are removed.
2. **Hotspots.** Three to eight surface-exposed residues per target, chosen from the catalytic site and channel rim, with a written rationale and measured solvent accessibility (`data/target_qc.json`, `data/targets.md`).
3. **Docking.** Six cysteine-poor scaffold domains (ubiquitin, GB1, Z domain, SH3, FN3, titin I27) are placed on the hotspot patch by rigid-body surface-pair alignment, spun in the interface plane, translated along the patch normal, and scored on hotspot coverage, contacts, clashes and buried area.
4. **Sequence design.** ProteinMPNN v_48_020 redesigns surface and interface positions; the buried scaffold core and all cysteines are fixed.
5. **Folding.** Boltz-2 2.2.1 predicts each complex from sequence in single-sequence mode and reports pLDDT, pTM and ipTM. The predicted complex, not the docked pose, supplies the metrics.
6. **Scoring.** The interface score (field `binding`) averages normalised ipSAE, ipTM and interface area. Stability combines pLDDT, ESM-2 pseudo-likelihood, charge and cysteine penalties. Coverage is the fraction of the ten non-cognate panel columns retaining at least 40% of the measured cognate score (floor 0.08); the absolute 0.60 count is zero in Round 1 and is reported as such. Final = 0.60 binding + 0.25 stability + 0.15 coverage.

## Data sources

Experimental structures from RCSB PDB (1FB2, 9CLP, 1OZ6, 1OQS, 1RO3, 3S9A, 1Q6V, 1XXS, 1PP2); predicted structures from AlphaFold DB (P20476, P17495); sequences and active-site annotation from UniProt. Problem evidence from the ICMR National Task Force snakebite survey (2026), Suraweera et al. (eLife 2020) and the WHO fact sheet. Every link and access date is in `data/sources.md`.

## What the build proves

- The whole path — public structures, design, folding, scoring, export, API, static app — runs end to end and is reproducible from the recorded commands and seeds.
- The candidate records are complete: sequence, seven metrics, three component scores, eleven cross-reactivity values, a predicted complex and a method trail.
- The app is responsive at 390 px, keyboard accessible, and keeps the caveat on every screen.

## Limitations

- **No wet-lab validation.** The candidates are predictions. Nothing was synthesised or assayed.
- **Low interface confidence.** The current rigid-scaffold designs mostly fall below the strict ipTM ≥ 0.60 floor. They are flagged as low-confidence starting points, not presented as validated binders.
- **Not RFdiffusion.** The design step is scaffold docking plus ProteinMPNN. De novo backbone generation is the next step, not a claim of this round.
- **Cross-reactivity is a transfer estimate.** One measured Boltz column per candidate; the other homologue columns use superposition and retained contacts. It is not an independent folding run for every pair.
- **Ecarin is a construct.** The catalytic domain (195–410), not the full 616-residue ectodomain.
- **Two targets are AlphaFold models.** P20476 and P17495 are predictions; they are labelled in the app.
- **AWS deployment is prepared, not executed.** The build machine had no AWS credentials. `deploy.sh`, `Dockerfile` and the API are tested locally; the live URL must be created by the team leader with account access.

## Reproduction

```bash
python pipeline/fetch_structures.py
python pipeline/fetch_scaffolds.py
python pipeline/prepare_targets.py
python pipeline/dock.py --top-per-target 12
python pipeline/design_mpnn.py
python pipeline/fold_boltz.py --sampling-steps 50 --recycling-steps 2
python pipeline/esm_likelihood.py
python pipeline/score.py
python pipeline/validate.py
```

Versions, seeds, hardware and the exact commands: `pipeline/README.md`. Design deviations: `docs/DECISIONS.md`. Scoring definitions: `data/methods.md`.
