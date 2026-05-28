from flask import Blueprint, request, jsonify, current_app
from datetime import datetime
from backend.utils.geo_utils import haversine_distance

api_bp = Blueprint("api", __name__)
api_blueprint = api_bp


@api_bp.route("/safety", methods=["POST"])
def get_safety():
    """Get safety score for a given location."""
    data = request.get_json(force=True)
    lat = float(data.get("lat", 0))
    lon = float(data.get("lon", 0))

    safety = current_app.safety_service.get_safety_score(lat, lon)
    nearby_hotspots = current_app.safety_service.get_nearby_hotspots(lat, lon, radius_km=5)

    return jsonify({
        "safety_score": safety["score"],
        "risk_level": safety["risk_level"],
        "crime_density": safety["crime_density"],
        "accident_density": safety["accident_density"],
        "nearby_hotspots": nearby_hotspots,
        "timestamp": datetime.utcnow().isoformat(),
    })


@api_bp.route("/weather", methods=["POST"])
def get_weather():
    """Get current weather for a location."""
    data = request.get_json(force=True)
    lat = float(data.get("lat", 0))
    lon = float(data.get("lon", 0))
    weather = current_app.weather_service.get_weather(lat, lon)
    return jsonify(weather)


@api_bp.route("/poi", methods=["POST"])
def get_poi():
    """Get nearby points of interest (police, hospital, etc.)."""
    data = request.get_json(force=True)
    lat = float(data.get("lat", 0))
    lon = float(data.get("lon", 0))
    radius = float(data.get("radius", 5000))  # meters
    categories = data.get("categories", [
        "police", "hospital", "pharmacy", "atm", "toilets", "public_transport"
    ])

    pois = current_app.poi_service.get_pois(lat, lon, radius, categories)
    return jsonify({"pois": pois, "count": len(pois)})


@api_bp.route("/route/safest", methods=["POST"])
def safest_route():
    """Calculate safest route between two points."""
    data = request.get_json(force=True)
    origin = (float(data["origin"]["lat"]), float(data["origin"]["lon"]))
    destination = (float(data["destination"]["lat"]), float(data["destination"]["lon"]))

    route = current_app.safety_service.compute_safest_route(origin, destination)
    return jsonify(route)


@api_bp.route("/report", methods=["POST"])
def submit_report():
    """Crowdsourced incident report."""
    data = request.get_json(force=True)
    # Store in database / forward to relevant service
    report = {
        "type": data.get("type"),          # accident, crime, hazard, etc.
        "lat": data.get("lat"),
        "lon": data.get("lon"),
        "description": data.get("description", ""),
        "severity": data.get("severity", 5),
        "timestamp": datetime.utcnow().isoformat(),
    }
    # Emit to all connected clients
    from backend.app import socketio
    socketio.emit("new_report", report, broadcast=True)
    return jsonify({"status": "received", "report": report})


@api_bp.route("/grid/safety", methods=["GET"])
def get_safety_grid():
    """Return safety grid as GeoJSON for heatmap layer (paginated)."""
    bounds = request.args
    min_lat = float(bounds.get("min_lat", 6.0))
    max_lat = float(bounds.get("max_lat", 38.0))
    min_lon = float(bounds.get("min_lon", 68.0))
    max_lon = float(bounds.get("max_lon", 98.0))

    grid_data = current_app.safety_service.get_grid_in_bounds(
        min_lat, max_lat, min_lon, max_lon
    )
    return jsonify(grid_data)