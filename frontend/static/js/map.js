/**
 * India Safety Navigator — Map Initialization
 */

let map;
let userMarker;
let radiusCircle;
let heatmapLayer;
let originMarker;
let destMarker;
let routeLine;
let poiMarkers = [];
let reportMarkers = [];

// ── Tile layers (realistic satellite) ──
const satelliteTiles = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    { attribution: "Esri", maxZoom: 19 }
);
const labelsLayer = L.tileLayer(
    "https://{s}.basemaps.cartocdn.com/light_only_labels/{z}/{x}/{y}{r}.png",
    { attribution: "CartoDB", maxZoom: 19, pane: "overlayPane" }
);
const streetTiles = L.tileLayer(
    "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    { attribution: "OSM", maxZoom: 19 }
);
const darkTiles = L.tileLayer(
    "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
    { attribution: "CartoDB", maxZoom: 19 }
);

const baseMaps = {
    "Satellite (Realistic)": satelliteTiles,
    "Streets": streetTiles,
    "Dark": darkTiles
};

function initMap() {
    map = L.map("map", {
        center: [22.9734, 78.6569],
        zoom: 5,
        zoomControl: false,
        layers: [satelliteTiles, labelsLayer],
    });
    L.control.layers(baseMaps, null, { position: "bottomleft" }).addTo(map);

    // Heatmap
    heatmapLayer = L.heatLayer([], {
        radius: 25, blur: 15, maxZoom: 10, max: 10,
        gradient: { 0.2: "#22c55e", 0.5: "#eab308", 0.8: "#ef4444" }
    }).addTo(map);

    // Load safety grid on moveend
    map.on("moveend", () => {
        if (AppState && AppState.heatmapVisible !== false) {
            loadSafetyGrid();
        }
    });

    // Prevent auto-centering when user pans/zooms
    window.userMovedMap = false;
    let idleTimer;
    map.on('dragstart', () => { window.userMovedMap = true; clearTimeout(idleTimer); });
    map.on('zoomstart', () => { window.userMovedMap = true; clearTimeout(idleTimer); });
    map.on('moveend', () => {
        clearTimeout(idleTimer);
        idleTimer = setTimeout(() => { window.userMovedMap = false; }, 30000);
    });
}

function loadSafetyGrid() {
    const bounds = map.getBounds();
    fetch(`/api/grid/safety?min_lat=${bounds.getSouth()}&max_lat=${bounds.getNorth()}&min_lon=${bounds.getWest()}&max_lon=${bounds.getEast()}`)
        .then(r => r.json())
        .then(data => {
            if (data.features) {
                const points = data.features.map(f => [
                    f.geometry.coordinates[1],
                    f.geometry.coordinates[0],
                    f.properties.risk_score / 10,
                ]);
                heatmapLayer.setLatLngs(points);
            }
        })
        .catch(console.error);
}

// ── User Marker ──
function updateUserMarker(lat, lon, heading) {
    if (!userMarker) {
        const icon = L.divIcon({
            className: "user-location-marker",
            html: `<div class="pulse-marker"></div>`,
            iconSize: [28, 28],
            iconAnchor: [14, 14],
        });
        userMarker = L.marker([lat, lon], { icon, zIndexOffset: 1000 }).addTo(map);
        userMarker.bindPopup("<b>📍 You are here</b>").openPopup();
    } else {
        userMarker.setLatLng([lat, lon]);
    }
}

function updateRadiusCircle(lat, lon) {
    if (radiusCircle) map.removeLayer(radiusCircle);
    radiusCircle = L.circle([lat, lon], {
        radius: 2000,
        color: "#06b6d4",
        weight: 2,
        opacity: 0.8,
        fillColor: "#06b6d4",
        fillOpacity: 0.05,
        dashArray: "8 6",
    }).addTo(map);
}

// ── POI Markers ──
function renderPOIMarkers(pois) {
    poiMarkers.forEach(m => map.removeLayer(m));
    poiMarkers = [];
    pois.forEach(p => {
        const icon = L.divIcon({
            className: "poi-marker",
            html: `<div style="background:${getCategoryColor(p.category)};width:28px;height:28px;border-radius:50%;text-align:center;line-height:28px;font-size:16px;border:2px solid white;">${p.icon}</div>`,
            iconSize: [32, 32],
            iconAnchor: [16, 16],
        });
        const marker = L.marker([p.lat, p.lon], { icon }).addTo(map);
        marker.bindPopup(`<b>${p.name}</b><br>${p.category} · ${p.distance_km} km`);
        poiMarkers.push(marker);
    });
}

// ── Route Rendering ──
function renderRoute(data) {
    if (routeLine) map.removeLayer(routeLine);
    if (data.type === "osrm" && data.routes.length > 0) {
        const route = data.routes[0];
        const coords = route.geometry.coordinates.map(c => [c[1], c[0]]);
        routeLine = L.polyline(coords, { color: "#06b6d4", weight: 6, opacity: 0.8 }).addTo(map);
        map.fitBounds(routeLine.getBounds(), { padding: [50, 50] });
        if (typeof DOM !== 'undefined') {
            DOM.routeSafety.textContent = route.properties.avg_safety + "/10";
            DOM.routeDistance.textContent = (route.distance / 1000).toFixed(1) + " km";
            DOM.routeEta.textContent = Math.round(route.duration / 60) + " min";
        }
    } else if (data.type === "fallback") {
        const coords = data.route.map(p => [p.lat, p.lon]);
        routeLine = L.polyline(coords, { color: "#f59e0b", weight: 5, opacity: 0.9 }).addTo(map);
        map.fitBounds(routeLine.getBounds(), { padding: [50, 50] });
    }
}

// ── Origin/Destination Markers ──
function setOriginMarker(lat, lon) {
    if (originMarker) map.removeLayer(originMarker);
    originMarker = L.marker([lat, lon], {
        icon: L.divIcon({ html: '<div style="background:#3b82f6;width:16px;height:16px;border-radius:50%;border:3px solid white;"></div>', iconSize: [22,22] })
    }).addTo(map).bindPopup("📍 Origin");
}

function setDestMarker(lat, lon) {
    if (destMarker) map.removeLayer(destMarker);
    destMarker = L.marker([lat, lon], {
        icon: L.divIcon({ html: '<div style="background:#ef4444;width:16px;height:16px;border-radius:50%;border:3px solid white;"></div>', iconSize: [22,22] })
    }).addTo(map).bindPopup("🎯 Destination");
}

function flyToLocation(lat, lon) {
    map.flyTo([lat, lon], 16, { duration: 1 });
}

function toggleHeatmapLayer(visible) {
    if (visible) {
        if (!map.hasLayer(heatmapLayer)) heatmapLayer.addTo(map);
        loadSafetyGrid();
    } else {
        if (map.hasLayer(heatmapLayer)) map.removeLayer(heatmapLayer);
    }
}

function addReportMarker(data) {
    const marker = L.marker([data.lat, data.lon], {
        icon: L.divIcon({ html: '⚠️', iconSize: [30,30] })
    }).addTo(map).bindPopup(`<b>${data.type}</b><br>${data.description}`);
    reportMarkers.push(marker);
    setTimeout(() => map.removeLayer(marker), 600000);
}

function getCategoryColor(category) {
    const colors = { police: "#3b82f6", hospital: "#ef4444", pharmacy: "#22c55e", atm: "#f59e0b", toilets: "#8b5cf6", public_transport: "#06b6d4", landmark: "#a855f7" };
    return colors[category] || "#94a3b8";
}