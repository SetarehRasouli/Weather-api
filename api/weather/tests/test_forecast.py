
import numpy as np
import pandas as pd
import pytest

from weather.features import FEATURES, make_features
from weather.forecasting import ForecastUnavailable, forecast_from_frame

END = pd.Timestamp("2026-06-01 12:00", tz="UTC")


class DummyModel:
    def __init__(self, delta):
        self.delta = delta

    def predict(self, X):
        return np.full(len(X), self.delta)


def hourly_frame(hours=48):
    idx = pd.date_range(end=END, periods=hours, freq="h")
    return pd.DataFrame(
        {
            "temperature": np.linspace(10.0, 15.0, hours),
            "humidity": 50.0,
            "pressure": 890.0,
            "cloud_cover": 20.0,
            "wind_speed": 3.0,
        },
        index=idx,
    )


def make_bundle(delta=1.0):
    return {
        "model": DummyModel(delta), "features": FEATURES, "horizon_hours": 24,
        "name": "dummy", "test_mae": 1.5, "baseline_mae": 1.6,
    }


NOW = END + pd.Timedelta(minutes=5)


def test_make_features_creates_all_columns():
    out = make_features(hourly_frame())
    assert all(c in out.columns for c in FEATURES)
    assert not out[FEATURES].iloc[-1].isna().any()


def test_lag_features_use_the_right_past_rows():
    df = hourly_frame()
    out = make_features(df)
    assert out["temp_lag_1"].iloc[-1] == df["temperature"].iloc[-2]
    assert out["temp_lag_24"].iloc[-1] == df["temperature"].iloc[-25]


def test_features_do_not_look_into_the_future():
    df = hourly_frame()
    changed = df.copy()
    changed.iloc[-1, changed.columns.get_loc("temperature")] += 100
    pd.testing.assert_frame_equal(
        make_features(df).iloc[:-1], make_features(changed).iloc[:-1]
    )


def test_forecast_is_current_plus_predicted_delta():
    df = hourly_frame()
    result = forecast_from_frame(make_bundle(delta=1.0), df, now=NOW)
    assert result["current_temperature"] == 15.0
    assert result["predicted_temperature"] == 16.0
    assert result["baseline_temperature"] == 15.0
    assert result["target_time"] == (END + pd.Timedelta(hours=24)).isoformat()


def test_not_enough_data():
    with pytest.raises(ForecastUnavailable, match="Not enough data"):
        forecast_from_frame(make_bundle(), hourly_frame().iloc[-10:], now=NOW)


def test_stale_data():
    late = END + pd.Timedelta(hours=5)
    with pytest.raises(ForecastUnavailable, match="too old"):
        forecast_from_frame(make_bundle(), hourly_frame(), now=late)


def test_feature_mismatch_between_model_and_code():
    bundle = make_bundle()
    bundle["features"] = FEATURES[:-1]
    with pytest.raises(ForecastUnavailable, match="Retrain"):
        forecast_from_frame(bundle, hourly_frame(), now=NOW)


def test_gap_in_latest_row():
    df = hourly_frame()
    df.iloc[-1, df.columns.get_loc("humidity")] = np.nan
    with pytest.raises(ForecastUnavailable, match="Gaps"):
        forecast_from_frame(make_bundle(), df, now=NOW)