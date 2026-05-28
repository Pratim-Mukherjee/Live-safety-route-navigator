"""
Preprocess the India Road Accident Dataset.
Files: AccidentsBig.csv, CasualtiesBig.csv, VehiclesBig.csv
Key columns (AccidentsBig.csv): Accident_Index, Longitude, Latitude,
    Accident_Severity, Date, Time, Road_Type, Speed_limit,
    Light_Conditions, Weather_Conditions, Road_Surface_Conditions,
    Urban_or_Rural_Area, Number_of_Vehicles, Number_of_Casualties, ...
"""
import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.filterwarnings("ignore")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_ACCIDENTS = DATA_DIR / "raw" / "AccidentsBig.csv"
PROCESSED_ACCIDENTS = DATA_DIR / "processed" / "accidents_processed.parquet"


def main():
    print("📥 Loading accident dataset (this may take a while for 66MB+)...")
    df = pd.read_csv(RAW_ACCIDENTS, low_memory=False)
    print(f"   Raw shape: {df.shape}")
    print(f"   Columns: {list(df.columns)}")

    # ── Standardize column names ──
    col_map = {}
    for c in df.columns:
        cl = c.strip().lower().replace(" ", "_")
        col_map[c] = cl
    df.rename(columns=col_map, inplace=True)

    # ── Extract lat/lon ──
    lat_col = None
    lon_col = None
    for c in df.columns:
        if "lat" in c.lower():
            lat_col = c
        if "lon" in c.lower() or "lng" in c.lower():
            lon_col = c

    if lat_col and lon_col:
        df["latitude"] = pd.to_numeric(df[lat_col], errors="coerce")
        df["longitude"] = pd.to_numeric(df[lon_col], errors="coerce")
    else:
        raise ValueError("Could not find latitude/longitude columns")

    # ── Parse severity ──
    sev_col = None
    for c in df.columns:
        if "sever" in c.lower():
            sev_col = c
            break
    if sev_col:
        df["severity"] = pd.to_numeric(df[sev_col], errors="coerce")
    else:
        df["severity"] = 5  # default mid

    # ── Parse date/time ──
    date_col = None
    time_col = None
    for c in df.columns:
        if c == "date" or "date" in c:
            date_col = c
        if c == "time" or "time" in c:
            time_col = c

    if date_col:
        df["accident_date"] = pd.to_datetime(df[date_col], errors="coerce")
    if time_col:
        df["hour_of_day"] = pd.to_numeric(
            df[time_col].astype(str).str.extract(r"(\d+)")[0], errors="coerce"
        )

    # ── Weather / road conditions → risk multipliers ──
    weather_col = None
    for c in df.columns:
        if "weather" in c.lower():
            weather_col = c
            break

    BAD_WEATHER_KEYWORDS = ["rain", "snow", "fog", "storm", "wind", "flood"]
    if weather_col:
        df["bad_weather"] = df[weather_col].astype(str).str.lower().apply(
            lambda x: any(kw in x for kw in BAD_WEATHER_KEYWORDS)
        ).astype(int)
    else:
        df["bad_weather"] = 0

    # ── Filter Indian bounds ──
    df = df[
        (df["latitude"].between(6.0, 38.0)) &
        (df["longitude"].between(68.0, 98.0))
    ]
    df = df.dropna(subset=["latitude", "longitude"])
    print(f"   After filtering India bounds: {df.shape}")

    # ── Save ──
    PROCESSED_ACCIDENTS.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PROCESSED_ACCIDENTS, index=False)
    print(f"✅ Accident data saved → {PROCESSED_ACCIDENTS}")


if __name__ == "__main__":
    main()