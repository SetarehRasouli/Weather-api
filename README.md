# Weather Forecast Pipeline

[![CI](https://github.com/SetarehRasouli/Weather-api/actions/workflows/ci.yml/badge.svg)](https://github.com/SetarehRasouli/Weather-api/actions/workflows/ci.yml)


A containerized data pipeline that collects Tehran weather data, stores it in
PostgreSQL, serves it through a Django REST API, and forecasts the temperature
24 hours ahead with a scikit-learn model. The model is evaluated honestly
against a naive baseline.

## Architecture

```mermaid
flowchart LR
    OM["Open-Meteo API"] -->|every 10 min| C["collector"]
    C --> DB[("PostgreSQL")]
    API["api (Django REST)"] -->|reads| DB
    Client(["Client"]) --> API
    OMA["Open-Meteo Archive"] --> T["train (on demand)"]
    T <--> DB
    T --> M[("models volume")]
    M -->|read-only| API
```

- **collector**: polls current weather every 10 minutes (APScheduler) and backfills
  the last 2 days at startup, so downtime heals itself.
- **postgres**: `weather_records` (live data) and `historical_hourly` (training data).
- **api**: Django REST Framework, served by gunicorn.
- **train**: one-off job; downloads 5 years of hourly data, trains and saves the model.

## Quick start

```bash
cp .env.example .env        # then edit the values
docker compose up -d --build
curl http://localhost:8000/health
```

Train the model (only needed once, or to retrain):

```bash
docker compose --profile train build train
docker compose run --rm train python fetch-history.py
docker compose run --rm train python training.py
```

## API

| Endpoint | Description |
|---|---|
| `GET /health` | Service and database status |
| `GET /latest` | Most recent record |
| `GET /history?limit=24` | Latest records (limit 1 to 500) |
| `GET /forecast` | Temperature in 24 hours, plus the baseline |

Example `/forecast` response:

```json
{
  "current_temperature": 20.2,
  "predicted_temperature": 19.5,
  "baseline_temperature": 20.2,
  "target_time": "2026-11-23T10:00:00+00:00",
  "model": "hist_gradient_boosting",
  "model_test_mae": 1.49,
  "baseline_test_mae": 1.6
}
```

`/forecast` returns `503` instead of a wrong answer when the model is missing,
the latest data is stale, or there are gaps in the recent data.

## Model results

Chronological split, last 20% (about 1 year) used as test set. Target: temperature
change over the next 24 hours. Metric: MAE in °C.

| Model | MAE |
|---|---|
| Baseline (tomorrow = today) | 1.60 |
| Ridge | 1.56 |
| HistGradientBoosting | **1.49** |

## Design decisions

- **Honest evaluation**: time-based split and comparison with a persistence baseline.
  With 1 year of data no model beat the baseline; with 5 years gradient boosting did.
- **Training-serving consistency**: feature code lives in `features.py`, and CI fails if
  the `train` and `api` copies differ.
- **Fail loudly**: `/forecast` refuses to answer on stale or incomplete input.

## Limitations

- The improvement over the baseline is small (about 7%). Features come from a single
  location, while real forecasting needs atmospheric data.
- Training data is hourly archive data; live data comes from the "current" endpoint.
  They differ slightly.
- No authentication; the compose file is meant for development and demos.

## Tests and CI

```bash
docker compose run --rm api pytest -v
```

GitHub Actions runs the tests against a real PostgreSQL service and builds all images.

## Project structure

```
collector.py, Dockerfile   collector service
api/                       Django REST API (+ tests)
train/                     data download and model training
docker-compose.yml
```