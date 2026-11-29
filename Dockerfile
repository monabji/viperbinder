# ViperBinder API container.
# Built for AWS Lambda (container image) from the AWS-provided Python 3.11 base.
# Local equivalent: uvicorn api.app:app --port 8000

FROM public.ecr.aws/lambda/python:3.11

WORKDIR ${LAMBDA_TASK_ROOT}

COPY api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY api/app.py ./app.py
COPY data ./data
COPY structures/candidates ./structures/candidates

ENV DATA_DIR=/var/task/data \
    ALLOWED_ORIGINS=* \
    AWS_REGION=ap-south-1

CMD ["app.handler"]
