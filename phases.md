# ViperBinder phases

This file is the phase plan for Round 1. Each phase ends with a council gate. Do not start the next phase until the gate passes or the remaining risk is written down and accepted.

The product definition is in [`PRD.md`](./PRD.md). The operating rules are in [`AGENTS.md`](./AGENTS.md).

## Status

| Phase | Status | Council verdict | Date | Notes |
|---|---|---|---|---|
| 0. Bootstrap and evidence lock | done | consolidated final gate | 2026-11-29 | 5 targets, 3 species, sources and schema locked |
| 1. Structures and hotspots | done | consolidated final gate | 2026-11-29 | 5/5 targets and 6/6 homologues pass QC; ecarin epitope changed to exposed loop |
| 2. Design run | done | consolidated final gate | 2026-11-29 | 60 poses, 120 sequences, 43 folded; scaffold docking fallback documented |
| 3. Scoring and export | done | consolidated final gate | 2026-11-29 | 30 candidates, 11 columns, 885/885 validation checks |
| 4. API | done | consolidated final gate | 2026-11-29 | 14 tests pass; local curl evidence in docs/api_checks.txt |
| 5. UI | done | consolidated final gate | 2026-11-29 | 390 px and 1440 px screenshots; caveat on every screen |
| 6. AWS deployment | blocked | local checks pass | 2026-11-29 | no AWS CLI or credentials; deploy.sh ready |
| 7. Submission package | in progress | pending final gate | 2026-11-29 | briefs, video, evidence folder; public repo done; live URL pending |

Status values: not started, in progress, blocked, done. Council values: not run, pass, pass with issues, fail.

---

## Phase 0. Bootstrap and evidence lock

**Goal.** Lock the product scope, the target list, the data schema and the source list before any code or design run.

**Timebox.** 2 hours.

**Inputs**

- `PRD.md`.
- `AGENTS.md`.
- The public snakebite and viper venom sources in `data/sources.md`.

**Tasks**

1. Create the repository folders from `AGENTS.md`.
2. Write `data/targets.json` with five targets across three species.
3. For each target, record the species, toxin family, structure source, hotspot plan and the reason for the target.
4. Write `data/sources.md` with every link and access date.
5. Write `data/schema.md` for the target and candidate records.
6. Write `docs/DECISIONS.md` with the scope choices and the open questions.
7. Confirm the design run environment: local GPU or Colab, tool versions, disk space and time budget.

**Deliverables**

- `data/targets.json` with five targets.
- `data/sources.md`.
- `data/schema.md`.
- `docs/DECISIONS.md`.
- A short environment note in `pipeline/README.md`.

**Acceptance checks**

- Five targets across three species.
- Every target has a structure source and a hotspot plan.
- Every source has a link and an access date.
- No placeholder PDB IDs in the final target list.
- The design environment is confirmed or the fallback is written down.

**Sub-agents**

- GLM 5.3 Flash: target evidence and source list.
- Hy4 Flash Free: fast search for structures and papers.
- Seaglass Alpha Free: schema and source validation.

**Council gate**

Load the `council` skill. Give it the phase goal, the target list, the source list, the schema and the acceptance output. Ask for a verdict. Record it in the status table. If it fails, fix the targets or the sources and run the gate again.

**Do not proceed if**

- A target has no structure.
- The species or toxin choice is still a guess.
- The design environment is unknown.

---

## Phase 1. Structures and hotspots

**Goal.** Turn the target list into clean structure files and defensible hotspot sets.

**Timebox.** 2 to 4 hours.

**Inputs**

- `data/targets.json`.
- PDB and AlphaFold structures.

**Tasks**

1. Download each structure. Record the accession, the source and the date.
2. Clean the structure. Remove waters and irrelevant chains. Keep the toxin chain and any cofactor that defines the site.
3. Identify the hotspot residues. Use the active site, a known inhibitor interface or the literature.
4. Write one paragraph per target explaining the hotspot choice.
5. Render one image per target for the methods page.
6. Validate the structures in PyMOL, ChimeraX or a structure viewer.

**Deliverables**

- `structures/*.pdb`.
- Hotspot residues in `data/targets.json`.
- One image per target in `structures/images/`.
- A short hotspot note per target in `data/targets.md`.

**Acceptance checks**

- Every structure opens without errors.
- Every hotspot residue exists in the structure.
- The hotspot set has three to eight residues.
- The rationale is written, not implied.
- The images are clear enough for the methods page.

**Sub-agents**

- GLM 5.3 Flash: hotspot rationale and literature.
- Hy4 Flash Free: structure search and metadata.
- HungeerG Free: independent check of the hotspot choices.

**Council gate**

Load the `council` skill. Give it the structures, the hotspot sets, the rationale and the images. Ask for a verdict. Record it. If a hotspot is weak, change it or drop the target.

**Do not proceed if**

- A hotspot is chosen without a reason.
- The structure is a low-confidence model and no experimental structure exists.
- The target list changes after this phase without reopening the gate.

---

## Phase 2. Design run

**Goal.** Generate a candidate library with a reproducible offline pipeline.

**Timebox.** 4 to 8 hours.

**Inputs**

- Clean structures and hotspots.
- `pipeline/run_design.sh`.

**Tasks**

1. Run RFdiffusion or BoltzGen for 200 to 500 backbones per target. Start with 100 if time is short.
2. Run ProteinMPNN or SolubleMPNN for four to eight sequences per backbone.
3. Fold the binder alone with ESMFold. Keep the top 50 per target.
4. Fold the top complexes with Boltz-2.
5. Apply the filters from `PRD.md` section 10.
6. Export the candidates and the run log.
7. Record the exact commands, versions, seeds and hardware.

**Deliverables**

- `runs/<date>/backbones/`.
- `runs/<date>/sequences/`.
- `runs/<date>/complexes/`.
- `data/candidates_raw.json`.
- `pipeline/run.log`.
- `pipeline/README.md` with the commands and versions.

**Acceptance checks**

- The pipeline runs end to end on at least one target.
- At least 30 candidates pass the filters.
- Every candidate has a sequence, a structure and the core metrics.
- No NaN, no empty sequence, no duplicate candidate ID.
- The run log is complete enough to reproduce the run.

**Sub-agents**

- Deepseek v4.1 Flash: pipeline execution and debugging.
- Hy4 Flash Free: parallel candidate triage.
- Seaglass Alpha Free: output validation.

**Council gate**

Load the `council` skill. Give it the run log, the candidate counts, the filter pass rates and a sample of structures. Ask for a verdict. If the hit rate is too low, adjust the hotspots or the filters and rerun a small batch.

**Do not proceed if**

- The pipeline cannot be rerun.
- The candidate count is below 20.
- The structures are malformed or the sequences are invalid.

---

## Phase 3. Scoring and export

**Goal.** Turn the raw candidates into the ranked atlas data.

**Timebox.** 2 to 3 hours.

**Inputs**

- `data/candidates_raw.json`.
- Structures and metrics.

**Tasks**

1. Compute the binding score, stability score and coverage score.
2. Compute the cross-reactivity matrix for the top 30 candidates against six to ten homologs.
3. Rank the candidates with the default weights.
4. Export `data/candidates.json` in the schema from `PRD.md`.
5. Write `data/methods.md` with the scoring definitions and thresholds.
6. Validate the JSON against the schema.

**Deliverables**

- `data/candidates.json`.
- `data/cross_reactivity.json`.
- `data/methods.md`.
- A validation report in `data/validation.md`.

**Acceptance checks**

- Every candidate has all required fields.
- Every score is between 0 and 1, or the raw metric is labeled.
- The cross-reactivity matrix has one row per candidate and one column per homolog.
- The ranking is reproducible from the raw data.
- The methods page states the caveat.

**Sub-agents**

- Deepseek v4.1 Flash: scoring and export.
- Seaglass Alpha Free: schema and range validation.
- HungeerG Free: ranking sanity check.

**Council gate**

Load the `council` skill. Give it the candidate JSON, the scoring definitions and the validation report. Ask for a verdict. If the ranking is not defensible, change the weights or the filters and re-export.

**Do not proceed if**

- The scores cannot be traced to a metric.
- The heatmap is missing or incomplete.
- The caveat is missing.

---

## Phase 4. API

**Goal.** Serve the candidate atlas and the shortlist from a small AWS-ready API.

**Timebox.** 3 hours.

**Inputs**

- `data/candidates.json`.
- `data/targets.json`.

**Tasks**

1. Build the API in `api/app.py` with FastAPI and Mangum, or Node.js if that is faster.
2. Add `GET /targets`, `GET /candidates`, `GET /candidate/{id}`, `POST /shortlist`, `GET /shortlist/{id}`.
3. Add input validation and CORS.
4. Run it locally and test every endpoint with `curl`.
5. Write `api/README.md`.

**Deliverables**

- Working local API.
- `api/README.md`.
- Example requests and responses.

**Acceptance checks**

- Every endpoint returns the expected shape.
- Invalid input returns a clear error.
- The API starts from a clean environment.
- No secret is hard-coded.
- The response time is under one second for the candidate list.

**Sub-agents**

- Deepseek v4.1 Flash: API implementation.
- Hy4 Flash Free: endpoint tests.
- HungeerG Free: input and security review.

**Council gate**

Load the `council` skill. Give it the endpoint list, the test output and the code diff. Ask for a verdict. Fix any validation or CORS issue before deployment.

**Do not proceed if**

- An endpoint returns a 500 on valid input.
- The API depends on a local file path that will not exist in the container.
- CORS blocks the frontend.

---

## Phase 5. UI

**Goal.** Build the app that makes the atlas usable and memorable.

**Timebox.** 5 hours.

**Inputs**

- API endpoints.
- `PRD.md` section 11.

**Tasks**

1. Build the home and target selector.
2. Build the candidate table with sorting and filters.
3. Build the candidate detail with the structure viewer and the heatmap.
4. Build the shortlist and the PDF report.
5. Build the methods page and the caveat banner.
6. Test on a 390 px viewport.
7. Check keyboard access, contrast and labels.

**Deliverables**

- `web/index.html`.
- `web/styles.css`.
- `web/app.js`.
- Screenshots in `docs/screenshots/`.
- A short UI note in `docs/ui.md`.

**Acceptance checks**

- The app works at 390 px and at 1440 px.
- The candidate table loads in under two seconds on a 4G connection.
- The structure viewer opens without a console error.
- The heatmap has a legend and numbers, not only color.
- The caveat is visible on every screen.
- The PDF report opens and includes the caveat.

**Sub-agents**

- Gemini 4 Hydrogen: layout, visual review and front-end.
- Iceman contributor Free: labels, methods copy and report text.
- HungeerG Free: accessibility and edge-case review.

**Council gate**

Load the `council` skill. Give it the screenshots, the live local URL, the console output and the accessibility checks. Ask for a verdict. If the design is generic or the caveat is weak, fix it and run the gate again.

**Do not proceed if**

- The app is desktop-only.
- The heatmap is unreadable on a phone.
- The caveat is missing or buried.

---

## Phase 6. AWS deployment

**Goal.** Put the app on a live AWS URL that survives Demo Day.

**Timebox.** 4 hours.

**Inputs**

- Working API and UI.
- AWS account and budget alarm.

**Tasks**

1. Set the $20 budget alarm.
2. Build the Lambda container image.
3. Push the image to ECR.
4. Create the Lambda function and the Function URL.
5. Create the S3 bucket and upload the web app, JSON and structures.
6. Create the CloudFront distribution with OAC.
7. Set `API_URL` in `web/app.js` to the Function URL.
8. Create the DynamoDB shortlist table.
9. Test the live URL on mobile data.
10. Add CloudWatch alarms for Lambda errors and 5xx responses.

**Deliverables**

- Live CloudFront URL.
- Lambda Function URL.
- S3 bucket.
- DynamoDB table.
- `deploy.sh`.
- A deployment note in `docs/deploy.md`.

**Acceptance checks**

- The live URL opens on mobile data.
- The target selector, table, detail and shortlist work.
- The API returns a candidate from the deployed URL.
- The page loads over HTTPS.
- The AWS cost is under $5 for the event.
- No secret is in the repository.

**Sub-agents**

- Deepseek v4.1 Flash: deployment and debugging.
- Seaglass Alpha Free: live URL and endpoint checks.
- HungeerG Free: security and cost review.

**Council gate**

Load the `council` skill. Give it the live URL, the endpoint tests, the mobile screenshot, the cost estimate and the deploy diff. Ask for a verdict. Fix any live-only failure before moving on.

**Do not proceed if**

- The live URL only works on localhost.
- The API URL is hard-coded to a local port.
- The budget alarm is missing.

---

## Phase 7. Submission package

**Goal.** Package the work so the judges can understand it in three minutes and the team leader can submit without scrambling.

**Timebox.** 3 to 4 hours.

**Inputs**

- Live URL.
- Repository.
- PRD, methods and data.

**Tasks**

1. Write the idea brief from `PRD.md` sections 1 to 6.
2. Write the build summary from the AWS and pipeline sections.
3. Record the 3-minute demo with the script in `PRD.md` section 15.
4. Clean the repository. Add a LICENSE and a short README.
5. Create the Google Drive folder with the structure from `PRD.md` section 14.
6. Check every link and every file.
7. Have the team leader submit before 6:00 PM IST on 30 November.

**Deliverables**

- `submission/01_Idea_Brief.pdf`.
- `submission/02_Build_Summary.pdf`.
- `submission/03_Demo_Video.mp4`.
- `submission/04_Repository_Link.txt`.
- `submission/05_Live_URL.txt`.
- `submission/06_Data_and_Methods/`.
- The Google Drive folder link.

**Acceptance checks**

- The video is under three minutes.
- The live URL in the video is the same as the submitted URL.
- The idea brief and build summary are under two pages each.
- The repository is public and the README explains how to run the app.
- The caveat appears in the video, the brief and the app.
- Every file in the Drive folder opens.
- The team leader has submitted.

**Sub-agents**

- Iceman contributor Free: brief, build summary and packaging.
- GLM 5.3 Flash: evidence and claim audit.
- HungeerG Free: final red-team review.

**Council gate**

Load the `council` skill. Give it the live URL, the video, the brief, the build summary and the repository. Ask for a final verdict. Fix anything that would make a judge distrust the work.

**Do not proceed if**

- The video is over three minutes.
- The live URL is down.
- The caveat is missing.
- The submission folder is incomplete.

---

## Phase log template

Copy this into `docs/PHASE_LOG.md` for each phase.

```
## Phase <n>. <name>

- Date:
- Owner:
- Sub-agents:
- Goal:
- What changed:
- Checks run:
- Check output:
- Council verdict:
- Issues found:
- Fixes:
- Remaining risk:
- Next action:
```
