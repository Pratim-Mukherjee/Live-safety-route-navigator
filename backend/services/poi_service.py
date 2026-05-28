from backend.utils.geo_utils import haversine_distance

# ═══════ Static landmark database (lat, lon, name) ═══════
STATIC_LANDMARKS = [
    (27.1751, 78.0421, "Taj Mahal, Agra"),
    (28.6129, 77.2295, "India Gate, Delhi"),
    (28.6562, 77.2410, "Red Fort, Delhi"),
    (28.5245, 77.1855, "Qutub Minar, Delhi"),
    (18.9218, 72.8347, "Gateway of India, Mumbai"),
    (19.0246, 72.8472, "Chhatrapati Shivaji Terminus, Mumbai"),
    (12.3109, 76.6368, "Mysore Palace"),
    (13.0090, 80.2400, "Kapaleeshwarar Temple, Chennai"),
    (22.5726, 88.3639, "Victoria Memorial, Kolkata"),
    (24.8314, 79.9123, "Khajuraho Temples"),
    (26.9248, 75.8222, "Hawa Mahal, Jaipur"),
    (26.9124, 75.7873, "City Palace, Jaipur"),
    (25.3151, 83.0098, "Sarnath, Varanasi"),
    (27.1795, 78.0212, "Agra Fort"),
    (18.5196, 73.8553, "Shaniwar Wada, Pune"),
    (23.0267, 72.5813, "Sabarmati Ashram, Ahmedabad"),
    (31.6200, 74.8765, "Golden Temple, Amritsar"),
    (17.3833, 78.4011, "Golconda Fort, Hyderabad"),
    (15.3345, 76.4600, "Hampi Monuments"),
    (19.8876, 86.0928, "Sun Temple, Konark"),
    (20.0262, 75.1789, "Ellora Caves"),
    (20.5518, 75.6962, "Ajanta Caves"),
    (9.9252, 78.1198, "Meenakshi Temple, Madurai"),
    (13.2154, 79.0994, "Tirupati Balaji Temple"),
    (11.9416, 79.8083, "Sri Aurobindo Ashram, Puducherry"),
    (26.4957, 88.7156, "Jaldapara National Park"),
    (27.3389, 88.6065, "Rumtek Monastery, Gangtok"),
    (34.0836, 74.7973, "Dal Lake, Srinagar"),
    (32.7266, 74.8570, "Vaishno Devi, Jammu"),
    (25.5940, 85.1376, "Mahabodhi Temple, Bodh Gaya"),
    (26.1585, 85.4438, "Nalanda University ruins"),
    (19.8878, 85.8237, "Jagannath Temple, Puri"),
    (21.1458, 79.0882, "Deekshabhoomi, Nagpur"),
    (23.2599, 77.4126, "Sanchi Stupa"),
    (26.2006, 92.9376, "Kamakhya Temple, Guwahati"),
    (25.5941, 91.8857, "Living Root Bridges, Meghalaya"),
    (11.6234, 92.7265, "Cellular Jail, Port Blair"),
    (28.5584, 77.2590, "Lotus Temple, Delhi"),
    (19.0799, 72.8780, "Marine Drive, Mumbai"),
    (13.0589, 80.2744, "Marina Beach, Chennai"),
    (22.3020, 73.1918, "Statue of Unity, Gujarat"),
    (27.4924, 77.6737, "Banke Bihari Temple, Vrindavan"),
    (28.6550, 77.2390, "Jama Masjid, Delhi"),
    (18.9448, 72.7947, "Elephanta Caves, Mumbai"),
    (10.8505, 76.2711, "Guruvayur Temple, Kerala"),
    (8.5241, 76.9366, "Padmanabhaswamy Temple, Thiruvananthapuram"),
    (25.2820, 82.9569, "Dashashwamedh Ghat, Varanasi"),
    (30.7333, 76.7794, "Rock Garden, Chandigarh"),
    (31.1048, 77.1734, "The Ridge, Shimla"),
    (15.3647, 75.1240, "Dudhsagar Falls, Goa"),
    (25.9091, 93.7266, "Dimapur Railway Station"),
    (25.8839, 93.7711, "Dimapur Airport"),
    (25.9132, 93.7426, "Ao Khel, Dimapur"),
    (25.9215, 93.7478, "Indisen Village, Dimapur"),
    (25.9188, 93.7405, "Ao Kashiram, Dimapur"),

    (25.9049, 93.7318, "St. John's Higher Secondary Residential School, Dimapur"),
]

class POIService:
    def __init__(self):
        pass   # no network needed

    def get_pois(self, lat, lon, radius=5000, categories=None):
        if categories is None:
            categories = ["police","hospital","pharmacy","atm","landmark"]
        pois = []
        # Only landmarks are populated; other categories return empty but valid
        if "landmark" in categories:
            for lm_lat, lm_lon, name in STATIC_LANDMARKS:
                dist_km = haversine_distance(lat, lon, lm_lat, lm_lon)
                if dist_km <= radius / 1000.0:   # radius in metres, dist in km
                    pois.append({
                        "name": name,
                        "category": "landmark",
                        "icon": "🏛️",
                        "lat": lm_lat,
                        "lon": lm_lon,
                        "distance_km": round(dist_km, 2),
                        "address": "",
                        "opening_hours": "",
                        "phone": "",
                    })
        # For other categories, we return empty list – UI handles it gracefully
        return pois