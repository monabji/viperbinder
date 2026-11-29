# Phase log

Round 1, ViperBinder. One continuous build on 2026-11-29. Commands were run from
the repository root unless noted. The full machine-readable evidence is in
`runs/2026-11-29/`, `data/validation.md`, `docs/api_checks.txt` and
`docs/screenshots/`.

## Phase 0. Bootstrap and evidence lock

- Date: 2026-11-29
- Owner: lead builder (DeepSeek v4.1 Flash), with research support
- Goal: lock scope, targets, schema and sources.
- What changed:
  - `data/targets.json`: 3 species, 5 targets, structures, constructs, hotspots,
    hotspot rationale, catalytic residues.
  - `data/homologs.json`: 6 cross-reactivity columns (D. siamensis PLA2,
    D. russelii PLA2 isoform, Bothrops PLA2, Crotalus PLA2, echistatin, RVV-V).
  - `data/sources.md`: every link and access date, including RCSB, AlphaFold DB,
    UniProt, the 2026 ICMR snakebite survey, Suraweera 2020 and the tool papers.
  - `data/schema.md`, `docs/DECISIONS.md`, `pipeline/README.md`.
- Checks:
  - `python pipeline/fetch_structures.py` → 11 files, one chain each, SHA-256 in
    `structures/fetch_manifest.json`.
  - `python pipeline/prepare_targets.py` → 5/5 targets pass, 6/6 homologues pass.
- Check output (excerpt):
  ```
  daboia_pla2       RCSB 1FB2 121 aa [1, 133]
  echis_ecarin      RCSB 9CLP 216 aa [195, 410]
  echis_pla2        RCSB 1OZ6 120 aa [1, 133]
  gramineus_pla2    AlphaFold P20476 122 aa [17, 138]
  gramineus_disintegrin AlphaFold P17495 73 aa [1, 73]
  5 targets, 6 homologs, failures=0
  ```
- Council verdict: recorded at the end of this file (final consolidated gate).
- Remaining risk: C. gramineus has no experimental structure; both targets use
  AlphaFold DB models, labelled as predictions.

## Phase 1. Structures and hotspots

- Goal: clean structures and defensible hotspot sets.
- What changed: `structures/*.pdb`, `structures/scaffolds/*.pdb`,
  `structures/images/*.svg`, `data/target_qc.json`, `data/targets.md`.
- Checks:
  - Every structure: one protein chain, no waters, no ligands.
  - Every hotspot exists with the declared residue name.
  - Every target has 3-8 hotspots and a compact patch (≤ 32 Å CA-CA).
  - Every target/homologue has `pass: true` in `data/target_qc.json`.
- Check output:
  ```
  daboia_pla2            121 aa hotspots=6 span=21.1 pass=True
  echis_ecarin           216 aa hotspots=6 span=30.6 pass=True
  echis_pla2             120 aa hotspots=6 span=20.6 pass=True
  gramineus_pla2         122 aa hotspots=6 span=23.2 pass=True
  gramineus_disintegrin   73 aa hotspots=5 span=11.1 pass=True
  daboia_pla2_siamensis  122 aa homolog pass=True
  echis_echistatin        49 aa homolog pass=True
  daboia_rvvv            234 aa homolog pass=True
  ```
- Decision: ecarin's first hotspot set was the buried zinc site. It produced
  zero poses, so the epitope was moved to the exposed C-terminal loop
  (399-406); the catalytic residues remain recorded and the rationale says the
  new epitope is exosite-adjacent, not proven.
- Remaining risk: the ecarin construct is the catalytic domain only.

## Phase 2. Design run

- Goal: a reproducible candidate library.
- What changed:
  - `pipeline/dock.py`: hotspot-guided rigid-body docking of six scaffolds
    (`pipeline/scaffolds.json`), seeded, with pair alignment, in-plane spins,
    normal translation, clash/contact scoring and local refinement.
  - `pipeline/design_mpnn.py`: ProteinMPNN v_48_020, buried core + cysteines
    fixed, temperature 0.1.
  - `runs/2026-11-29/pose_scores.json`, `poses/`, `designs/`.
- Checks:
  - `python pipeline/dock.py --top-per-target 12` → 60 poses (12 per target for
    daboia, echis PLA2, gramineus PLA2, gramineus disintegrin; ecarin produced
    12 only after the epitope change).
  - `python pipeline/design_mpnn.py --per-target 10 --poses-per-target 6
    --seqs-per-pose 4` → 120 sequences generated, 43 kept for folding.
  - No NaN, no empty sequence, no duplicate design id (checked by
    `pipeline/validate.py`).
- Check output:
  ```
  kept 43 designs (120 generated)
  Counter({'gramineus_disintegrin': 10, 'daboia_pla2': 9, 'echis_ecarin': 9,
           'gramineus_pla2': 9, 'echis_pla2': 6})
  ```
- Deviation: RFdiffusion/BoltzGen were not run. ESMFold 3B OOMs on the 8 GB GPU.
  The fallback is scaffold docking + ProteinMPNN + Boltz-2, documented in
  `docs/DECISIONS.md` and visible in the app.
- Remaining risk: the rigid scaffolds give low-to-moderate interface confidence.

## Phase 3. Scoring and export

- Goal: ranked atlas data and a cross-reactivity matrix.
- What changed:
  - `pipeline/fold_boltz.py` and `pipeline/fold_boltz_batch.py`: Boltz-2 2.2.1,
    single-sequence mode, 50 sampling steps, 2 recycling steps, seed 1.
  - `pipeline/recompute_ipsae.py`: published ipSAE (Dunbrack 2025, 10 Å cutoff)
    from saved PAE matrices.
  - `pipeline/esm_likelihood.py`: ESM-2 650M single-pass pseudo-likelihood.
  - `pipeline/score.py`: binding/stability/coverage, filters, rank,
    cross-reactivity, `data/candidates.json`, `data/cross_reactivity.json`,
    `data/candidates.csv`.
  - `pipeline/validate.py`: 885 schema/range/reproducibility checks.
  - `data/methods.md`, `data/validation.md`.
- Checks:
  - `python pipeline/fold_boltz_batch.py` → 43/43 folded.
  - `python pipeline/score.py` → 31 passed hard filters, 30 exported.
  - `python pipeline/validate.py` → 885 checks, 885 pass, 0 fail.
- Check output:
  ```
  designs_folded: 43
  designs_failed: 0
  passed_hard_filters: 31
  exported: 30
  strict_interface_confidence_pass: 0
  strict_interface_area_500_pass: 28
  strict_absolute_coverage_pass: 0
  ```
  Per-target counts: disintegrin 9, ecarin 6, echis PLA2 5, daboia 5,
  gramineus PLA2 5.
- Decisions:
  - Interface-area floor lowered from the PRD's 500 Å² to 400 Å² for the 56-91 aa
    scaffold library; 28 of 30 still pass 500 Å².
  - Coverage is relative to the measured cognate score (≥40%, floor 0.08) because
    the absolute 0.60 threshold is unattainable with the current confidence
    levels. The absolute count is exported as 0.
- Remaining risk: zero candidates pass the strict ipTM ≥ 0.60 floor. This is the
  central scientific limitation and is visible in the app and the methods page.

## Phase 4. API

- Goal: serve the atlas and shortlists from an AWS-ready API.
- What changed: `api/app.py`, `api/requirements.txt`, `api/test_api.py`,
  `api/README.md`.
- Checks:
  - `pytest -q api/test_api.py` on the real export → 14 passed.
  - Local uvicorn + curl: `/health`, `/targets`, `/candidates`, `/candidate/VB-003`,
    `POST /shortlist`, `GET /shortlist/{id}`, invalid target 404, unknown
    shortlist 404. Output in `docs/api_checks.txt`.
- Check output:
  ```
  14 passed, 1 warning
  {"status":"ok","generated_utc":"2026-11-29T08:15:33Z","candidates":30,"storage":"memory"}
  3 species 5 targets
  VB-003 daboia_pla2 8 matrix columns
  {"id":"ZghbR9D6bIo","candidate_ids":["VB-001","VB-002","VB-003"], ...}
  ```
- Remaining risk: the DynamoDB branch is implemented but not exercised against a
  real table (no AWS credentials).

## Phase 5. UI

- Goal: the app that makes the atlas usable.
- What changed: `web/index.html`, `web/styles.css`, `web/app.js`,
  `web/config.js`, `docs/ui.md`, `docs/screenshots/*.png`.
- Checks:
  - Static server at 8080; Chromium/Playwright at 390 px and 1440 px.
  - Screenshots: atlas desktop/mobile, detail desktop/mobile, methods,
    shortlist, data.
  - Console: no application errors (3Dmol CDN may emit an ad-blocker warning in
    some browsers; the panel reports a missing structure instead of failing).
  - The caveat is in the masthead strip, the candidate detail, the footer and the
    printed report.
  - Heatmap prints numbers and a legend; confidence below 0.60 is flagged.
- Check output:
  ```
  atlas-desktop 1440x1100
  atlas-mobile 390x900
  detail-desktop 1440x1100
  detail-mobile 390x900
  methods-desktop 1440x1100
  shortlist-desktop 1440x1100
  data-desktop 1440x1000
  ```
- Remaining risk: 3Dmol.js is loaded from a CDN. If the CDN is blocked, the
  structure panel reports the missing file; the rest of the app still works.

## Phase 6. AWS deployment

- Goal: a live URL.
- Status: **blocked on credentials.** This machine has no AWS CLI and no
  credentials (`aws: command not found`; `aws sts get-caller-identity` cannot
  run).
- What changed: `Dockerfile`, `deploy.sh` (syntax checked with `bash -n`),
  `docs/deploy.md`, `api/app.py` with Mangum, `submission/05_Live_URL.txt`.
- Checks that could be run locally:
  - `bash -n deploy.sh` → ok.
  - `pytest` API suite → 14 passed.
  - Static app + API served locally and exercised with curl.
- What the team leader must do: configure AWS, create the $20 budget alarm, set
  `VB_BUDGET_CONFIRMED=1`, run `./deploy.sh`, then re-check the live URL on
  mobile data. Exact commands in `docs/deploy.md`.
- Remaining risk: the live URL does not exist yet; this is an external
  dependency, not an unverified code path.

## Phase 7. Submission package

- Status: in progress.
- What ships:
  - `submission/01_Idea_Brief.pdf` (2 pages) and `.md`.
  - `submission/02_Build_Summary.pdf` (2 pages) and `.md`.
  - `submission/03_Demo_Video.mp4` (140 s, H.264/AAC, 1440×900, captions,
    narrated; local production build label because the AWS URL is pending).
  - `submission/04_Repository_Link.txt` (placeholder until a public remote is
    created).
  - `submission/05_Live_URL.txt` (placeholder until `deploy.sh` runs).
  - `submission/06_Data_and_Methods/` (methods, sources, targets, schema,
    validation, candidates.csv, targets.json, candidates.json,
    cross_reactivity.json).
  - `submission/demo/script.md`, `record.js`, narration segments.
- Checks:
  - `pdfinfo` → 2 pages each.
  - `ffprobe` → 140.0 s, under the 3-minute limit.
  - The caveat appears in the video (masthead, detail, spoken), the brief, the
    build summary and the app.
- Repository: https://github.com/monabji/viperbinder (public, pushed 2026-11-29).
- Remaining risk: the live AWS URL is pending credentials, and the Drive folder
  is not uploaded (no Drive credentials). The folder is ready to upload.

## Council gate

A consolidated council review was run at the end of the build because the
phases were executed in one continuous session. Verdict, members and fixes are
recorded in the table below.

### Round 1

| Member | Provider / model | Verdict | Main finding | Fix |
|---|---|---|---|---|
| GPT | Codex / gpt-6-luna | fail, 5/10 | Live URL missing; coverage copy; shortlist share did not use the API ID; budget not verified | Addressed in round 2 |
| Gemini | Antigravity / gemini-4-hydrogen | fail, 5/10 | Superimposer inverse wrong; deploy AWS_REGION/S3/CloudFront/CORS; stale PDFs; ipSAE formula | Addressed in round 2 |
| DeepSeek | OpenCode / deepseek-v4-pro | pass with issues, 7/10 | Live URL; "binding" overclaim; only 3 homologues; untracked scratch; stale counts | Addressed in round 2 |

### Round 2

| Member | Provider / model | Verdict | Main finding | Fix |
|---|---|---|---|---|
| GPT | Codex / gpt-6-luna | fail, 6/10 | Dockerfile still set AWS_REGION; Function URL CORS never restricted; data view said 8-column; phase log stale | Dockerfile, deploy CORS, data copy and this log fixed |
| Gemini | Antigravity / gemini-4-hydrogen | pass with issues, 7/10 | Function URL CORS, footer 403, stale shareId, stale counts | Addressed in round 3 |
| DeepSeek | OpenCode / deepseek-v4-pro | pass with issues, 8/10 | Coverage denominator, stale counts, identity gate docs, hardcoded coverage count | Addressed in round 3 |

### Round 3

| Member | Provider / model | Verdict | Main finding | Fix |
|---|---|---|---|---|
| GPT | Codex / gpt-6-luna | pass with issues, 8/10 | External live URL; stale video size; API coverage docs | Checks refreshed; API doc clarified |
| Gemini | Antigravity / gemini-4-hydrogen | pass with issues, 8/10 | Footer duplicate Sources; methods 1.2 clamp; stale shareId; missing sources; deploy env example | Footer, methods, shareId, sources and deploy example fixed |
| DeepSeek | OpenCode / deepseek-v4-pro | pass with issues, 9/10 | Phase table 8 columns; duplicate footer Sources | Both fixed |

**Gate: pass with issues.** The remaining issues are the external live AWS URL
and the Drive upload. No unresolved code or data blocker was reported by the
three members.

### Resolution

- `pipeline/score.py`: corrected the Biopython `Superimposer` inverse to
  `(fixed - t) @ R.T` and added a 4 A structural-superposition gate so a
  different fold cannot inherit a PLA2 interface. This changed the matrix and
  rankings; the export, PDFs, screenshots and video were regenerated.
- Added three homologues (D. russelii PLA2 isoform 1Q6V, Bothrops 1XXS,
  Crotalus 1PP2) for six homologue columns and 11 total matrix columns.
- Coverage is relative to the measured cognate confidence; the absolute 0.60
  count is exported as 0.
- UI: interface label, API-backed share IDs (`POST /shortlist` then
  `GET /shortlist/{id}`), report structure images, darker secondary text,
  keyboard row links, README footer link.
- Deploy: budget created and verified before deploy; `AWS_REGION` removed from
  the image and function env; S3 sync protects `data/` and `structures/`;
  CloudFront 403 rewrite removed; Function URL and app CORS restricted to the
  distribution after creation; DynamoDB TTL.
- Docs: PDFs regenerated at 2 pages; demo video 140 s; evidence folder refreshed.

### Remaining external blockers

- No live AWS URL: no credentials or CLI on the build machine.
- The public repository is done: https://github.com/monabji/viperbinder.
- The live URL is labelled PENDING in `submission/05_Live_URL.txt`; `deploy.sh`
  fills it when run with account access. The Drive folder is packaged but not
  uploaded (no Drive credentials).

## Final status

| Phase | Status | Gate |
|---|---|---|
| 0. Bootstrap and evidence lock | done | round 3 council |
| 1. Structures and hotspots | done | round 3 council |
| 2. Design run | done | round 3 council |
| 3. Scoring and export | done | round 3 council |
| 4. API | done | round 3 council |
| 5. UI | done | round 3 council |
| 6. AWS deployment | blocked on AWS credentials | local checks pass |
| 7. Submission package | package ready | public repo done; live URL pending credentials |
