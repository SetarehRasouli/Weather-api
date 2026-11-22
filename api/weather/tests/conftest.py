import pytest
from django.db import connection

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS weather_records (
    id SERIAL PRIMARY KEY,
    recorded_at TIMESTAMPTZ NOT NULL UNIQUE,
    temperature REAL, humidity REAL, pressure REAL,
    cloud_cover REAL, wind_speed REAL, precipitation REAL
);
"""


@pytest.fixture
def weather_table(db):
    with connection.cursor() as cur:
        cur.execute(CREATE_TABLE)