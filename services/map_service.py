"""Interactive Leaflet.js + OpenStreetMap builder for AshaCare AI."""

from __future__ import annotations

import json
from typing import Any


def build_leaflet_map_html(
    center_lat: float,
    center_lon: float,
    zoom: int = 11,
    selected_label: str = "Selected Location",
    markers: list[dict[str, Any]] | None = None,
    enable_geolocation_btn: bool = True,
    height_px: int = 440,
) -> str:
    """Return self-contained HTML/JS rendering a Leaflet.js OpenStreetMap with markers and explicit-permission GPS."""
    marker_list = markers or []
    markers_json = json.dumps(marker_list, ensure_ascii=False)
    safe_label = json.dumps(selected_label, ensure_ascii=False)

    geo_btn_html = (
        '<button id="btn-geo" onclick="requestMyLocation()" '
        'style="background:#14243A;color:#fff;border:none;border-radius:10px;padding:7px 14px;'
        'font-weight:700;cursor:pointer;font-size:13px;">📍 Use My Current Location</button>'
        if enable_geolocation_btn
        else ""
    )

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8"/>
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <style>
            body {{ margin:0; padding:0; font-family: 'Plus Jakarta Sans', system-ui, sans-serif; }}
            #toolbar {{
                display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;
                background:#FAF8F2; padding:8px 12px; border:1px solid rgba(20,36,58,0.12);
                border-radius:12px 12px 0 0;
            }}
            #coords-box {{ font-size:12.5px; color:#14243A; font-weight:600; }}
            #geo-status {{ font-size:12px; color:#4E5D73; }}
            #map {{ width:100%; height:{height_px}px; border-radius:0 0 12px 12px; border:1px solid rgba(20,36,58,0.12); border-top:none; }}
        </style>
    </head>
    <body>
        <div id="toolbar">
            <div>
                <div id="coords-box">📌 Lat: {center_lat:.5f}, Lon: {center_lon:.5f} — {selected_label}</div>
                <div id="geo-status">Click anywhere on the map to inspect coordinates.</div>
            </div>
            {geo_btn_html}
        </div>
        <div id="map"></div>
        <script>
            const map = L.map('map').setView([{center_lat}, {center_lon}], {zoom});
            L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
                maxZoom: 19,
                attribution: '&copy; OpenStreetMap contributors'
            }}).addTo(map);

            let primaryMarker = L.marker([{center_lat}, {center_lon}]).addTo(map)
                .bindPopup("<b>" + {safe_label} + "</b><br/>Lat: {center_lat:.5f}, Lon: {center_lon:.5f}")
                .openPopup();

            const extraMarkers = {markers_json};
            extraMarkers.forEach(function(m) {{
                const color = m.color || '#63C7C0';
                const circle = L.circleMarker([m.lat, m.lon], {{
                    radius: m.radius || 8,
                    color: '#14243A',
                    weight: 1.5,
                    fillColor: color,
                    fillOpacity: 0.88
                }}).addTo(map);
                if (m.popup) {{
                    circle.bindPopup(m.popup);
                }}
            }});

            map.on('click', function(e) {{
                const lat = e.latlng.lat.toFixed(5);
                const lon = e.latlng.lng.toFixed(5);
                primaryMarker.setLatLng(e.latlng)
                    .setPopupContent("<b>Selected Point</b><br/>Lat: " + lat + ", Lon: " + lon)
                    .openPopup();
                document.getElementById('coords-box').innerText = "📌 Selected Lat: " + lat + ", Lon: " + lon;
                document.getElementById('geo-status').innerText = "Copy these coordinates into the Coordinate Panel below to save.";
            }});

            function requestMyLocation() {{
                const statusEl = document.getElementById('geo-status');
                if (!navigator.geolocation) {{
                    statusEl.innerText = "Geolocation is not supported by this browser. Use manual selection.";
                    return;
                }}
                statusEl.innerText = "Requesting browser location permission...";
                navigator.geolocation.getCurrentPosition(
                    function(pos) {{
                        const lat = pos.coords.latitude;
                        const lon = pos.coords.longitude;
                        const acc = Math.round(pos.coords.accuracy || 0);
                        map.setView([lat, lon], 14);
                        primaryMarker.setLatLng([lat, lon])
                            .setPopupContent("<b>Your Browser GPS Location</b><br/>Lat: " + lat.toFixed(5) + ", Lon: " + lon.toFixed(5) + "<br/>Accuracy: ~" + acc + "m")
                            .openPopup();
                        document.getElementById('coords-box').innerText = "📍 GPS Lat: " + lat.toFixed(5) + ", Lon: " + lon.toFixed(5);
                        statusEl.innerText = "Browser GPS acquired (~" + acc + "m accuracy).";
                    }},
                    function(err) {{
                        statusEl.innerText = "Location permission denied or unavailable (" + err.message + "). Please select manually.";
                    }},
                    {{ enableHighAccuracy: true, timeout: 10000 }}
                );
            }}
        </script>
    </body>
    </html>
    """
