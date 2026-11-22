import os

import joblib
import pandas as pd
from django.db.models.functions import TruncHour

from .models import WeatherRecord

MODEL_PATH = os.environ.get("MODEL_PATH", "/models/model.joblib")
MAX_STALE_HOURS = 2     # اگه آخرین داده قدیمی‌تر از این بود، پیش‌بینی نمی‌دیم
HOURS_NEEDED = 25       # ۲۴ ساعت قبل + الان

_cache = {"mtime": None, "bundle": None}


class ForecastUnavailable(Exception):
    pass


def load_bundle():
    """مدل رو لود می‌کنه و اگه فایل عوض شد (آموزش مجدد) دوباره لود می‌کنه."""
    try:
        mtime = os.path.getmtime(MODEL_PATH)
    except FileNotFoundError:
        raise ForecastUnavailable("Model file not found. Train the model first.")
    if _cache["mtime"] != mtime:
        _cache["bundle"] = joblib.load(MODEL_PATH)
        _cache["mtime"] = mtime
    return _cache["bundle"]


def recent_hourly():
    """آخرین داده‌ها رو ساعتی می‌کنه (اولین رکورد هر ساعت)."""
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
    df = df.asfreq("h").interpolate(limit=3)   # حفره‌های کوچیک (تا ۳ ساعت) پر میشن
    return df


def build_features(df):
    # مهم: باید دقیقاً مثل build_features توی train/training.py باشه
    import numpy as np

    df = df.copy()
    df["temp_lag_1"] = df["temperature"].shift(1)
    df["temp_lag_24"] = df["temperature"].shift(24)
    df["temp_roll_24"] = df["temperature"].rolling(24).mean()
    df["pressure_change_3h"] = df["pressure"] - df["pressure"].shift(3)
    df["pressure_change_24h"] = df["pressure"] - df["pressure"].shift(24)
    hour = df.index.hour
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    return df


def make_forecast():
    bundle = load_bundle()
    df = recent_hourly()

    if len(df) < HOURS_NEEDED:
        raise ForecastUnavailable(
            f"Not enough data: need {HOURS_NEEDED} hourly rows, have {len(df)}."
        )

    last_time = df.index[-1]
    now = pd.Timestamp.now(tz="UTC")
    if now - last_time > pd.Timedelta(hours=MAX_STALE_HOURS):
        raise ForecastUnavailable("Latest data is too old. Is the collector running?")

    features = bundle["features"]
    row = build_features(df).iloc[[-1]]
    if row[features].isna().any().any():
        raise ForecastUnavailable("Gaps in recent data; cannot build features.")

    delta = float(bundle["model"].predict(row[features])[0])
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