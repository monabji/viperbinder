# Verification evidence

Generated 2026-11-29 from the repository root. Commands and their actual output.

## Data validation
```
$ .venv/bin/python pipeline/validate.py
885 checks, 885 pass, 0 fail
```

## API tests (real export)
```
$ cd api && DATA_DIR=../data ../.venv/bin/pytest -q test_api.py
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
14 passed, 1 warning in 0.14s
```

## API curl transcript
```
== GET /health
{"status":"ok","generated_utc":"2026-11-29T08:38:55Z","candidates":30,"storage":"memory"}
== GET /meta
candidates 30 model boltz-2 (single-sequence mode)
caveat: Computational candidates only. No therapeutic, dose, treatment plan or clinical 
== GET /targets
3 species 5 targets
  daboia_pla2 5
  echis_ecarin 6
  echis_pla2 5
  gramineus_pla2 5
  gramineus_disintegrin 9
== GET /candidates?target=daboia_pla2&sort=binding&limit=3
count 5
  VB-011 daboia_pla2 {'binding': 0.3955, 'stability': 0.6526, 'coverage': 0.0}
  VB-001 daboia_pla2 {'binding': 0.3774, 'stability': 0.7463, 'coverage': 0.6}
  VB-010 daboia_pla2 {'binding': 0.2978, 'stability': 0.5856, 'coverage': 0.6}
== GET /candidate/VB-001
VB-001 daboia_pla2 87.7 11 matrix columns
== POST /shortlist
{"id":"gJBBnmU3-a0","candidate_ids":["VB-001","VB-002","VB-003"],"created_at":"2026-11-29T08:44:23Z","expires_at":1798533863,"storage":"memory"}
== GET /shortlist/gJBBnmU3-a0
{"id":"gJBBnmU3-a0","candidate_ids":["VB-001","VB-002","VB-003"],"created_at":"2026-11-29T08:44:23Z","expires_at":1798533863,"storage":"memory"}
== 404 invalid target
404
== 404 unknown shortlist
404
```

## Video
```
$ ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_name,width,height -of default=nw=1 submission/03_Demo_Video.mp4
codec_name=h264
width=1440
height=900
codec_name=aac
duration=140.000000
size=22028615
```

## Briefs
```
$ pdfinfo submission/01_Idea_Brief.pdf | grep Pages
Pages:           2
$ pdfinfo submission/02_Build_Summary.pdf | grep Pages
Pages:           2
```

## Deploy script syntax
```
$ bash -n deploy.sh
syntax ok
```

## Counts
```
candidates: 30
per target: {'daboia_pla2': 5, 'gramineus_disintegrin': 9, 'echis_ecarin': 6, 'echis_pla2': 5, 'gramineus_pla2': 5}
species: 3 targets: 5
homologues: 6 matrix columns: 11
folds: {'designs_folded': 43, 'designs_failed': 0, 'passed_hard_filters': 31, 'exported': 30, 'strict_interface_confidence_pass': 0, 'strict_interface_area_500_pass': 28, 'strict_absolute_coverage_pass': 0}
```

## Repository
```
$ git log --oneline
e755aa8 fix: correct homologue transfer, add six-homolog panel, harden deploy and UI
e2ddcf8 phase 6-7: deploy script, briefs, demo video and submission package
5e3432d phase 4-5: FastAPI shortlist service and field-notebook atlas UI
5bd5a5c phase 2-3: design run, Boltz fold, score and export 30 candidates
2581ce7 phase 0-1: lock targets, fetch structures, validate hotspots
$ du -sh data structures runs submission
252K	data
7.1M	structures
34M	runs
22M	submission
```
