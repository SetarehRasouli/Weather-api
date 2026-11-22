import os

import joblib
import pandas as pd
from django.db.models.functions import TruncHour

from .features import FEATURES, make_features
from .models import WeatherRecord

MODEL_PATH = os.environ.get("MODEL_PATH", "/models/model.joblib")
MAX_STALE_HOURS = 2    
HOURS_NEEDED = 25       

_cache = {"mtime": None, "bundle": None}


class ForecastUnavailable(Exception):
    pass


def load_bundle():
    try:
        mtime = os.path.getmtime(MODEL_PATH)
    except FileNotFoundError:
        raise ForecastUnavailable("Model file not found. Train the model first.")
    if _cache["mtime"] != mtime:
        _cache["bundle"] = joblib.load(MODEL_PATH)
        _cache["mtime"] = mtime
    return _cache["bundle"]


def recent_hourly():
    qs = (
        WeatherRecord.objects
        .annotate(hour=TruncHour("recorded_at"))
        .order_by("-hour", "recorded_at")
        .distinct("hour")
        .values("hour", "temperature", "humidity", "pressure",
                "cloud_cover", "wind_speed")[:40]
    )
    df = pd.DataFrame(list(qs))
    if df.empty:
        raise ForecastUnavailable("No data yet.")
    df["hour"] = pd.to_datetime(df["hour"], utc=True)
    df = df.set_index("hour").sort_index().astype(float)
    return df.asfreq("h").interpolate(limit=3)


def forecast_from_frame(bundle, df, now=None):
   
    now = now or pd.Timestamp.now(tz="UTC")

    if list(bundle["features"]) != FEATURES:
        raise ForecastUnavailable("Model features do not match the code. Retrain the model.")
    if len(df) < HOURS_NEEDED:
        raise ForecastUnavailable(
            f"Not enough data: need {HOURS_NEEDED} hourly rows, have {len(df)}."
        )

    last_time = df.index[-1]
    if now - last_time > pd.Timedelta(hours=MAX_STALE_HOURS):
        raise ForecastUnavailable("Latest data is too old. Is the collector running?")

    row = make_features(df).iloc[[-1]]
    if row[FEATURES].isna().any().any():
        raise ForecastUnavailable("Gaps in recent data; cannot build features.")

    delta = float(bundle["model"].predict(row[FEATURES])[0])
    current = float(row["temperature"].iloc[0])
    horizon = int(bundle["horizon_hours"])

    return {
        "generated_at": now.isoformat(),
        "based_on": last_time.isoformat(),
        "target_time": (last_time + pd.Timedelta(hours=horizon)).isoformat(),
        "current_temperature": round(current, 1),
        "predicted_temperature": round(current + delta, 1),
        "baseline_temperature": round(current, 1),
        "model": bundle["name"],
        "model_test_mae": round(float(bundle["test_mae"]), 2),
        "baseline_test_mae": round(float(bundle["baseline_mae"]), 2),
    }


def make_forecast():
    return forecast_from_frame(load_bundle(), recent_hourly())