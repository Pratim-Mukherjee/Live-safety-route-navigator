from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO
from flask_cors import CORS
from pathlib import Path
import sys
import argparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import Config
from backend.routes.api import api_bp
from backend.routes.socket_events import register_socket_events
from backend.services.safety_service import SafetyService
from backend.services.poi_service import POIService
from backend.services.weather_service import WeatherService

def create_app():
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).resolve().parent.parent / "frontend" / "templates"),
        static_folder=str(Path(__file__).resolve().parent.parent / "frontend" / "static"),
    )
    app.config.from_object(Config)
    CORS(app)

    app.safety_service = SafetyService()
    app.poi_service = POIService()
    app.weather_service = WeatherService()

    app.register_blueprint(api_bp, url_prefix="/api")

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/health")
    def health():
        return jsonify({"status": "healthy"})

    return app

parser = argparse.ArgumentParser()
parser.add_argument("--tunnel", action="store_true", help="Start ngrok tunnel")
args = parser.parse_args()

if args.tunnel:
    try:
        from pyngrok import ngrok
        tunnel = ngrok.connect(5000, bind_tls=True)
        print(f"🌍 Ngrok tunnel active at: {tunnel.public_url}")
    except Exception as e:
        print(f"Ngrok failed: {e}")

app = create_app()
socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")
register_socket_events(socketio, app)

if __name__ == "__main__":
    print("🛡️  India Safety Navigator starting...")
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)