/**
 * India Safety Navigator — Main Application
 */

const AppState = {
    currentPosition: null,
    currentSafety: null,
    tracking: false,
    watchId: null,
    activePOICategories: ["police","hospital","pharmacy","atm","landmark"],
    heatmapVisible: true,
    darkMode: true,
};

const DOM = {
    safetyBadge: document.getElementById("safety-badge"),
    badgeScore: document.getElementById("badge-score"),
    sosBtn: document.getElementById("sos-btn"),
    sosModal: document.getElementById("sos-modal"),
    sosConfirm: document.getElementById("sos-confirm"),
    sosCancel: document.getElementById("sos-cancel"),
    sosLocation: document.getElementById("sos-location"),
    locateBtn: document.getElementById("locate-btn"),
    heatmapToggle: document.getElementById("heatmap-toggle"),
    darkmodeToggle: document.getElementById("darkmode-toggle"),
    alertList: document.getElementById("alert-list"),
    poiList: document.getElementById("poi-list"),
    findSafestBtn: document.getElementById("find-safest-btn"),
    findFastestBtn: document.getElementById("find-fastest-btn"),
    originInput: document.getElementById("origin-input"),
    destInput: document.getElementById("dest-input"),
    routeInfo: document.getElementById("route-info"),
    routeSafety: document.getElementById("route-safety"),
    routeDistance: document.getElementById("route-distance"),
    routeEta: document.getElementById("route-eta"),
};

document.addEventListener("DOMContentLoaded", () => {
    initMap();
    initPOIFilters();
    initEventListeners();
    startTracking();
});

async function reverseGeocode(lat, lon) {
    try {
        const resp = await fetch(`https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lon}&format=json&zoom=18`);
        const data = await resp.json();
        return data.display_name || null;
    } catch(e) { return null; }
}

function initEventListeners() {
    DOM.sosBtn.addEventListener("click", openSOSModal);
    DOM.sosCancel.addEventListener("click", closeSOSModal);
    DOM.sosConfirm.addEventListener("click", sendSOS);

    DOM.locateBtn.addEventListener("click", () => {
        if (AppState.currentPosition) flyToLocation(AppState.currentPosition.lat, AppState.currentPosition.lon);
    });
    DOM.heatmapToggle.addEventListener("click", toggleHeatmap);
    DOM.darkmodeToggle.addEventListener("click", toggleDarkMode);

    DOM.findSafestBtn.addEventListener("click", () => {
        const originText = DOM.originInput.value.trim();
        const destText = DOM.destInput.value.trim();
        if (!destText) { alert("Enter destination"); return; }
        if (!originText && AppState.currentPosition) {
            routeFromCoordinates(AppState.currentPosition.lat, AppState.currentPosition.lon, destText, "safest");
        } else if (originText) {
            routeFromText(originText, destText, "safest");
        } else { alert("No origin – allow location or click map."); }
    });

    map.on("click", e => {
        const lat = e.latlng.lat, lon = e.latlng.lng;
        if (!DOM.originInput.value) {
            DOM.originInput.value = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
            setOriginMarker(lat, lon);
            reverseGeocode(lat, lon).then(name => { if(name) DOM.originInput.value = name; });
        } else if (!DOM.destInput.value) {
            DOM.destInput.value = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
            setDestMarker(lat, lon);
            reverseGeocode(lat, lon).then(name => { if(name) DOM.destInput.value = name; });
        }
    });
}

function initPOIFilters() {
    document.querySelectorAll(".chip").forEach(chip => {
        chip.addEventListener("click", () => {
            chip.classList.toggle("active");
            const cat = chip.dataset.category;
            if (chip.classList.contains("active")) {
                if (!AppState.activePOICategories.includes(cat)) AppState.activePOICategories.push(cat);
            } else {
                AppState.activePOICategories = AppState.activePOICategories.filter(c => c !== cat);
            }
            if (AppState.currentPosition) fetchNearbyPOIs(AppState.currentPosition.lat, AppState.currentPosition.lon);
        });
    });
}

function startTracking() {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(handlePosition, handleLocationError, { enableHighAccuracy:true, timeout:15000 });
    AppState.watchId = navigator.geolocation.watchPosition(handlePosition, handleLocationError, {
        enableHighAccuracy:true, timeout:15000, maximumAge:5000, distanceFilter:10
    });
}

function handlePosition(position) {
    const lat = position.coords.latitude, lon = position.coords.longitude;
    const speed = position.coords.speed ? position.coords.speed * 3.6 : 0;
    AppState.currentPosition = { lat, lon, speed };

    updateUserMarker(lat, lon, position.coords.heading);
    updateRadiusCircle(lat, lon);
    // Only auto-center if user hasn't dragged recently
    if (radiusCircle && (typeof window.userMovedMap === 'undefined' || !window.userMovedMap)) {
        map.flyToBounds(radiusCircle.getBounds(), { padding:[50,50], maxZoom:16, duration:1.5 });
    }
    if (!DOM.originInput.value) {
        reverseGeocode(lat, lon).then(name => {
            DOM.originInput.value = name || `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
        });
    }
    if (typeof socket !== "undefined" && socket.connected) {
        socket.emit("location_update", { lat, lon, speed, heading: position.coords.heading||0, accuracy: position.coords.accuracy, timestamp: new Date().toISOString() });
    }
    throttleFetchPOIs(lat, lon);
}

function handleLocationError(error) { console.error("Location error:", error); }

let lastPOIFetch = 0;
function throttleFetchPOIs(lat, lon) {
    const now = Date.now();
    if (now - lastPOIFetch > 5000) { lastPOIFetch = now; fetchNearbyPOIs(lat, lon); }
}

async function fetchNearbyPOIs(lat, lon) {
    try {
        const resp = await fetch("/api/poi", {
            method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({ lat, lon, radius:5000, categories:AppState.activePOICategories })
        });
        const data = await resp.json();
        renderPOIList(data.pois);
        renderPOIMarkers(data.pois);
    } catch(e) { console.error("POI fetch error:", e); }
}

function updateSafetyUI(data) {
    DOM.badgeScore.textContent = data.safety_score;
    DOM.safetyBadge.classList.remove("risk-moderate","risk-high");
    if (data.risk_level === "high") DOM.safetyBadge.classList.add("risk-high");
    else if (data.risk_level === "moderate") DOM.safetyBadge.classList.add("risk-moderate");
    if (data.alerts && data.alerts.length) {
        DOM.alertList.innerHTML = data.alerts.map(a => `<div class="alert-item alert-${a.type}"><i class="fas fa-${a.icon}"></i> ${a.message}</div>`).join("");
    } else {
        DOM.alertList.innerHTML = '<div class="alert-item" style="color:#22c55e">✅ Area appears safe</div>';
    }
}

function openSOSModal() {
    DOM.sosModal.classList.remove("hidden");
    if (AppState.currentPosition) DOM.sosLocation.innerHTML = `📍 ${AppState.currentPosition.lat.toFixed(5)}, ${AppState.currentPosition.lon.toFixed(5)}<br>🕐 ${new Date().toLocaleTimeString()}`;
}
function closeSOSModal() { DOM.sosModal.classList.add("hidden"); }
function sendSOS() { alert("🚨 Emergency alert sent!"); closeSOSModal(); }

function toggleHeatmap() {
    AppState.heatmapVisible = !AppState.heatmapVisible;
    DOM.heatmapToggle.classList.toggle("active", AppState.heatmapVisible);
    if (typeof toggleHeatmapLayer === "function") toggleHeatmapLayer(AppState.heatmapVisible);
}

function toggleDarkMode() {
    AppState.darkMode = !AppState.darkMode;
    document.body.style.filter = AppState.darkMode ? "none" : "invert(0.9) hue-rotate(180deg)";
    DOM.darkmodeToggle.querySelector("i").className = AppState.darkMode ? "fas fa-moon" : "fas fa-sun";
}

// ── Routing helpers ──
async function getCoordsFromString(str) {
    const match = str.match(/^(-?\d+\.?\d*),\s*(-?\d+\.?\d*)$/);
    if (match) return { lat: parseFloat(match[1]), lon: parseFloat(match[2]) };
    try {
        const resp = await fetch(`https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(str)}&format=json&limit=1&countrycodes=in`);
        const results = await resp.json();
        if (results.length) return { lat: parseFloat(results[0].lat), lon: parseFloat(results[0].lon) };
    } catch(e) {}
    return null;
}
async function routeFromCoordinates(originLat, originLon, destStr, mode) {
    const dest = await getCoordsFromString(destStr);
    if (!dest) { alert("Could not find destination"); return; }
    requestRoute(originLat, originLon, dest.lat, dest.lon, mode);
}
async function routeFromText(originStr, destStr, mode) {
    const origin = await getCoordsFromString(originStr);
    const dest = await getCoordsFromString(destStr);
    if (!origin || !dest) { alert("Could not resolve addresses"); return; }
    requestRoute(origin.lat, origin.lon, dest.lat, dest.lon, mode);
}
async function requestRoute(fromLat, fromLon, toLat, toLon, mode) {
    DOM.routeInfo.classList.remove("hidden");
    try {
        const resp = await fetch("/api/route/safest", {
            method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({ origin:{lat:fromLat,lon:fromLon}, destination:{lat:toLat,lon:toLon}, mode })
        });
        const data = await resp.json();
        renderRoute(data);
    } catch(err) { console.error("Route fetch error:", err); }
}

function renderPOIList(pois) {
    if (!pois || !pois.length) {
        DOM.poiList.innerHTML = '<p class="muted-text">No services/landmarks found</p>';
        return;
    }
    DOM.poiList.innerHTML = pois.slice(0,12).map(p => `
        <div class="poi-item" onclick="flyToLocation(${p.lat}, ${p.lon})">
            <span class="poi-icon">${p.icon}</span>
            <div class="poi-info"><div class="poi-name">${p.name}</div><div class="poi-distance">${p.distance_km} km · ${p.category}</div></div>
            <i class="fas fa-chevron-right" style="opacity:0.5"></i>
        </div>
    `).join("");
}