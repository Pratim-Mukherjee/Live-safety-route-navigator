const socket = io({
    transports: ["websocket", "polling"],
    reconnection: true,
    reconnectionAttempts: 10,
    reconnectionDelay: 1000,
});

socket.on("connect", () => console.log("🔗 Socket connected:", socket.id));
socket.on("disconnect", (reason) => console.warn("❌ Socket disconnected:", reason));

socket.on("safety_update", (data) => updateSafetyUI(data));
socket.on("route_result", (data) => renderRoute(data));
socket.on("new_report", (data) => {
    if (typeof addReportMarker === "function") addReportMarker(data);
});