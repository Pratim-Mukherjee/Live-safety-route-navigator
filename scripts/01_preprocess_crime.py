"""
Preprocess the Indian Crimes Dataset (crime_dataset_india.csv)
Columns: date_reported, date_of_occurrence, time_of_occurrence, city,
         crime_code, crime_description, victim_age, victim_gender,
         weapon_used, crime_domain, police_deployed, case_closed,
         date_case_closed
"""
import pandas as pd
import numpy as np
import re
from pathlib import Path
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_CRIME = DATA_DIR / "raw" / "crime_dataset_india.csv"
PROCESSED_CRIME = DATA_DIR / "processed" / "crime_processed.parquet"
CITIES_CSV = DATA_DIR / "processed" / "indian_cities.csv"

# ── Indian city coordinates (major cities from OSM / geonames) ──
INDIAN_CITIES = {
    "Delhi": (28.6139, 77.2090),
    "Mumbai": (19.0760, 72.8777),
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Kolkata": (22.5726, 88.3639),
    "Hyderabad": (17.3850, 78.4867),
    "Ahmedabad": (23.0225, 72.5714),
    "Pune": (18.5204, 73.8567),
    "Jaipur": (26.9124, 75.7873),
    "Lucknow": (26.8467, 80.9462),
    "Chandigarh": (30.7333, 76.7794),
    "Bhopal": (23.2599, 77.4126),
    "Indore": (22.7196, 75.8577),
    "Patna": (25.5941, 85.1376),
    "Guwahati": (26.1445, 91.7362),
    "Bokajan": (26.0000, 92.0000),  # small town in Assam, no exact coords
    "Bhubaneswar": (20.2961, 85.8245),
    "Kochi": (9.9312, 76.2673),
    "Nagpur": (21.1458, 79.0882),
    "Surat": (21.1702, 72.8311),
    "Varanasi": (25.3176, 82.9739),
    "Amritsar": (31.6340, 74.8723),
    "Visakhapatnam": (17.6868, 83.2185),
    "Thiruvananthapuram": (8.5241, 76.9366),
    "Ranchi": (23.3441, 85.3096),
    "Raipur": (21.2514, 81.6296),
    "Shimla": (31.1048, 77.1734),
    "Dehradun": (30.3165, 78.0322),
    "Agartala": (23.8315, 91.2868),
    "Imphal": (24.8170, 93.9368),
    "Aizawl": (23.7271, 92.7176),
    "Kohima": (25.6747, 94.1100),
    "Dimapur": (25.9063, 93.7276),
    "Gangtok": (27.3389, 88.6065),
    "Itanagar": (27.0844, 93.6053),
    "Port Blair": (11.6234, 92.7265),
    "Puducherry": (11.9416, 79.8083),
    "Srinagar": (34.0837, 74.7973),
    "Jammu": (32.7266, 74.8570),
    "Leh": (34.1526, 77.5771),
}


def parse_mixed_dates(series: pd.Series) -> pd.Series:
    """Parse mixed-format dates (dd/mm/yyyy and dd-mm-yyyy)."""
    def _parse(val):
        if pd.isna(val):
            return pd.NaT
        for fmt in ["%d/%m/%Y %H:%M", "%d-%m-%Y %H:%M", "%d/%m/%Y", "%d-%m-%Y"]:
            try:
                return datetime.strptime(str(val).strip(), fmt)
            except ValueError:
                continue
        return pd.NaT
    return series.apply(_parse)


def main():
    print("📥 Loading raw crime dataset...")
    df = pd.read_csv(RAW_CRIME, low_memory=False)
    # Normalize column names to snake_case to match downstream expectations
    def _normalize(col: str) -> str:
        return re.sub(r"[^0-9a-zA-Z]+", "_", col.strip()).strip("_").lower()
    df.columns = [_normalize(c) for c in df.columns]
    print(f"   Raw shape: {df.shape}")

    # ── 1. Parse dates ──
    for col in ["date_reported", "date_of_occurrence", "date_case_closed"]:
        if col in df.columns:
            df[col] = parse_mixed_dates(df[col])

    # ── 2. Parse time of occurrence ──
    if "time_of_occurrence" in df.columns:
        df["hour_of_day"] = pd.to_numeric(
            df["time_of_occurrence"].astype(str).str.extract(r"(\d+)")[0],
            errors="coerce"
        )

    # ── 3. Clean categoricals ──
    if "weapon_used" in df.columns:
        df["weapon_used"] = df["weapon_used"].fillna("Unknown")
    else:
        df["weapon_used"] = "Unknown"

    if "case_closed" in df.columns:
        df["case_closed"] = df["case_closed"].map(
            {"Yes": 1, "No": 0, "yes": 1, "no": 0}
        ).fillna(0).astype(int)
    else:
        df["case_closed"] = 0

    # ── 4. Map city names to coordinates ──
    def get_coords(city_name):
        if not isinstance(city_name, str):
            return (np.nan, np.nan)
        # Try exact match first
        if city_name in INDIAN_CITIES:
            return INDIAN_CITIES[city_name]
        # Try case-insensitive
        city_lower = city_name.strip().lower()
        for k, v in INDIAN_CITIES.items():
            if k.lower() == city_lower:
                return v
        return (np.nan, np.nan)

    coords = df["city"].apply(get_coords)
    df["latitude"] = coords.apply(lambda x: x[0])
    df["longitude"] = coords.apply(lambda x: x[1])

    # ── 5. Crime severity weights ──
    SEVERITY_MAP = {
        "Violent Crime": 9,
        "Homicide": 10,
        "Sexual Assault": 10,
        "Robbery": 7,
        "Assault": 7,
        "Kidnapping": 9,
        "Property Crime": 5,
        "Burglary": 6,
        "Theft": 4,
        "Motor Vehicle Theft": 5,
        "Fraud": 3,
        "Cybercrime": 4,
        "Drug Offense": 5,
        "Domestic Violence": 8,
        "Arson": 7,
        "Vandalism": 3,
    }
    df["severity_score"] = df["crime_domain"].map(SEVERITY_MAP).fillna(5).astype(int)

    # ── 6. Drop rows without coordinates ──
    df = df.dropna(subset=["latitude", "longitude"])
    print(f"   After coordinate mapping: {df.shape}")

    # ── 7. Save processed data ──
    PROCESSED_CRIME.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PROCESSED_CRIME, index=False)
    print(f"✅ Crime data saved → {PROCESSED_CRIME}")

    # ── 8. Save city reference ──
    cities_df = pd.DataFrame(
        [(k, v[0], v[1]) for k, v in INDIAN_CITIES.items()],
        columns=["city", "latitude", "longitude"]
    )
    cities_df.to_csv(CITIES_CSV, index=False)
    print(f"✅ City reference saved → {CITIES_CSV}")


if __name__ == "__main__":
    main()