import numpy as np
import pandas as pd

FEATURES = [
    "temperature", "temp_lag_1", "temp_lag_24", "temp_roll_24",
    "humidity", "pressure", "pressure_change_3h", "pressure_change_24h",
    "cloud_cover", "wind_speed", "hour_sin", "hour_cos",
]


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    """ورودی: دیتافریم ساعتی با ایندکس زمانی. خروجی: همون دیتافریم + ستون‌های ویژگی."""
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