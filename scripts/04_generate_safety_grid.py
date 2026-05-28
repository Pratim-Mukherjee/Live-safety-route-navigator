"""
Generate a full pan‑India safety grid using the trained model.
Output: safety_grid.parquet with lat, lon, risk_score for every grid cell.
"""
import pandas as pd
import numpy as np
from pathlib import Path
import pickle
import sys
import warnings
warnings.filterwarnings("ignore")

# Ensure the project root is on sys.path when executing this script as a file.
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DATA_DIR = ROOT_DIR / "data"
PROCESSED_CRIME = DATA_DIR / "processed" / "crime_processed.parquet"
PROCESSED_ACCIDENTS = DATA_DIR / "processed" / "accidents_processed.parquet"
MODEL_DIR = DATA_DIR / "models"
GRID_RESOLUTION = 0.05  # ~5.5 km

# India bounding box
LAT_MIN, LAT_MAX = 6.0, 38.0
LON_MIN, LON_MAX = 68.0, 98.0


def main():
    print("📥 Loading model artifacts...")
    with open(MODEL_DIR / "safety_xgb_model.pkl", "rb") as f:
        model = pickle.load(f)
    with open(MODEL_DIR / "safety_scaler.pkl", "rb") as f:
        scaler = pickle.load(f)

    print("📥 Loading processed data for aggregation...")
    crime_df = pd.read_parquet(PROCESSED_CRIME)
    accidents_df = pd.read_parquet(PROCESSED_ACCIDENTS)

    # Build feature matrix from real data (same logic as training)
    from scripts.train_safety_model import assign_grid_cell, build_features
    df_features = build_features(crime_df, accidents_df)

    feature_cols = [
        "crime_count", "crime_severity_mean", "crime_severity_max",
        "case_closure_rate", "police_deployed_mean", "violent_crime_ratio",
        "accident_count", "accident_severity_mean", "accident_severity_max",
        "bad_weather_ratio",
    ]

    # Generate all grid cells for pan‑India coverage
    print("🗺️  Generating pan‑India grid...")
    lat_steps = np.arange(LAT_MIN, LAT_MAX, GRID_RESOLUTION)
    lon_steps = np.arange(LON_MIN, LON_MAX, GRID_RESOLUTION)

    grid_cells = []
    for lat in lat_steps:
        for lon in lon_steps:
            grid_cells.append({"grid_lat": round(lat, 4), "grid_lon": round(lon, 4)})

    all_grid = pd.DataFrame(grid_cells)
    print(f"   Total grid cells: {len(all_grid)}")

    # Merge with known features; fill missing with zeros (remote areas)
    merged = pd.merge(all_grid, df_features, on=["grid_lat", "grid_lon"], how="left")
    X_all = merged[feature_cols].fillna(0).values

    # Predict
    X_scaled = scaler.transform(X_all)
    merged["risk_score"] = model.predict(X_scaled).clip(0, 10)

    # Round for compact storage
    merged["risk_score"] = merged["risk_score"].round(2)

    # Save
    output_path = DATA_DIR / "processed" / "safety_grid.parquet"
    merged[["grid_lat", "grid_lon", "risk_score"]].to_parquet(output_path, index=False)
    print(f"✅ Safety grid saved → {output_path}")
    print(f"   Cells with data: {(merged['risk_score'] > 0).sum()}")
    print(f"   Mean risk: {merged['risk_score'].mean():.2f}")


if __name__ == "__main__":
    main()