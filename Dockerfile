
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

ARG PIP_INDEX_URL=https://mirror-pypi.runflare.com/simple

COPY requirements.txt .

RUN python -m pip install \
    --no-cache-dir \
    --retries 10 \
    --timeout 120 \
    --index-url="${PIP_INDEX_URL}" \
    -r requirements.txt

COPY . .

CMD ["python", "collector.py"]
