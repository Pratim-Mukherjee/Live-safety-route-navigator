"""
Train an XGBoost model to predict safety risk score per grid cell.
Features derived from crime + accident data, time-of-day, and weather.
"""
import pandas as pd
import numpy as np
from pathlib import Path
import pickle
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, r2_score
import warnings
warnings.filterwarnings("ignore")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PROCESSED_CRIME = DATA_DIR / "processed" / "crime_processed.parquet"
PROCESSED_ACCIDENTS = DATA_DIR / "processed" / "accidents_processed.parquet"
MODEL_DIR = DATA_DIR / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

GRID_RESOLUTION = 0.05  # ~5.5 km grid cells


def assign_grid_cell(df, lat_col="latitude", lon_col="longitude"):
    """Assign each row to a grid cell based on lat/lon."""
    df = df.copy()
    df["grid_lat"] = (df[lat_col] // GRID_RESOLUTION) * GRID_RESOLUTION
    df["grid_lon"] = (df[lon_col] // GRID_RESOLUTION) * GRID_RESOLUTION
    return df


def build_features(crime_df, accidents_df):
    """Aggregate features per grid cell."""
    print("🔧 Building features per grid cell...")

    # ── Crime features ──
    crime = assign_grid_cell(crime_df)
    crime_features = crime.groupby(["grid_lat", "grid_lon"]).agg(
        crime_count=("severity_score", "count"),
        crime_severity_mean=("severity_score", "mean"),
        crime_severity_max=("severity_score", "max"),
        case_closure_rate=("case_closed", "mean"),
        police_deployed_mean=("police_deployed", "mean"),
        violent_crime_ratio=(
            "severity_score",
            lambda x: (x >= 7).mean()
        ),
    ).reset_index()

    # ── Accident features ──
    acc = assign_grid_cell(accidents_df)
    accident_features = acc.groupby(["grid_lat", "grid_lon"]).agg(
        accident_count=("severity", "count"),
        accident_severity_mean=("severity", "mean"),
        accident_severity_max=("severity", "max"),
        bad_weather_ratio=("bad_weather", "mean"),
    ).reset_index()

    # ── Merge ──
    merged = pd.merge(
        crime_features, accident_features,
        on=["grid_lat", "grid_lon"], how="outer"
    ).fillna(0)

    # ── Target: composite risk score (0–10) ──
    # Normalize each component to [0,1] then weight
    for col in ["crime_count", "crime_severity_mean", "accident_count",
                "accident_severity_mean", "bad_weather_ratio"]:
        if merged[col].max() > 0:
            merged[f"{col}_norm"] = merged[col] / merged[col].max()
        else:
            merged[f"{col}_norm"] = 0

    merged["risk_score"] = (
        merged["crime_count_norm"] * 0.30 +
        merged["crime_severity_mean_norm"] * 0.20 +
        merged["accident_count_norm"] * 0.25 +
        merged["accident_severity_mean_norm"] * 0.15 +
        merged["bad_weather_ratio_norm"] * 0.10
    ) * 10.0  # scale to 0–10

    merged["risk_score"] = merged["risk_score"].clip(0, 10)
    return merged


def main():
    print("📥 Loading processed data...")
    crime_df = pd.read_parquet(PROCESSED_CRIME)
    accidents_df = pd.read_parquet(PROCESSED_ACCIDENTS)
    print(f"   Crime rows: {len(crime_df)}, Accident rows: {len(accidents_df)}")

    # Build feature matrix
    df = build_features(crime_df, accidents_df)
    print(f"   Grid cells with data: {len(df)}")

    # ── Feature columns for training ──
    feature_cols = [
        "crime_count", "crime_severity_mean", "crime_severity_max",
        "case_closure_rate", "police_deployed_mean", "violent_crime_ratio",
        "accident_count", "accident_severity_mean", "accident_severity_max",
        "bad_weather_ratio",
    ]

    X = df[feature_cols].fillna(0).values
    y = df["risk_score"].values

    # ── Train/test split ──
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    # ── Scale features ──
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # ── Train XGBoost ──
    print("🚀 Training XGBoost regressor...")
    model = xgb.XGBRegressor(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train_scaled, y_train)

    # ── Evaluate ──
    y_pred = model.predict(X_test_scaled)
    mae = mean_absolute_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)
    print(f"   MAE: {mae:.3f}, R²: {r2:.3f}")

    # ── Feature importance ──
    importance = model.feature_importances_
    for name, imp in sorted(zip(feature_cols, importance),
                            key=lambda x: x[1], reverse=True):
        print(f"   {name}: {imp:.4f}")

    # ── Save model & scaler ──
    with open(MODEL_DIR / "safety_xgb_model.pkl", "wb") as f:
        pickle.dump(model, f)
    with open(MODEL_DIR / "safety_scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)

    print(f"✅ Model saved → {MODEL_DIR}")


if __name__ == "__main__":
    main()