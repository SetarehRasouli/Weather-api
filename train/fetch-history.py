import os
from datetime import date, timedelta

import psycopg
import requests

DATABASE_URL= os.environ["DATABASE_URL"]
URL = "https://archive-api.open-meteo.com/v1/archive"

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS historical_hourly (
    observed_at TIMESTAMPTZ PRIMARY KEY,
    temperature REAL,
    humidity REAL,
    pressure REAL,
    cloud_cover REAL,
    wind_speed REAL
);
"""

INSERT_SQL = """
INSERT INTO historical_hourly
    (observed_at, temperature, humidity, pressure, cloud_cover, wind_speed)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (observed_at) DO NOTHING
"""

def main():
    end = date.today() - timedelta(days=7)
    start = end - timedelta(days=365 * 5)

    params = {
        "latitude": 35.6944,
        "longitude": 51.4215,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,cloud_cover,wind_speed_10m",
        "timezone": "UTC",
    }

    r = requests.get(URL, params=params, timeout=120)
    r.raise_for_status()
    h = r.json()["hourly"]

    rows = [
        (t + "+00:00", temp, hum, pr, cc, ws)
        for t, temp, hum, pr, cc, ws in zip(
            h["time"], h["temperature_2m"], h["relative_humidity_2m"],
            h["surface_pressure"], h["cloud_cover"], h["wind_speed_10m"],
        )
    ]

    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(CREATE_SQL)
        with conn.cursor() as cur:
            cur.executemany(INSERT_SQL, rows)

    print(f"saved {len(rows)} hourly rows ({start} to {end})", flush = True)

if __name__ == "__main__":
    main()