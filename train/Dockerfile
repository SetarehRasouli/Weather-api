FROM docker.arvancloud.ir/python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .


ARG PIP_INDEX_URL=https://mirror-pypi.runflare.com/simple