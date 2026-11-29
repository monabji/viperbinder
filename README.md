# ViperBinder

A ranked atlas of computationally designed binder candidates against toxins in
Indian viper venoms. Round 1 submission for the Campus to Cloud Hackathon
(sponsored by AWS), Techfest 2026–27.

**Live URL:** pending AWS credentials; see `docs/deploy.md` and `submission/05_Live_URL.txt`.
**Repository:** https://github.com/monabji/viperbinder

> ViperBinder is a computational research tool. It ranks protein candidates for
> laboratory testing. It does not provide a therapeutic, a dose, a treatment plan
> or a clinical recommendation. It does not include instructions for venom
> production, toxin enhancement or gain-of-function work. Any wet-lab follow-up
> requires institutional biosafety review and the relevant permits.

## What it does

- Three species: *Daboia russelii*, *Echis carinatus*, *Craspedocephalus gramineus*.
- Five toxins: Russell's viper PLA2, saw-scaled viper ecarin and PLA2, bamboo pit
  viper PLA2 and trigramin.
- 30 ranked candidates with predicted interface scores, stability and cross-reactivity
  across a panel of eleven viper toxins.
- Candidate detail: predicted complex, sequence, metrics, heatmap, method notes.
- Shortlist, share link, printable comparison report.
- Methods and data views with every source and access date.

## Run it

```bash
# static app (no build step)
python -m http.server 8080     # from the repository root
# open http://127.0.0.1:8080/web/

# API
.venv/bin/uvicorn api.app:app --reload --port 8000
curl -s localhost:8000/health
```

The atlas reads `data/candidates.json`. If it is missing, run the pipeline:

```bash
python pipeline/fetch_structures.py
python pipeline/fetch_scaffolds.py
python pipeline/prepare_targets.py
python pipeline/dock.py
python pipeline/design_mpnn.py
python pipeline/fold_boltz.py
python pipeline/esm_likelihood.py
python pipeline/score.py
python pipeline/validate.py
```

Full environment and versions: `pipeline/README.md`. The design run is offline;
AWS serves static data and a small shortlist API.

## Layout

```
data/         targets, candidates, cross-reactivity, sources, schema, methods
structures/   cleaned toxin structures, scaffolds, candidate complexes, images
pipeline/     fetch, dock, design, fold, score, validate
runs/         dated design run: poses, sequences, predicted complexes, logs
api/          FastAPI + Mangum Lambda handler, tests
web/          static atlas (HTML/CSS/JS, 3Dmol.js)
docs/         decisions, deploy note, screenshots, phase log
submission/   idea brief, build summary, demo assets, Drive structure
Dockerfile    Lambda container image
deploy.sh     S3 + CloudFront + Lambda + DynamoDB + alarms
```

## Limits

The design step is hotspot-guided scaffold docking plus ProteinMPNN, not
RFdiffusion; the 8 GB GPU could not run the diffusion or ESMFold stack. The
predicted interface confidence of the current set is low to moderate. The
cross-reactivity matrix uses one measured Boltz prediction per candidate and a
homology transfer for the other columns. These limits are stated in the app, in
`data/methods.md` and in `docs/DECISIONS.md`.

## License

MIT. See `LICENSE`.
