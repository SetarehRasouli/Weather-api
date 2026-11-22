from datetime import datetime, timedelta, timezone

import pytest
from rest_framework.test import APIClient

from weather import forecasting
from weather.models import WeatherRecord

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("weather_table")]

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def client():
    return APIClient()


def add_records(n):
    for i in range(n):
        WeatherRecord.objects.create(
            recorded_at=BASE + timedelta(hours=i), temperature=float(i)
        )


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "up"}


def test_latest_404_when_empty(client):
    assert client.get("/latest").status_code == 404


def test_latest_returns_newest(client):
    add_records(3)
    r = client.get("/latest")
    assert r.status_code == 200
    assert r.json()["temperature"] == 2.0


def test_history_is_newest_first_and_respects_limit(client):
    add_records(5)
    r = client.get("/history?limit=3")
    assert [x["temperature"] for x in r.json()] == [4.0, 3.0, 2.0]


def test_history_rejects_non_integer_limit(client):
    assert client.get("/history?limit=abc").status_code == 400


def test_history_limit_has_a_floor_of_one(client):
    add_records(3)
    assert len(client.get("/history?limit=0").json()) == 1


def test_forecast_503_when_model_missing(client, monkeypatch):
    monkeypatch.setattr(forecasting, "MODEL_PATH", "/nonexistent/model.joblib")
    r = client.get("/forecast")
    assert r.status_code == 503
    assert "Model file not found" in r.json()["detail"]