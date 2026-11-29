# ViperBinder PRD
### Round 1 submission, Campus to Cloud Hackathon sponsored by AWS

**Version:** 1.0  
**Date:** 29 November 2026  
**Owner:** [Your name]  
**Deadline:** 30 November 2026, 11:59 PM IST  
**Live URL:** to be added after deployment  
**Repository:** to be added after the first commit

---

## 1. Summary

ViperBinder is a web app that presents a ranked atlas of computationally designed protein binders against toxins in Indian viper venoms. A researcher picks a snake species, a toxin and an objective. The app shows candidate binders with predicted binding confidence, stability, developability and cross-reactivity across related toxins. The researcher can compare candidates, save a shortlist and download a design report.

Round 1 ships a working atlas built from one offline design run. It does not run generative design live on AWS. The app is a research tool, not a proven therapeutic.

**One-line pitch.** A ranked, cross-reactive binder atlas for Indian viper venoms, built to shorten the first step of antivenom research.

---

## 2. Problem

Snakebite is a neglected tropical disease with a high burden in India. The cited surveillance study records 7,094 bites and 0.33 deaths per 100,000 people. The true burden is higher because many bites are unreported.

Current antivenom is made from the plasma of immunized animals. It works poorly against some toxins, can cause serum reactions, and depends on a cold chain. Viper venoms are a major cause of bleeding and clotting damage. Russell's viper and saw-scaled viper are two important species.

Recent work used de novo protein design to make small binders against elapid three-finger toxins. Viper venoms have received less computational attention. There is no public, ranked, cross-reactive binder atlas for Indian viper toxins.

The gap is not a lack of design tools. The gap is a curated, comparable, filterable set of candidates with the evidence and the caveats in one place.

---

## 3. Users

**Primary user.** A structural biology or antivenom R&D group. They want a shortlist of binder candidates for synthesis and binding assays. They care about target choice, binding confidence, stability, expression and cross-reactivity.

**Secondary user.** A hackathon judge or reviewer. They want to understand the problem, the pipeline, the evidence and the limits in under three minutes.

**Not a user.** Patients, clinicians or the public. The app does not give medical advice, treatment guidance or a claim of efficacy.

---

## 4. Goals and non-goals

### Goals

1. Ship a live AWS URL that works on a phone.
2. Cover three viper species and five toxin targets.
3. Show 30 ranked candidates from one reproducible design run.
4. Show a cross-reactivity matrix across six to ten toxin homologs.
5. Make the caveat impossible to miss.
6. Explain the pipeline and the data sources in plain language.
7. Stay inside the AWS Free plan and a $5 event budget.

### Non-goals

1. No wet-lab validation.
2. No claim of neutralization or efficacy.
3. No live GPU design run on AWS.
4. No clinical decision support.
5. No venom production, toxin enhancement or gain-of-function work.
6. No login, payments or user profiles.

---

## 5. Product overview

### Screens

1. **Home and target selector.** Species, toxin and objective weights.
2. **Candidate table.** Rank, ID, target, binding score, stability score, coverage, length.
3. **Candidate detail.** Structure viewer, sequence, metric cards, cross-reactivity heatmap, method notes.
4. **Shortlist.** Compare up to three candidates and download a report.
5. **Methods.** Pipeline, filters, data sources, limitations and safety statement.

### Core interaction

The user selects a target and presses **Rank candidates**. The app returns a sorted table. The user opens a candidate, inspects the structure and the evidence, and adds it to a shortlist. The shortlist produces a shareable link and a PDF.

### What makes it different

- It is specific to Indian viper venoms.
- It shows cross-reactivity, not just one target.
- It exposes the component scores and the filters.
- It states the computational limits.

---

## 6. Round 1 scope

| Priority | Requirement | Ship in Round 1 |
|---|---|---|
| P0 | Three species, five toxins, 30 candidates, live URL, table, detail, heatmap, methods, caveat | Yes |
| P0 | Static candidate JSON, PDB structures, reproducible pipeline | Yes |
| P1 | Shortlist save and share, PDF report, weight sliders | Yes if time |
| P1 | Six to ten homologs in the cross-reactivity matrix | Yes |
| P2 | More toxins, more candidates, live scoring API, user accounts | No |
| P2 | Wet-lab protocol, efficacy claim, clinical use | No |

If time is short, cut the shortlist and the PDF first. Keep the target selector, the table, the detail view, the heatmap, the methods page and the live URL.

---

## 7. User stories and acceptance criteria

### Story 1. Choose a target

As a researcher, I want to choose a viper species and toxin, so I can focus on the target I care about.

**Acceptance criteria**

- The selector lists three species and five toxins.
- Each target shows the species, toxin family, structure source and hotspot count.
- Changing the target updates the candidate table.
- The app works on a 390 px wide phone.

### Story 2. Rank candidates

As a researcher, I want to rank candidates by binding, stability and coverage, so I can build a shortlist.

**Acceptance criteria**

- The table shows rank, candidate ID, target, binding score, stability score, coverage and length.
- The user can sort by each score.
- The weights are visible and editable.
- The final score is the weighted sum of the component scores.
- The table loads in under two seconds on a 4G connection.

### Story 3. Inspect a candidate

As a reviewer, I want to see the structure and the evidence for a candidate, so I can judge whether the ranking is credible.

**Acceptance criteria**

- The detail view shows a 3D structure.
- It shows the sequence, length, pLDDT, ipTM or ipSAE, interface area, net charge and cysteine count.
- It shows the cross-reactivity heatmap.
- It shows the method that produced the candidate.
- It shows the caveat.

### Story 4. Save a shortlist

As a researcher, I want to save and share a shortlist, so my team can discuss it.

**Acceptance criteria**

- The user can add and remove candidates.
- The shortlist holds up to ten candidates.
- The app produces a shareable link.
- The link works without a login.
- The shortlist persists in DynamoDB.

### Story 5. Understand the limits

As a skeptical judge, I want to see the methods and the caveats, so I can trust the work.

**Acceptance criteria**

- The methods page lists the tools, versions and filters.
- It lists the data sources and the access dates.
- It states that the candidates are computational and untested.
- It states that the app is not a clinical tool.
- It includes a safety statement.

---

## 8. Functional requirements

| ID | Priority | Requirement | Acceptance |
|---|---|---|---|
| FR-01 | P0 | Target selector | Three species, five toxins, structure source visible |
| FR-02 | P0 | Candidate table | 30 candidates, sortable, responsive |
| FR-03 | P0 | Candidate detail | Structure, sequence, metrics, heatmap |
| FR-04 | P0 | Weighted ranking | Binding 60, stability 25, coverage 15 by default |
| FR-05 | P0 | Methods page | Tools, data, filters, caveats, safety |
| FR-06 | P0 | Caveat banner | Visible on every screen |
| FR-07 | P1 | Shortlist | Add, remove, share link |
| FR-08 | P1 | PDF report | Target, candidate, scores, sequence, structure image, caveat |
| FR-09 | P1 | Filters | Min binding, max length, max cysteines, min coverage |
| FR-10 | P2 | Live scoring | Not in Round 1 |
| FR-11 | P2 | User accounts | Not in Round 1 |

---

## 9. Data requirements

### Targets

Create `data/targets.json`. Each record:

- Species.
- Toxin family.
- Structure source and accession.
- Structure file path.
- Hotspot residues.
- Why those hotspots.
- Date accessed.

### Candidates

Create `data/candidates.json`. Each record:

- Candidate ID.
- Target ID.
- Sequence.
- Length.
- Metrics: pLDDT, ipTM, ipSAE, interface area, net charge, cysteine count, ESM-2 likelihood.
- Cross-reactivity scores.
- Structure path.
- Status: candidate, shortlisted, rejected.

### Structures

Store PDB files in `structures/`. Use the same coordinate frame for the toxin. Keep the file size small.

### Sources

Create `data/sources.md`. List every source, link and access date. Include the PDB, AlphaFold DB, UniProt and the papers used for hotspots and toxin biology.

### Data rules

- Every number has a source or a pipeline output.
- Every target has a structure and a reason for the hotspots.
- Every candidate has a complete metric record.
- No patient data.
- No unpublished sequences from other groups without permission.

---

## 10. Design and scoring pipeline

### Design run

This happens offline on a local GPU or Google Colab. It is not part of the AWS app.

1. Pick five toxin targets with structures.
2. Choose hotspots on each target.
3. Generate 200 to 500 backbones with RFdiffusion or BoltzGen.
4. Design four to eight sequences per backbone with ProteinMPNN or SolubleMPNN.
5. Fold the binder alone and in complex with ESMFold.
6. Fold the top 50 complexes with Boltz-2.
7. Filter and export.

### Filters

| Filter | Threshold | Reason |
|---|---|---|
| Binder pLDDT | 80 or higher | Fold confidence |
| Complex ipSAE or ipTM | 0.60 or higher | Interface confidence |
| Interface area | 500 Å² or higher | Enough contact |
| Cysteines | 4 or fewer | Folding and expression risk |
| Net charge | -8 to +4 | Solubility and nucleic acid binding |
| Long repeats | None over 6 residues | Synthesis and aggregation risk |

### Scoring

**Binding score.** Normalize ipSAE, ipTM and interface area to 0 to 1. Average them.

**Stability score.** Combine binder pLDDT, ESM-2 likelihood, net charge penalty and cysteine penalty.

**Coverage score.** Fraction of homologs above the binding threshold.

**Final score.** 0.60 × binding + 0.25 × stability + 0.15 × coverage.

Show every component. Do not show only the final score.

### Cross-reactivity

Run the top 30 candidates against six to ten homologs. Build a matrix with one row per candidate and one column per toxin. Use the same scoring method for every pair. The matrix is the main research artifact.

### Reproducibility

Record the exact commands, tool versions, model weights, random seeds and hardware in `pipeline/README.md`. A reviewer should be able to rerun the pipeline on the same inputs.

---

## 11. UI requirements

### Visual direction

A field notebook or research console. Warm, serious, not a generic dashboard.

**Palette**

- Bone: `#F1EADF`
- Ink: `#101A16`
- Viper green: `#6C8A5A`
- Rust: `#B5452A`
- Amber: `#D9A441`

**Type**

- Display: Instrument Serif or Fraunces.
- Body: IBM Plex Sans.
- Metrics: IBM Plex Mono.

### Layout

1. Header with ViperBinder, Methods and Data links.
2. Hero with the headline and the caveat banner.
3. Target selector and weight panel.
4. Candidate table.
5. Detail panel with structure and heatmap.
6. Shortlist and report.
7. Methods and sources.
8. Footer with the safety statement.

### Components

- Target card.
- Weight sliders.
- Sortable table.
- Structure viewer using 3Dmol.js or Mol*.
- Metric card grid.
- Cross-reactivity heatmap with a legend.
- Shortlist drawer.
- PDF report.
- Empty, loading and error states.

### Responsive behavior

- Desktop: two columns. Table and detail side by side.
- Tablet: table above detail.
- Phone: table becomes cards. Detail opens full screen.

### Accessibility

- Labels for every control.
- Keyboard navigation for the table and the drawer.
- Contrast ratio of at least 4.5:1 for body text.
- No color-only meaning in the heatmap. Add numbers and a legend.

---

## 12. AWS architecture

```
Offline GPU run
  RFdiffusion or BoltzGen
  ProteinMPNN
  ESMFold or Boltz-2
  scoring script
        |
        v
S3  ->  candidate JSON, PDB files, static site
        |
CloudFront  ->  browser
        |
Lambda Function URL  ->  filter and shortlist API
        |
DynamoDB  ->  shortlists
```

### Services

| Service | Use | Free tier note |
|---|---|---|
| S3 | Static site, JSON, structures | A few MB, credit-funded |
| CloudFront | HTTPS and global delivery | 1 TB and 10M requests always free |
| Lambda | API for filter and shortlist | 1M requests and 400k GB-s always free |
| DynamoDB | Shortlists | 25 GB always free |
| CloudWatch | Logs and alarms | 10 metrics and 10 alarms free |
| EventBridge | Optional weekly refresh | 14M invocations always free |

### Constraints

- No GPU on AWS. The design run is offline.
- No RDS, NAT Gateway, Textract or Bedrock.
- Lambda memory 1024 MB, timeout 30 seconds.
- Function URL auth type NONE for the demo.
- CORS restricted to the CloudFront domain after testing.
- Budget alarm at $20 before the first deploy.

### API

- `GET /candidates?target=...&sort=...`
- `GET /candidate/{id}`
- `POST /shortlist`
- `GET /shortlist/{id}`

### Cost

At demo volume, the cost is close to zero. S3 storage is a few megabytes. Lambda and DynamoDB sit inside the always-free limits. CloudFront covers the traffic. The GPU run happens outside AWS.

---

## 13. Non-functional requirements

| Area | Requirement |
|---|---|
| Performance | First load under 2 seconds on 4G. Table under 1 second after load. |
| Availability | The live URL stays up through Demo Day. |
| Cost | Under $5 for the event. |
| Security | No secrets in the repo. No personal data. Public read-only data. |
| Privacy | No login. No tracking beyond basic CloudWatch logs. |
| Accessibility | Keyboard access, labels, contrast, mobile layout. |
| Safety | Clear computational caveat. No clinical claim. No venom production guidance. |
| Reproducibility | Pipeline commands and versions recorded. |
| Maintainability | Separate data, pipeline, API and web folders. |

---

## 14. Round 1 deliverables

### Live prototype

- AWS URL on CloudFront.
- Works on mobile data.
- Candidate table, detail, heatmap and methods page.
- Caveat visible.

### Idea brief

One to two pages:

- Problem and evidence.
- Who it helps.
- How the app works.
- What is new.
- What the Round 1 build proves.
- What the next step is.

### Build summary

One to two pages:

- AWS services and why.
- The offline GPU design run.
- The scoring and filters.
- The data sources.
- The limitations.

### Code repository

Public repository with:

- `README.md`.
- `data/`.
- `pipeline/`.
- `api/`.
- `web/`.
- `Dockerfile`.
- `deploy.sh`.
- `LICENSE`.

### Demo video

Under three minutes. Script in section 15.

### Google Drive folder

```
ViperBinder_Round1/
  01_Idea_Brief.pdf
  02_Build_Summary.pdf
  03_Demo_Video.mp4
  04_Repository_Link.txt
  05_Live_URL.txt
  06_Data_and_Methods/
```

The team leader submits the folder link.

---

## 15. Demo script

**0:00 to 0:25. The problem.**

"Snakebite kills thousands of people in India. Russell's viper and saw-scaled viper cause bleeding and clotting damage. The current antivenom is made from animal plasma. It works poorly against some toxins and can cause side effects."

**0:25 to 0:50. The idea.**

"We use de novo protein design to make small, stable proteins that bind specific viper toxins. The output is a ranked shortlist for laboratory testing."

**0:50 to 1:30. The pipeline.**

"Five toxin targets. RFdiffusion or BoltzGen for the backbone. ProteinMPNN for the sequence. ESMFold and Boltz-2 for the complex. Filters for confidence, stability and developability."

**1:30 to 2:10. The app.**

Pick a toxin. Show the table. Open the top candidate. Show the structure, the binding score, the stability score and the cross-reactivity heatmap.

**2:10 to 2:40. The India story.**

"These are Indian viper toxins. The binders are small, stable and cheap to make. If one works, it could be a building block for a next-generation antivenom."

**2:40 to 3:00. The caveat.**

"These are computational candidates. They need laboratory validation. The app shows the uncertainty instead of hiding it."

---

## 16. Timeline

Relative to the start of the build.

| Phase | Time | Output |
|---|---|---|
| Targets and data | 0 to 2 hours | Five targets, structures, hotspots, sources |
| Design run | 2 to 8 hours | 200 to 500 backbones and sequences |
| Complex prediction | 8 to 12 hours | Top 50 complexes with metrics |
| Scoring and export | 12 to 14 hours | `candidates.json`, PDB files |
| UI | 14 to 19 hours | Target selector, table, detail, heatmap |
| API and AWS | 19 to 23 hours | Live URL, Lambda, S3, CloudFront, DynamoDB |
| Test and report | 23 to 26 hours | Mobile test, methods page, PDF |
| Video and brief | 26 to 29 hours | 3-minute video, idea brief, build summary |
| Submit | 29 to 30 hours | Drive folder and portal submission |

Submit by 6:00 PM IST on 30 November. Do not wait for 11:59 PM.

---

## 17. Success metrics

| Metric | Target |
|---|---|
| Targets | 5 |
| Species | 3 |
| Candidates | 30 |
| Homologs in the matrix | 6 to 10 |
| Live URL uptime | Through Demo Day |
| First load on 4G | Under 2 seconds |
| Mobile layout | Works at 390 px |
| Demo length | Under 3 minutes |
| AWS cost | Under $5 |
| Caveat visibility | On every screen |

---

## 18. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Design run fails or runs out of GPU time | Medium | High | Start with 100 designs. Use ESMFold first. Keep a backup library. |
| Candidates do not look plausible | Medium | High | Show multiple scores. Use the best run. Do not overclaim. |
| No wet-lab validation | Certain | Medium | State it clearly. Call them candidates. |
| Toxin isoforms vary | High | Medium | Build a cross-reactivity matrix. Do not claim universal coverage. |
| Time runs out | Medium | High | Cut the shortlist and PDF first. Keep the table and the detail view. |
| AWS cold start | Medium | Low | Use 1024 MB memory. Warm the function before the demo. Cache the JSON. |
| Biosecurity concern | Low | High | Focus on binding and neutralization. No venom production. Add a safety statement. |
| Judge asks for efficacy | High | Medium | Say the next step is synthesis and a binding assay. Do not overclaim. |

---

## 19. Open questions

1. Which five toxins have the best structures and the clearest role in Indian viper envenoming?
2. Do we have a GPU or Colab budget for the design run?
3. Which three species do we feature: Daboia russelii, Echis carinatus and one more?
4. Do we have a local collaborator who can review the target choices?
5. Do we include the shortlist and PDF in Round 1, or cut them for time?

---

## 20. Definition of done

- [ ] Live CloudFront URL works on mobile data.
- [ ] Three species and five toxins are selectable.
- [ ] 30 candidates are ranked and filterable.
- [ ] Candidate detail shows structure, sequence, metrics and heatmap.
- [ ] Methods page lists tools, data, filters and limitations.
- [ ] Caveat banner is visible on every screen.
- [ ] Code repository is public and has a README.
- [ ] Idea brief is written.
- [ ] Build summary is written.
- [ ] Demo video is under three minutes.
- [ ] Google Drive folder is complete.
- [ ] Team leader submits before 6:00 PM IST on 30 November.

---

## Appendix A. Candidate schema

```json
{
  "id": "VB-001",
  "target_id": "daboia_svmp",
  "sequence": "MK...",
  "length": 78,
  "metrics": {
    "plddt": 91.2,
    "iptm": 0.82,
    "ipsae": 0.71,
    "interface_area": 842,
    "net_charge": -2.1,
    "cysteines": 2,
    "esm2_likelihood": -1.84
  },
  "cross_reactivity": {
    "daboia_svmp": 0.71,
    "daboia_pla2": 0.44,
    "echis_echistatin": 0.38
  },
  "structure_path": "structures/VB-001.pdb",
  "status": "candidate"
}
```

The values above are placeholders. Replace them with real pipeline outputs.

## Appendix B. Safety statement

ViperBinder is a computational research tool. It ranks protein candidates for laboratory testing. It does not provide a therapeutic, a dose, a treatment plan or a clinical recommendation. It does not include instructions for venom production, toxin enhancement or gain-of-function work. Any wet-lab follow-up requires institutional biosafety review and the relevant permits.
