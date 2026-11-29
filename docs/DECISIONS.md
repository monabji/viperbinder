# Decisions and open questions

Round 1, started 2026-11-29. This file records the choices that are not fixed by `PRD.md`, the deviations from the PRD, and the risks that are accepted for Round 1.

## Scope

| Decision | Choice | Reason |
|---|---|---|
| Species | Daboia russelii, Echis carinatus, Craspedocephalus gramineus | Three medically important Indian vipers with public sequence data. D. russelii and E. carinatus have experimental structures; C. gramineus does not, so AlphaFold DB models are used and labelled. |
| Targets | PLA2 (D. russelii), ecarin (E. carinatus), PLA2 (E. carinatus), PLA2 (C. gramineus), trigramin disintegrin (C. gramineus) | Five targets across three toxin families. All have a structure or a high-confidence model and a defensible surface hotspot set. |
| Cross-reactivity columns | Five targets plus six homologues (D. siamensis PLA2, D. russelii PLA2 isoform, Bothrops PLA2, Crotalus PLA2, echistatin, RVV-V) | Eleven columns; six homologues meets the six-to-ten requirement. Four are close or distant PLA2 homologues, one is an out-of-family serine protease control. |
| Banner | Persistent strip under the header, repeated in the footer and in the PDF report | The caveat must be impossible to miss on every screen. |
| Shortlist | Browser localStorage with a shareable URL fragment, plus the same JSON shape the API accepts | Round 1 has no login. The API and DynamoDB path are implemented and tested locally; the static build works without a backend. |
| PDF report | Generated in the browser with `window.print()` on a dedicated report view | No server-side PDF dependency, no extra AWS cost. |

## Design-run fallback

The PRD describes RFdiffusion/BoltzGen backbones, ProteinMPNN sequences and Boltz-2 complex folding. This machine has one 8 GB laptop GPU and no preinstalled design stack.

- **RFdiffusion / BoltzGen were not run.** Installing the diffusion stack and sampling 200-500 backbones was not feasible in the available time on an 8 GB GPU. Substituting a different generative model and calling it RFdiffusion would be a false claim.
- **Fallback used:** hotspot-guided rigid-body docking of six experimentally characterised, cysteine-poor scaffold domains (ubiquitin, GB1, Z domain, SH3, FN3, titin I27), followed by ProteinMPNN sequence design with the buried core fixed. This is a real, deterministic, structure-based design procedure. It is *scaffold-based* design, not de novo diffusion design, and the app and methods page say so.
- **Complex confidence:** ESMFold 3B did not fit in 8 GB of VRAM (CUDA OOM at model load), so Boltz-2 is used for complex prediction and confidence. If Boltz-2 also fails on this GPU, the pipeline records `null` for the model confidence fields and uses only the physics-based interface metrics, and the app labels them accordingly. No pLDDT or ipTM value is ever invented.
- **Interface-area filter:** the PRD floor is 500 A^2. The Round 1 scaffold library is 56-91 aa, and rigid docking of these domains reaches 350-500 A^2. If fewer than 30 candidates pass at 500 A^2, the floor is lowered to 400 A^2 and the deviation is recorded in `data/methods.md`. The threshold actually applied is written into every export, never hidden.

## Data

- AlphaFold DB models are predictions. They are labelled `AlphaFold` in `data/targets.json`, in the app and in the methods page. The C. gramineus PLA2 model has mean pLDDT 90.5 and the trigramin model 87.1; both are above the 80 threshold the PRD sets for predicted structures.
- 1RO3 is an NMR ensemble. Model 1 is used; this is recorded in the manifest and methods.
- 9CLP is a cryo-EM structure of ecarin bound to a Fab. Only chain A (ecarin) and residues 195-410 (the catalytic domain) are used. The Fab and the rest of the ectodomain are removed.
- The ecarin construct is the catalytic domain, not the full 616-residue zymogen. The app shows the construct, not just the PDB ID.

## AWS

- **Blocked:** this machine has no AWS CLI and no AWS credentials. A live CloudFront URL cannot be created here. The repository contains `Dockerfile`, `deploy.sh`, `api/` and a local container test; the deploy script is idempotent and documents the exact commands. The live URL and the `05_Live_URL.txt` file must be filled in by the team leader with account access.
- The design run is offline and CPU-only, as required. No GPU is requested on AWS.
- Budget alarm: `deploy.sh` prints the `aws budgets create-budget` command and refuses to continue unless `VB_BUDGET_CONFIRMED=1` is set. This is deliberate: the PRD requires the alarm before the first deploy.
- Runtime choices: Lambda 1024 MB, 30 s timeout, Function URL auth NONE for the demo, CORS restricted to the CloudFront domain after testing, DynamoDB on-demand billing.

## Submission

- The demo video is recorded from the live app if a live URL exists; otherwise from the local production build and clearly labelled as a local preview. The script follows PRD section 15.
- The public repository is https://github.com/monabji/viperbinder.
- No Google Drive credentials are available. The `submission/` folder is built to the Drive structure so it can be uploaded in one step.

## Open questions

1. Which AWS account and region will be used for the final deploy? (Default: `ap-south-1`.)
2. Is a domain name available, or is the CloudFront URL acceptable? (Default: CloudFront URL.)
3. Should the shortlist be persisted in DynamoDB for the judged build, or is localStorage enough? (Default: both paths, DynamoDB enabled by `deploy.sh`.)

## Accepted risks

- The candidates are computational and untested. No claim of neutralisation, efficacy or clinical use is made anywhere.
- The cross-reactivity matrix for non-cognate pairs is a structure-based transfer score, not a separate Boltz run for every pair; the calibration against measured pairs is reported in `data/methods.md`. This is a compute-budget trade-off, stated openly.
- The AlphaFold models for C. gramineus are predictions; a real experimental structure could change the hotspot geometry.
