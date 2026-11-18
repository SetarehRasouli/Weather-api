import logging
import os
import requests
import psycopg
from apscheduler.schedulers.blocking import BlockingScheduler

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

DATABASE_URL = os.environ["DATABASE_URL"]

url = "https://api.open-meteo.com/v1/forecast"
params = {
    "latitude": 35.6944,
    "longitude": 51.4215,
    "current": "temperature_2m,relative_humidity_2m,surface_pressure,cloud_cover,wind_speed_10m,precipitation",
    "timezone": "UTC",
}

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS weather_records (
    id SERIAL PRIMARY KEY,
    recorded_at TIMESTAMPTZ NOT NULL UNIQUE,
    temperature REAL,
    humidity REAL,
    pressure REAL,
    cloud_cover REAL,
    wind_speed REAL,
    precipitation REAL
);
"""

INSERT_SQL = """
INSERT INTO weather_records
    (recorded_at, temperature, humidity, pressure, cloud_cover, wind_speed, precipitation)
VALUES
    (%(recorded_at)s, %(temperature)s, %(humidity)s, %(pressure)s,
     %(cloud_cover)s, %(wind_speed)s, %(precipitation)s)
ON CONFLICT (recorded_at) DO NOTHING
"""


def init_db():
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(CREATE_TABLE_SQL)


def fetch_current_weather():
    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    c = response.json()["current"]
    return {
        # با timezone=UTC زمان بدون Z میاد، پس خودمون اضافه می‌کنیم
        "recorded_at": c["time"] + "+00:00",
        "temperature": c["temperature_2m"],
        "humidity": c["relative_humidity_2m"],
        "pressure": c["surface_pressure"],
        "cloud_cover": c["cloud_cover"],
        "wind_speed": c["wind_speed_10m"],
        "precipitation": c["precipitation"],
    }


def save_weather(weather):
    with psycopg.connect(DATABASE_URL) as conn:
        cur = conn.execute(INSERT_SQL, weather)
        return cur.rowcount == 1


def scheduler_weather():
    try:
        weather = fetch_current_weather()
        if save_weather(weather):
            logger.info(f"Weather data saved: {weather}")
        else:
            logger.info(f"Duplicate record skipped: {weather}")
    except Exception:
        logger.exception("Error occurred while fetching data.")


if __name__ == "__main__":
    init_db()
    scheduler_weather()  # یه بار همون اول، بعد طبق زمان‌بندی

    scheduler = BlockingScheduler()
    scheduler.add_job(scheduler_weather, "interval", minutes=10)
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()