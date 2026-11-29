# Sources

Every structure, sequence, number and method claim in ViperBinder traces to a row in this file. Access dates are the date the file or record was read by the build. All links were checked on 2026-11-29.

## Problem and burden

| Source | Used for | Link | Accessed |
|---|---|---|---|
| ICMR-National Task Force snakebite survey (2026). Cross-sectional survey of the incidence, mortality and socioeconomic burden of snakebite envenoming in India. | 7,094 recorded bites, mortality 0.33 per 100,000, 17.2% antivenom adverse reactions | https://pmc.ncbi.nlm.nih.gov/articles/PMC12603170 | 2026-11-29 |
| Suraweera W, Warrell D, Whitaker R, et al. Trends in snakebite deaths in India from 2000 to 2019. eLife 2020;9:e54076. | ~58,000 deaths/year; under-reporting | https://doi.org/10.7554/eLife.54076 | 2026-11-29 |
| WHO snakebite envenoming fact sheet | Neglected tropical disease framing; antivenom access | https://www.who.int/news-room/fact-sheets/detail/snakebite-envenoming | 2026-11-29 |
| Mohapatra B, Warrell DA, Suraweera W, et al. Snakebite mortality in India. PLoS Negl Trop Dis 2011;5(4):e1018. | Snakebite mortality estimate | https://doi.org/10.1371/journal.pntd.0001018 | 2026-11-29 |

## Target structures

All experimental coordinates were downloaded from RCSB PDB on 2026-11-29 and reduced to one protein chain by `pipeline/fetch_structures.py`. The SHA-256 of each written file is in `structures/fetch_manifest.json`.

| Target | PDB | Title / method | Resolution | UniProt | Link |
|---|---|---|---|---|---|
| `daboia_pla2` | 1FB2 | Phospholipase A2 from Daboia russelli pulchella, X-ray | 1.95 A | P59071 | https://www.rcsb.org/structure/1FB2 |
| `echis_ecarin` | 9CLP | Ecarin in complex with a neutralizing Fab, cryo-EM (chain A used) | 3.43 A | Q90495 | https://www.rcsb.org/structure/9CLP |
| `echis_pla2` | 1OZ6 | Acidic phospholipase A2 EC-I from Echis carinatus, X-ray | 2.6 A | Q7T3S7 | https://www.rcsb.org/structure/1OZ6 |
| `gramineus_pla2` | AF-P20476-F1 | AlphaFold DB model, mean pLDDT 90.5 | predicted | P20476 | https://alphafold.ebi.ac.uk/entry/P20476 |
| `gramineus_disintegrin` | AF-P17495-F1 | AlphaFold DB model, mean pLDDT 87.1 | predicted | P17495 | https://alphafold.ebi.ac.uk/entry/P17495 |

### Cross-reactivity columns

| Toxin | PDB / model | Method | UniProt | Link |
|---|---|---|---|---|
| `daboia_pla2_siamensis` | 1OQS chain A | X-ray, 1.9 A | P31100 | https://www.rcsb.org/structure/1OQS |
| `echis_echistatin` | 1RO3 model 1 | NMR, 20 conformers | P17347 | https://www.rcsb.org/structure/1RO3 |
| `daboia_rvvv` | 3S9A chain A | X-ray, 1.9 A | P18965 | https://www.rcsb.org/structure/3S9A |

### Binder scaffolds

| Scaffold | PDB | Length | Cys | UniProt | Link |
|---|---|---|---|---|---|
| Ubiquitin | 1UBQ | 76 | 0 | P0CG48 | https://www.rcsb.org/structure/1UBQ |
| Protein G B1 | 1GB1 | 56 | 0 | P06654 | https://www.rcsb.org/structure/1GB1 |
| Z domain | 1Q2N | 58 | 0 | P04608 | https://www.rcsb.org/structure/1Q2N |
| SH3 domain | 1SHG | 57 | 0 | P12931 | https://www.rcsb.org/structure/1SHG |
| Fibronectin type III | 1FNA | 91 | 0 | P02751 | https://www.rcsb.org/structure/1FNA |
| Titin I27 | 1TIT | 89 | 2 | P0C2W0 | https://www.rcsb.org/structure/1TIT |

## Sequences and annotation

| Source | Used for | Link | Accessed |
|---|---|---|---|
| UniProt P59071 | Basic PLA2 VRV-PL-VIIIa sequence, active-site annotation, disulfides | https://www.uniprot.org/uniprotkb/P59071 | 2026-11-29 |
| UniProt Q90495 | Ecarin domains, HEXXH zinc motif, active site | https://www.uniprot.org/uniprotkb/Q90495 | 2026-11-29 |
| UniProt Q7T3S7 | Echis carinatus PLA2 EC-I annotation | https://www.uniprot.org/uniprotkb/Q7T3S7 | 2026-11-29 |
| UniProt P20476 | Craspedocephalus gramineus PLA2 sequence and catalytic residues | https://www.uniprot.org/uniprotkb/P20476 | 2026-11-29 |
| UniProt P17495 | Trigramin-beta-2 sequence and RGD motif | https://www.uniprot.org/uniprotkb/P17495 | 2026-11-29 |
| UniProt P31100 | Daboia siamensis PLA2 RV-7 | https://www.uniprot.org/uniprotkb/P31100 | 2026-11-29 |
| UniProt P17347 | Echistatin sequence and RGD motif | https://www.uniprot.org/uniprotkb/P17347 | 2026-11-29 |
| UniProt P18965 | RVV-V domain and active-site annotation | https://www.uniprot.org/uniprotkb/P18965 | 2026-11-29 |

## Methods and tools

| Tool / method | Version | Used for | Citation |
|---|---|---|---|
| ProteinMPNN | v_48_020 weights, commit 8907e66 | Sequence design on docked poses | Dauparas J, et al. Science 2022;378:49-56. doi:10.1126/science.add2187 |
| Boltz-2 | 2.2.1 | Complex structure prediction and confidence metrics | Passaro S, et al. Boltz-2: towards accurate and efficient binding affinity prediction. bioRxiv 2025. doi:10.1101/2025.06.14.659707 |
| AlphaFold DB | model v6 | Structures for species without experimental coordinates | Varadi M, et al. Nucleic Acids Res 2024;52:D368-D375. doi:10.1093/nar/gkad1011 |
| AlphaFold2 | 2.3.0 | Underlying models in AlphaFold DB | Jumper J, et al. Nature 2021;596:583-589. doi:10.1038/s41586-021-03819-2 |
| Shrake-Rupley SASA | Biopython 1.84 | Buried surface, hotspot exposure | Shrake A, Rupley JA. J Mol Biol 1973;79:351-371. doi:10.1016/0022-2836(73)90094-9 |
| SciPy cKDTree | 1.13 | Contact and clash searches | Virtanen P, et al. Nat Methods 2020;17:261-272. doi:10.1038/s41592-019-0686-2 |
| Biopython | 1.84 | PDB parsing and geometry | Cock PJA, et al. Bioinformatics 2009;25:1422-1423. doi:10.1093/bioinformatics/btp163 |
| 3Dmol.js | 2.5.2 | Structure viewer in the web app | Rego N, Koes D. Bioinformatics 2015;31:1322-1324. doi:10.1093/bioinformatics/btu829 |
| FastAPI | 0.115 | API | https://fastapi.tiangolo.com |
| ipSAE-style interface score | this work | PAE-derived interface confidence | Dunbrack RL Jr. ipSAE: interface PAE. bioRxiv 2025. doi:10.1101/2025.02.10.637595 |

## Data rules

- No patient data and no personal data are included.
- No unpublished sequence from another group is included.
- Predictions are labelled as predictions. AlphaFold DB models are labelled as models in `data/targets.json` and in the app.
- Every candidate metric is written by `pipeline/score.py` from a structure or sequence, never typed by hand.
