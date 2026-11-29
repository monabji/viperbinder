#!/usr/bin/env bash
# Deploy ViperBinder to AWS: S3 + CloudFront + Lambda Function URL + DynamoDB.
#
# Prerequisites:
#   - AWS CLI v2 configured with an account that can create the resources below
#   - Docker
#   - VB_ALERT_EMAIL set (budget and alarm notifications)
#   - VB_BUDGET_CONFIRMED=1 after the $20 budget alarm exists
#
# The script is idempotent: existing resources are reused. It never prints a
# secret. Region defaults to ap-south-1.
#
# This script has NOT been executed in the build environment because no AWS
# credentials were available. See docs/DECISIONS.md.

set -euo pipefail

STACK="${STACK:-viperbinder}"
REGION="${AWS_REGION:-ap-south-1}"
BUDGET_USD="${BUDGET_USD:-20}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

need() { command -v "$1" >/dev/null 2>&1 || { echo "missing: $1" >&2; exit 1; }; }
need aws
need docker
need jq

ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
BUCKET="${STACK}-${ACCOUNT}-${REGION}"
TABLE="${STACK}-shortlists"
ECR="${STACK}-api"
ROLE="${STACK}-lambda-role"
FN="${STACK}-api"
OAC_NAME="${STACK}-oac"
TOPIC="${STACK}-alerts"

echo "account ${ACCOUNT} · region ${REGION} · bucket ${BUCKET}"

# --------------------------------------------------------- 1. alerts topic
TOPIC_ARN="$(aws sns create-topic --name "$TOPIC" --region "$REGION" --query TopicArn --output text)"
if [ -n "${VB_ALERT_EMAIL:-}" ]; then
  aws sns subscribe --topic-arn "$TOPIC_ARN" --protocol email \
    --notification-endpoint "$VB_ALERT_EMAIL" --region "$REGION" >/dev/null || true
fi
echo "topic ${TOPIC_ARN}"

# ---------------------------------------------------------------- 2. budget
# The PRD requires the $20 alarm before the first deploy. Create and verify it
# here rather than trusting a flag.
BUDGET_NAME="${STACK}-${BUDGET_USD}"
if ! aws budgets describe-budget --account-id "$ACCOUNT" --budget-name "$BUDGET_NAME" >/dev/null 2>&1; then
  if [ -z "${VB_ALERT_EMAIL:-}" ]; then
    echo "ERROR: set VB_ALERT_EMAIL so the budget alarm can be created." >&2
    echo "       The PRD requires the \$${BUDGET_USD} alarm before deployment." >&2
    exit 2
  fi
  cat > /tmp/viperbinder-budget.json <<BUDGET
{"BudgetName":"${BUDGET_NAME}",
 "BudgetLimit":{"Amount":"${BUDGET_USD}","Unit":"USD"},
 "TimeUnit":"MONTHLY","BudgetType":"COST"}
BUDGET
  cat > /tmp/viperbinder-budget-notify.json <<NOTIFY
[{"Notification":{"NotificationType":"ACTUAL","ComparisonOperator":"GREATER_THAN",
   "Threshold":80,"ThresholdType":"PERCENTAGE","Destination":"${TOPIC_ARN}"},
  "Subscribers":[{"SubscriptionType":"EMAIL","Address":"${VB_ALERT_EMAIL}"}]},
 {"Notification":{"NotificationType":"FORECASTED","ComparisonOperator":"GREATER_THAN",
   "Threshold":100,"ThresholdType":"PERCENTAGE","Destination":"${TOPIC_ARN}"},
  "Subscribers":[{"SubscriptionType":"EMAIL","Address":"${VB_ALERT_EMAIL}"}]}]
NOTIFY
  aws budgets create-budget --account-id "$ACCOUNT" \
    --budget file:///tmp/viperbinder-budget.json \
    --notifications-with-subscribers file:///tmp/viperbinder-budget-notify.json >/dev/null
  echo "created budget ${BUDGET_NAME} (${BUDGET_USD} USD/month)"
fi
if ! aws budgets describe-budget --account-id "$ACCOUNT" --budget-name "$BUDGET_NAME" >/dev/null 2>&1; then
  echo "ERROR: budget ${BUDGET_NAME} could not be verified; refusing to deploy." >&2
  exit 2
fi
if [ "${VB_BUDGET_CONFIRMED:-0}" != "1" ]; then
  echo "Budget verified. Set VB_BUDGET_CONFIRMED=1 to acknowledge and continue." >&2
  exit 2
fi

# -------------------------------------------------------------- 3. dynamodb
aws dynamodb describe-table --table-name "$TABLE" --region "$REGION" >/dev/null 2>&1 || \
  aws dynamodb create-table --table-name "$TABLE" --region "$REGION" \
    --attribute-definitions AttributeName=id,AttributeType=S \
    --key-schema AttributeName=id,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST >/dev/null
aws dynamodb update-time-to-live --table-name "$TABLE" --region "$REGION" \
  --time-to-live-specification Enabled=true,AttributeName=expires_at >/dev/null 2>&1 || true
echo "table ${TABLE}"

# ------------------------------------------------------------------- 4. iam
if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" --assume-role-policy-document '{
    "Version":"2012-10-17",
    "Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},
                  "Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name "$ROLE" \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
fi
cat > /tmp/viperbinder-policy.json <<EOF
{"Version":"2012-10-17","Statement":[
  {"Effect":"Allow","Action":["dynamodb:PutItem","dynamodb:GetItem"],
   "Resource":"arn:aws:dynamodb:${REGION}:${ACCOUNT}:table/${TABLE}"}]}
EOF
aws iam put-role-policy --role-name "$ROLE" --policy-name "${STACK}-ddb" \
  --policy-document file:///tmp/viperbinder-policy.json
ROLE_ARN="arn:aws:iam::${ACCOUNT}:role/${ROLE}"

# --------------------------------------------------------------- 5. api image
aws ecr describe-repositories --repository-names "$ECR" --region "$REGION" >/dev/null 2>&1 || \
  aws ecr create-repository --repository-name "$ECR" --region "$REGION" \
    --image-scanning-configuration scanOnPush=true >/dev/null
REGISTRY="${ACCOUNT}.dkr.ecr.${REGION}.amazonaws.com"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY"
IMAGE="${REGISTRY}/${ECR}:$(date -u +%Y%m%d%H%M)"
docker build -t "$IMAGE" .
docker push "$IMAGE"
echo "image ${IMAGE}"

# ------------------------------------------------------------ 6. lambda + url
if aws lambda get-function --function-name "$FN" --region "$REGION" >/dev/null 2>&1; then
  aws lambda update-function-code --function-name "$FN" --region "$REGION" \
    --image-uri "$IMAGE" >/dev/null
  aws lambda update-function-configuration --function-name "$FN" --region "$REGION" \
    --memory-size 1024 --timeout 30 \
    --environment "Variables={DATA_DIR=/var/task/data,SHORTLIST_TABLE=${TABLE},ALLOWED_ORIGINS=*}" >/dev/null
else
  aws lambda create-function --function-name "$FN" --region "$REGION" \
    --package-type Image --code ImageUri="$IMAGE" --role "$ROLE_ARN" \
    --memory-size 1024 --timeout 30 \
    --environment "Variables={DATA_DIR=/var/task/data,SHORTLIST_TABLE=${TABLE},ALLOWED_ORIGINS=*}" >/dev/null
fi
aws lambda wait function-active --function-name "$FN" --region "$REGION"

URL_JSON="$(aws lambda get-function-url-config --function-name "$FN" --region "$REGION" 2>/dev/null || true)"
if [ -z "$URL_JSON" ]; then
  URL_JSON="$(aws lambda create-function-url-config --function-name "$FN" --region "$REGION" \
    --auth-type NONE --cors '{"AllowOrigins":["*"],"AllowMethods":["GET","POST"],"AllowHeaders":["content-type"],"MaxAge":86400}')"
  aws lambda add-permission --function-name "$FN" --region "$REGION" \
    --statement-id FunctionURLAllowPublicAccess --action lambda:InvokeFunctionUrl \
    --principal '*' --function-url-auth-type NONE >/dev/null
fi
API_URL="$(echo "$URL_JSON" | jq -r '.FunctionUrl')"
echo "function url ${API_URL}"

# ---------------------------------------------------------------- 7. s3 + cdn
if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  if [ "$REGION" = "us-east-1" ]; then
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" >/dev/null
  else
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" \
      --create-bucket-configuration LocationConstraint="$REGION" >/dev/null
  fi
fi
aws s3api put-public-access-block --bucket "$BUCKET" \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

# expose the API URL to the static app
cat > web/config.js <<EOF
window.VB_API = "${API_URL}";
EOF

aws s3 sync web/ "s3://${BUCKET}/" --delete \
  --exclude "config.js" --exclude "data/*" --exclude "structures/*" \
  --cache-control "public,max-age=300"
aws s3 cp web/index.html "s3://${BUCKET}/index.html" --cache-control "no-cache"
aws s3 cp web/config.js "s3://${BUCKET}/config.js" --cache-control "no-cache"
aws s3 sync data/ "s3://${BUCKET}/data/" --cache-control "public,max-age=300"
aws s3 sync structures/candidates/ "s3://${BUCKET}/structures/candidates/" --cache-control "public,max-age=86400"

OAC_ID="$(aws cloudfront list-origin-access-controls \
  --query "OriginAccessControlList.Items[?Name=='${OAC_NAME}'].Id | [0]" --output text)"
if [ "$OAC_ID" = "None" ] || [ -z "$OAC_ID" ]; then
  OAC_ID="$(aws cloudfront create-origin-access-control --origin-access-control-config \
    "Name=${OAC_NAME},OriginAccessControlOriginType=s3,SigningBehavior=always,SigningProtocol=sigv4" \
    --query 'OriginAccessControl.Id' --output text)"
fi

DIST_ID="$(aws cloudfront list-distributions \
  --query "DistributionList.Items[?Comment=='${STACK}'].Id | [0]" --output text)"
if [ "$DIST_ID" = "None" ] || [ -z "$DIST_ID" ]; then
  cat > /tmp/viperbinder-dist.json <<EOF
{"CallerReference":"${STACK}-$(date +%s)",
 "Comment":"${STACK}",
 "Enabled":true,
 "DefaultRootObject":"index.html",
 "Origins":{"Quantity":1,"Items":[{
   "Id":"s3-${BUCKET}",
   "DomainName":"${BUCKET}.s3.${REGION}.amazonaws.com",
   "S3OriginConfig":{"OriginAccessIdentity":""},
   "OriginAccessControlId":"${OAC_ID}"}]},
 "DefaultCacheBehavior":{
   "TargetOriginId":"s3-${BUCKET}",
   "ViewerProtocolPolicy":"redirect-to-https",
   "AllowedMethods":{"Quantity":2,"Items":["GET","HEAD"]},
   "Compress":true,
   "CachePolicyId":"658327ea-f89d-4fab-a63d-7e88639e58f6"},
 "PriceClass":"PriceClass_100"}
EOF
  DIST_ID="$(aws cloudfront create-distribution \
    --distribution-config file:///tmp/viperbinder-dist.json \
    --query 'Distribution.Id' --output text)"
fi
DIST_ARN="arn:aws:cloudfront::${ACCOUNT}:distribution/${DIST_ID}"
DIST_DOMAIN="$(aws cloudfront get-distribution --id "$DIST_ID" \
  --query 'Distribution.DomainName' --output text)"

# Restrict CORS to the site after the distribution exists (PRD section 12).
aws lambda update-function-configuration --function-name "$FN" --region "$REGION" \
  --environment "Variables={DATA_DIR=/var/task/data,SHORTLIST_TABLE=${TABLE},ALLOWED_ORIGINS=https://${DIST_DOMAIN}}" >/dev/null
aws lambda wait function-updated --function-name "$FN" --region "$REGION" || true

cat > /tmp/viperbinder-bucket-policy.json <<EOF
{"Version":"2012-10-17","Statement":[{
  "Sid":"AllowCloudFront",
  "Effect":"Allow",
  "Principal":{"Service":"cloudfront.amazonaws.com"},
  "Action":"s3:GetObject",
  "Resource":"arn:aws:s3:::${BUCKET}/*",
  "Condition":{"StringEquals":{"AWS:SourceArn":"${DIST_ARN}"}}}]}
EOF
aws s3api put-bucket-policy --bucket "$BUCKET" --policy file:///tmp/viperbinder-bucket-policy.json
aws cloudfront wait distribution-deployed --id "$DIST_ID" || true

# --------------------------------------------------------------- 8. alarms
aws cloudwatch put-metric-alarm --alarm-name "${STACK}-lambda-errors" --region "$REGION" \
  --metric-name Errors --namespace AWS/Lambda --statistic Sum --period 300 \
  --evaluation-periods 1 --threshold 1 --comparison-operator GreaterThanOrEqualToThreshold \
  --dimensions "Name=FunctionName,Value=${FN}" --alarm-actions "$TOPIC_ARN" \
  --treat-missing-data notBreaching >/dev/null
aws cloudwatch put-metric-alarm --alarm-name "${STACK}-cloudfront-5xx" --region us-east-1 \
  --metric-name 5xxErrorRate --namespace AWS/CloudFront --statistic Average --period 300 \
  --evaluation-periods 1 --threshold 5 --comparison-operator GreaterThanThreshold \
  --dimensions "Name=DistributionId,Value=${DIST_ID}" --alarm-actions "$TOPIC_ARN" \
  --treat-missing-data notBreaching >/dev/null

# --------------------------------------------------------------- 9. outputs
LIVE_URL="https://${DIST_DOMAIN}"
mkdir -p submission
echo "$LIVE_URL" > submission/05_Live_URL.txt
cat > docs/deploy.md <<EOF
# Deployment record

- Date: $(date -u +%Y-%m-%dT%H:%M:%SZ)
- Region: ${REGION}
- S3 bucket: ${BUCKET}
- CloudFront distribution: ${DIST_ID}
- Live URL: ${LIVE_URL}
- Lambda function: ${FN}
- Lambda image: ${IMAGE}
- Function URL: ${API_URL}
- DynamoDB table: ${TABLE}
- Budget: committed before deploy, ${BUDGET_USD} USD/month
- Alarms: ${STACK}-lambda-errors, ${STACK}-cloudfront-5xx

Verify:

    curl -s ${API_URL}/health
    curl -s "${API_URL}/candidates?target=daboia_pla2&limit=3" | head
    curl -sI ${LIVE_URL}/index.html
EOF

echo
echo "live: ${LIVE_URL}"
echo "api:  ${API_URL}/health"
echo "wrote docs/deploy.md and submission/05_Live_URL.txt"
