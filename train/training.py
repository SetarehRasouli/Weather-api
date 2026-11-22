import os

import joblib
import numpy as np
import pandas as pd
import psycopg
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from features import FEATURES, make_features


DATABASE_URL = os.environ["DATABASE_URL"]
HORIZON = 24  # پیش‌بینی ۲۴ ساعت بعد

COLUMNS = ["observed_at", "temperature", "humidity",
           "pressure", "cloud_cover", "wind_speed"]

def build_training_frame(df):
    df = make_features(df)
    df["target_delta"] = df["temperature"].shift(-HORIZON) - df["temperature"]
    return df.dropna()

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


def main():
    df = build_training_frame(load_data())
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