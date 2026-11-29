# Demo video script

Target length: 2:40. Narration voice: en-IN (Indian English). Record the live
app if a deployed URL exists; otherwise record the local production build and
label it on screen. The caveat must appear on screen and in the narration.

## 0:00–0:22 — The problem

**Visual:** the atlas hero, then a slow pan to the caveat strip.

**Narration:**
"Snakebite kills tens of thousands of people in India every year. Russell's viper and the saw-scaled viper cause bleeding and clotting damage. Today's antivenom is made from animal plasma. It works unevenly, can cause serum reactions, and needs a cold chain."

## 0:22–0:38 — The idea

**Visual:** target selector; hover the three species.

**Narration:**
"ViperBinder is a ranked atlas of small protein binders against five Indian viper toxins. The output is a shortlist for laboratory testing, not a medicine."

## 0:38–1:05 — The pipeline

**Visual:** the Methods view; scroll the design and scoring sections.

**Narration:**
"Five targets with real structures or labelled AlphaFold models. A surface hotspot set for each. Six stable scaffolds are docked to the hotspots, ProteinMPNN redesigns the interface, and Boltz-2 predicts each complex. Every candidate carries pLDDT, interface confidence, buried area and developability scores."

## 1:05–1:50 — The app

**Visual:** select the Russell's viper PLA2; sort by binding; open the top candidate; rotate the structure; scroll the metrics; hover the heatmap; add to shortlist.

**Narration:**
"Pick a toxin. The ledger re-ranks. Open a candidate to see the predicted complex, the sequence, and the eleven-column cross-reactivity matrix. Each score is component-level: interface, stability, coverage. Add candidates to a shortlist, copy a share link, or print the comparison report."

## 1:50–2:15 — The India story and cross-reactivity

**Visual:** the heatmap; switch columns; show the three species.

**Narration:**
"The matrix asks a practical question: if a binder works on one viper toxin, does it recognise its relatives? That is what a field shortlist needs. The candidates are small, cysteine-poor domains that are cheap to express."

## 2:15–2:32 — The caveat

**Visual:** the caveat banner and the Methods limits section.

**Narration:**
"These are computational candidates. None has been synthesised or tested. The predicted interface confidence is low to moderate, and the app says so instead of hiding it. The next step is synthesis and a binding assay."

## 2:32–2:45 — The build

**Visual:** closing title over the atlas.

**Narration:**
"The atlas is a static site on S3 and CloudFront, with a FastAPI Lambda for shortlists and filters. The design run is offline and reproducible. ViperBinder: a first shortlist for antivenom research."

## On-screen title cards

1. "ViperBinder — a ranked binder atlas for Indian viper venoms"
2. "Computational candidates only. Not a therapeutic. Laboratory validation required."
3. "Round 1 · Campus to Cloud Hackathon · AWS"

## Recording

- Viewport 1440×900 at 30 fps, browser zoom 100%.
- Use the real exported data; do not show placeholder values.
- Keep the caveat in the first 10 seconds and the last 15 seconds.
- If the live URL is unavailable, open with a small caption "local production build" and say "local build" once.
