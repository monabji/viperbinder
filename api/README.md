# ViperBinder API

FastAPI + Mangum. The same module serves local uvicorn and the AWS Lambda
Function URL. It reads `data/candidates.json` and `data/cross_reactivity.json`;
it never runs design or folding.

## Run locally

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r api/requirements.txt
.venv/bin/uvicorn api.app:app --reload --port 8000
```

Open http://127.0.0.1:8000/docs for the generated OpenAPI UI.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness, candidate count, shortlist backend |
| GET | `/meta` | weights, thresholds, counts, caveat |
| GET | `/targets` | three species, five targets, structures, hotspots, candidate counts |
| GET | `/candidates` | ranked list with filters and sorting |
| GET | `/candidate/{id}` | one candidate plus its cross-reactivity row |
| GET | `/cross_reactivity` | the 11-column matrix |
| POST | `/shortlist` | store up to ten candidate ids; returns a share id |
| GET | `/shortlist/{id}` | read a stored shortlist |

Query parameters for `/candidates`:

| Name | Type | Notes |
|---|---|---|
| `target` | string | target id; unknown id returns 404 |
| `sort` | enum | `final`, `binding`, `stability`, `coverage`, `plddt`, `area`, `length` |
| `min_binding` | 0–1 | component score floor |
| `max_length` | 10–300 | residues |
| `max_cysteines` | 0–20 | |
| `min_coverage` | 0–1 | component coverage score (relative to the measured cognate score across the non-cognate panel columns; see `data/methods.md`) |
| `limit` | 1–200 | default 100 |

## Examples

```bash
curl -s localhost:8000/health
curl -s "localhost:8000/candidates?target=daboia_pla2&sort=binding&limit=5"
curl -s localhost:8000/candidate/VB-001
curl -s -X POST localhost:8000/shortlist \
  -H 'content-type: application/json' \
  -d '{"candidate_ids":["VB-001","VB-002","VB-003"]}'
curl -s localhost:8000/shortlist/<id>
```

## Storage

- `SHORTLIST_TABLE` unset: in-process dict (tests, local demo). Not durable.
- `SHORTLIST_TABLE` set: DynamoDB table with partition key `id` (String),
  on-demand billing. The Lambda role needs `dynamodb:PutItem` and
  `dynamodb:GetItem` on that table.

The record shape is `{"id": "...", "candidate_ids": [...], "created_at": "..."}`.
The browser also keeps the shortlist in `localStorage` and in the URL fragment,
so the static site works without the API.

## Validation and CORS

- Candidate ids are checked against the exported atlas before a shortlist is
  written. Unknown ids return 422.
- More than ten ids returns 422 (Pydantic `max_length`).
- Duplicate ids are removed while preserving order.
- CORS defaults to `*` for the demo. Set `ALLOWED_ORIGINS` to the CloudFront
  domain after testing, as required by the PRD.

## Tests

```bash
.venv/bin/pytest -q api/test_api.py
```

The tests use the real `data/candidates.json`; they fail loudly if the export is
missing or malformed.

## Lambda

The container is built from `Dockerfile` (AWS Lambda Python 3.11 base) and
exported as `app.handler`. Memory 1024 MB, timeout 30 s, Function URL auth
NONE for the judged demo. `deploy.sh` creates everything.
