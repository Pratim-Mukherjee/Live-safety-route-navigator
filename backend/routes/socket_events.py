from flask_socketio import SocketIO, emit
from flask import current_app, request
from datetime import datetime

def register_socket_events(socketio: SocketIO, app):
    @socketio.on("connect")
    def handle_connect(auth=None):
        print(f"🔗 Client connected: {request.sid}")
        emit("connected", {"status": "connected", "sid": request.sid})

    @socketio.on("disconnect")
    def handle_disconnect():
        print(f"❌ Client disconnected: {request.sid}")

    @socketio.on("location_update")
    def handle_location_update(data):
        lat = float(data.get("lat", 0))
        lon = float(data.get("lon", 0))
        speed = float(data.get("speed", 0))
        heading = float(data.get("heading", 0))

        safety = current_app.safety_service.get_safety_score(lat, lon)
        weather = current_app.weather_service.get_weather(lat, lon)
        pois = current_app.poi_service.get_pois(
            lat, lon, radius=3000,
            categories=["police", "hospital", "pharmacy", "atm", "landmark"]
        )

        response = {
            "safety_score": safety["score"],
            "risk_level": safety["risk_level"],
            "weather": weather,
            "nearby_pois": pois[:10],
            "alerts": _generate_alerts(safety, weather),
            "timestamp": datetime.utcnow().isoformat(),
        }
        emit("safety_update", response)

    @socketio.on("request_route")
    def handle_route_request(data):
        origin = (float(data["origin"]["lat"]), float(data["origin"]["lon"]))
        destination = (float(data["destination"]["lat"]), float(data["destination"]["lon"]))
        route = current_app.safety_service.compute_safest_route(origin, destination)
        emit("route_result", route)

def _generate_alerts(safety, weather):
    alerts = []
    if safety["risk_level"] == "high":
        alerts.append({"type": "danger", "message": "⚠️ High risk area — stay alert and avoid isolated spots.", "icon": "exclamation-triangle"})
    elif safety["risk_level"] == "moderate":
        alerts.append({"type": "warning", "message": "⚡ Moderate risk — keep doors locked.", "icon": "exclamation-circle"})
    if weather.get("weathercode") in [45,48,51,53,55,61,63,65,80,81,82,95,96,99]:
        alerts.append({"type": "weather", "message": f"🌧️ {weather.get('description','Poor weather')} — drive carefully.", "icon": "cloud-rain"})
    if safety.get("accident_density", 0) > 0.7:
        alerts.append({"type": "accident", "message": "🚨 Accident‑prone zone ahead — reduce speed.", "icon": "car-crash"})
    return alerts