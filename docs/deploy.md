# Deployment note

## Status

**Prepared, not executed.** This build machine has no AWS CLI and no AWS
credentials (checked 2026-11-29). `aws --version` returns "command not found" and
`aws sts get-caller-identity` cannot run. A live CloudFront URL therefore cannot
be created here.

The deliverables that do not need credentials are complete:

- `Dockerfile` — AWS Lambda Python 3.11 base image, `app.handler`.
- `deploy.sh` — idempotent S3 + CloudFront + Lambda Function URL + DynamoDB +
  budget + alarms. Syntax checked with `bash -n`.
- `api/app.py` — tested locally with pytest (real export) and uvicorn.
- `web/` — static app, tested in Chromium at 390 px and 1440 px.
- `submission/05_Live_URL.txt` — placeholder that `deploy.sh` fills.

## What the team leader must do

```bash
# 1. Configure an account with permission to create the resources below.
aws configure

# 2. Create the $20 budget alarm first (the PRD requires it before deploy).
export VB_ALERT_EMAIL=you@example.com
# follow the command printed by deploy.sh, then:
export VB_BUDGET_CONFIRMED=1

# 3. Deploy.
./deploy.sh
```

`deploy.sh` prints the live URL and the API health URL, writes
`submission/05_Live_URL.txt` and `docs/deploy.md`, and updates
`web/config.js` with the Function URL.

## Resources created

| Resource | Name / setting |
|---|---|
| S3 bucket | `viperbinder-<account>-<region>`, private, OAC only |
| CloudFront | PriceClass_100, HTTPS redirect, SPA 403 → index.html |
| Lambda | container image, 1024 MB, 30 s, Function URL auth NONE |
| DynamoDB | `viperbinder-shortlists`, partition key `id`, on-demand |
| CloudWatch | Lambda Errors, CloudFront 5xxErrorRate |
| Budgets | $20 monthly, 80% actual / 100% forecasted email |
| SNS | `viperbinder-alerts` for budget and alarm email |

## Verification after deploy

```bash
API=$(jq -r .FunctionUrl <(aws lambda get-function-url-config --function-name viperbinder-api))
curl -s "$API/health"
curl -s "$API/candidates?target=daboia_pla2&limit=3" | head
curl -s -X POST "$API/shortlist" -H 'content-type: application/json' \
  -d '{"candidate_ids":["VB-001","VB-002"]}'
curl -sI https://<distribution>.cloudfront.net/index.html
```

Then open the CloudFront URL on mobile data (not the local network), check the
console, and run the 390 px layout.

## Cost

S3 stores a few MB; CloudFront is inside the always-free 1 TB / 10M requests;
Lambda is inside 1M requests and 400k GB-s; DynamoDB is inside 25 GB. The design
run is offline. Expected event cost: under $1. The $20 budget alarm is a
guardrail, not an expected spend.

## CORS

`ALLOWED_ORIGINS=*` for the judged demo. After testing, set it to the CloudFront
domain and update the Lambda environment:

```bash
aws lambda update-function-configuration --function-name viperbinder-api \
  --environment "Variables={DATA_DIR=/var/task/data,SHORTLIST_TABLE=viperbinder-shortlists,ALLOWED_ORIGINS=https://<distribution>.cloudfront.net,AWS_REGION=ap-south-1}"
```
