import os

import joblib
import numpy as np
import pandas as pd
import psycopg
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error

DATABASE_URL = os.environ["DATABASE_URL"]
HORIZON = 24  # پیش‌بینی ۲۴ ساعت بعد

COLUMNS = ["observed_at", "temperature", "humidity",
           "pressure", "cloud_cover", "wind_speed"]

FEATURES = [
    "temperature", "temp_lag_1", "temp_lag_24", "temp_roll_24",
    "humidity", "pressure", "pressure_change_3h", "pressure_change_24h",
    "cloud_cover", "wind_speed", "hour_sin", "hour_cos",
]


def load_data():
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            "SELECT observed_at, temperature, humidity, pressure, cloud_cover, wind_speed "
            "FROM historical_hourly ORDER BY observed_at"
        ).fetchall()
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["observed_at"] = pd.to_datetime(df["observed_at"], utc=True)
    df[COLUMNS[1:]] = df[COLUMNS[1:]].astype(float)
    return df.set_index("observed_at").asfreq("h")


def build_features(df):
    df = df.copy()
    df["temp_lag_1"] = df["temperature"].shift(1)
    df["temp_lag_24"] = df["temperature"].shift(24)
    df["temp_roll_24"] = df["temperature"].rolling(24).mean()
    df["pressure_change_3h"] = df["pressure"] - df["pressure"].shift(3)
    df["pressure_change_24h"] = df["pressure"] - df["pressure"].shift(24)
    hour = df.index.hour
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    # هدف: تغییر دما نسبت به الان (نه خود دما)
    df["target_delta"] = df["temperature"].shift(-HORIZON) - df["temperature"]
    return df.dropna()


def main():
    df = build_features(load_data())
    print(f"usable rows: {len(df)}")

    split = int(len(df) * 0.8)
    train, test = df.iloc[:split], df.iloc[split:]
    y_test = test["target_delta"]

    # خط‌مبنا: دمای فردا = دمای الان، یعنی تغییر = صفر
    baseline_mae = mean_absolute_error(y_test, np.zeros(len(y_test)))
    print(f"baseline          MAE: {baseline_mae:.2f} C")

    candidates = {
        "ridge": Ridge(alpha=1.0),
        "hist_gradient_boosting": HistGradientBoostingRegressor(
            max_iter=200, learning_rate=0.05, max_depth=4, random_state=42
        ),
    }

    best_name, best_model, best_mae = None, None, float("inf")
    for name, model in candidates.items():
        model.fit(train[FEATURES], train["target_delta"])
        mae = mean_absolute_error(y_test, model.predict(test[FEATURES]))
        print(f"{name:<18} MAE: {mae:.2f} C")
        if mae < best_mae:
            best_name, best_model, best_mae = name, model, mae

    print(f"best: {best_name} ({best_mae:.2f} C vs baseline {baseline_mae:.2f} C)")

    os.makedirs("/models", exist_ok=True)
    joblib.dump(
        {"model": best_model, "features": FEATURES,
         "target": "delta", "horizon_hours": HORIZON,
         "name": best_name, "test_mae": best_mae, "baseline_mae": baseline_mae},
        "/models/model.joblib",
    )
    print("model saved to /models/model.joblib")


if __name__ == "__main__":
    main()