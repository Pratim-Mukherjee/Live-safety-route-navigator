import pandas as pd
import numpy as np
import pickle
import requests                     # <-- added for OSRM
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from backend.config import Config
from backend.utils.geo_utils import haversine_distance


class SafetyService:
    """Service for querying and computing safety scores."""

    def __init__(self):
        self.grid = None
        self.model = None
        self.scaler = None
        self._load_data()

    def _load_data(self):
        """Load safety grid and ML model."""
        grid_path = Config.PROCESSED_DIR / "safety_grid.parquet"
        model_path = Config.MODEL_DIR / "safety_xgb_model.pkl"
        scaler_path = Config.MODEL_DIR / "safety_scaler.pkl"

        if grid_path.exists():
            self.grid = pd.read_parquet(grid_path)
            print(f"✅ Loaded safety grid: {len(self.grid)} cells")
        else:
            print("⚠️  Safety grid not found. Run scripts/04_generate_safety_grid.py first.")
            self.grid = pd.DataFrame(columns=["grid_lat", "grid_lon", "risk_score"])

        if model_path.exists():
            with open(model_path, "rb") as f:
                self.model = pickle.load(f)
            with open(scaler_path, "rb") as f:
                self.scaler = pickle.load(f)

    @property
    def is_loaded(self) -> bool:
        return self.grid is not None and len(self.grid) > 0

    @property
    def grid_size(self) -> int:
        return len(self.grid) if self.grid is not None else 0

    def _get_grid_cell(self, lat: float, lon: float) -> Tuple[float, float]:
        """Snap a coordinate to the nearest grid cell."""
        res = Config.GRID_RESOLUTION
        grid_lat = round((lat // res) * res, 4)
        grid_lon = round((lon // res) * res, 4)
        return grid_lat, grid_lon

    def get_safety_score(self, lat: float, lon: float) -> Dict:
        """Get safety score and risk level for a location."""
        grid_lat, grid_lon = self._get_grid_cell(lat, lon)

        match = self.grid[
            (self.grid["grid_lat"] == grid_lat) &
            (self.grid["grid_lon"] == grid_lon)
        ]

        if len(match) > 0:
            score = float(match.iloc[0]["risk_score"])
        else:
            score = self._predict_score(lat, lon)

        if score >= 7.0:
            risk_level = "high"
        elif score >= 4.0:
            risk_level = "moderate"
        else:
            risk_level = "low"

        return {
            "score": round(score, 1),
            "risk_level": risk_level,
            "crime_density": min(score / 10.0, 1.0),
            "accident_density": min(score / 12.0, 1.0),
        }

    def _predict_score(self, lat: float, lon: float) -> float:
        """Fallback prediction for cells without precomputed data."""
        if self.model is None:
            return 5.0
        features = np.zeros((1, 10))
        scaled = self.scaler.transform(features)
        return float(self.model.predict(scaled)[0])

    def get_nearby_hotspots(self, lat: float, lon: float, radius_km: float = 5.0) -> List[Dict]:
        """Find high‑risk grid cells within a radius."""
        if self.grid is None or len(self.grid) == 0:
            return []

        grid_lat, grid_lon = self._get_grid_cell(lat, lon)
        res = Config.GRID_RESOLUTION

        lat_delta = radius_km / 111.0
        lon_delta = radius_km / (111.0 * np.cos(np.radians(lat)))

        nearby = self.grid[
            (self.grid["grid_lat"].between(grid_lat - lat_delta, grid_lat + lat_delta)) &
            (self.grid["grid_lon"].between(grid_lon - lon_delta, grid_lon + lon_delta)) &
            (self.grid["risk_score"] >= 6.0)
        ].copy()

        if len(nearby) == 0:
            return []

        nearby["distance_km"] = nearby.apply(
            lambda row: haversine_distance(lat, lon, row["grid_lat"], row["grid_lon"]),
            axis=1
        )
        nearby = nearby[nearby["distance_km"] <= radius_km]
        nearby = nearby.sort_values("risk_score", ascending=False).head(20)

        return [
            {
                "lat": row["grid_lat"],
                "lon": row["grid_lon"],
                "risk_score": round(row["risk_score"], 1),
                "distance_km": round(row["distance_km"], 2),
            }
            for _, row in nearby.iterrows()
        ]

    def get_grid_in_bounds(self, min_lat: float, max_lat: float,
                           min_lon: float, max_lon: float) -> Dict:
        """Return grid data for map bounds (for heatmap layer)."""
        if self.grid is None:
            return {"type": "FeatureCollection", "features": []}

        subset = self.grid[
            (self.grid["grid_lat"].between(min_lat, max_lat)) &
            (self.grid["grid_lon"].between(min_lon, max_lon))
        ]

        features = []
        for _, row in subset.iterrows():
            if row["risk_score"] > 0.1:
                features.append({
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [row["grid_lon"], row["grid_lat"]],
                    },
                    "properties": {
                        "risk_score": row["risk_score"],
                    },
                })

        return {
            "type": "FeatureCollection",
            "features": features,
        }

    def compute_safest_route(self, origin, destination):
        """Compute safest route. Tries OSRM with 2s timeout, then falls back to straight line."""
        try:
            url = (f"http://router.project-osrm.org/route/v1/driving/"
                   f"{origin[1]},{origin[0]};{destination[1]},{destination[0]}"
                   f"?overview=full&geometries=geojson&steps=true&alternatives=true")
            resp = requests.get(url, timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                routes = data.get("routes", [])
                for route in routes:
                    coords = route["geometry"]["coordinates"]
                    scores = [self.get_safety_score(c[1], c[0])["score"] for c in coords]
                    route["properties"] = {"avg_safety": round(np.mean(scores), 1),
                                           "min_safety": round(min(scores), 1),
                                           "safety_profile": scores}
                routes.sort(key=lambda r: r.get("properties", {}).get("avg_safety", 0), reverse=True)
                return {"type": "osrm", "routes": routes,
                        "origin": {"lat": origin[0], "lon": origin[1]},
                        "destination": {"lat": destination[0], "lon": destination[1]}}
        except:
            pass

        # Fallback straight line
        steps = 20
        midpoints = []
        for i in range(steps + 1):
            t = i / steps
            lat = origin[0] + t * (destination[0] - origin[0])
            lon = origin[1] + t * (destination[1] - origin[1])
            score = self.get_safety_score(lat, lon)["score"]
            midpoints.append({"lat": round(lat, 6), "lon": round(lon, 6), "safety": score})
        avg_safety = round(np.mean([m["safety"] for m in midpoints]), 1)
        min_safety = round(min(m["safety"] for m in midpoints), 1)
        return {"type": "fallback", "route": midpoints, "avg_safety": avg_safety,
                "min_safety": min_safety,
                "origin": {"lat": origin[0], "lon": origin[1]},
                "destination": {"lat": destination[0], "lon": destination[1]}}