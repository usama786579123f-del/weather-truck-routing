import { useEffect, useMemo, useRef, useState, useDeferredValue } from "react";
import {
  MapContainer, TileLayer, Polyline, CircleMarker, Circle, Popup, Pane, Tooltip, useMap, useMapEvents,
} from "react-leaflet";
import { RISK, ROUTE_COLORS } from "../lib.js";

const HEAT_RADIUS_M = 18000; // soft glow around each checkpoint (kept light so roads stay readable)

// New result -> fit all 3 routes. Picking a route -> zoom to that route.
function FitBounds({ result, selected }) {
  const map = useMap();
  const last = useRef(null);
  useEffect(() => {
    if (!result) return;
    const isNew = last.current !== result;
    last.current = result;
    const shown = isNew ? result.routes : result.routes.filter((r) => r.id === selected);
    map.fitBounds(shown.flatMap((r) => r.geometry), { padding: [30, 30] });
  }, [result, selected, map]);
  return null;
}

// Close any open checkpoint popup when the results are replaced or cleared.
function ClosePopups({ result }) {
  const map = useMap();
  useEffect(() => {
    map.closePopup();
  }, [result, map]);
  return null;
}

// Clicking a row in the checkpoint table flies the map to that point.
function FlyTo({ focus }) {
  const map = useMap();
  useEffect(() => {
    if (focus) map.flyTo([focus.lat, focus.lon], 10, { duration: 0.8 });
  }, [focus, map]);
  return null;
}

function ShowAll({ result }) {
  const map = useMap();
  if (!result) return null;
  return (
    <button
      type="button"
      className="show-all"
      onClick={() => map.fitBounds(result.routes.flatMap((r) => r.geometry), { padding: [30, 30] })}
    >
      Show all routes
    </button>
  );
}

// Checkpoint dots shrink when zoomed out so they never cover the route line.
function Checkpoints({ routes }) {
  const map = useMap();
  const [zoom, setZoom] = useState(map.getZoom());
  useMapEvents({ zoomend: () => setZoom(map.getZoom()) });
  const radius = zoom <= 5 ? 2 : zoom <= 7 ? 2.5 : 3.5;
  const border = zoom <= 5 ? 0.5 : 1;

  return routes.map((route) =>
    route.checkpoints.map((cp, i) => (
      <CircleMarker
        key={`${route.id}-${i}`}
        center={[cp.lat, cp.lon]}
        radius={radius}
        pathOptions={{ color: "#fff", weight: border, fillColor: RISK[cp.risk].color, fillOpacity: 1 }}
      >
        <Popup>
          <strong>Route {route.id} · mile {cp.mile}</strong>
          <br />
          Arrival: {cp.arrival_label}
          <br />
          Wind: {cp.wind_mph} mph
          <br />
          Rain: {cp.rain_in_hr} in/hr
          <br />
          Snow: {cp.snow_in_hr} in/hr
          <br />
          Risk: <strong>{cp.risk_label}</strong>
        </Popup>
      </CircleMarker>
    ))
  );
}

// Weather corridor: one soft circle per checkpoint, coloured by risk at the slider hour.
// Every hour's risk is already in the API response, so moving the slider never refetches.
function HeatLayer({ routes, hour }) {
  const circles = useMemo(
    () =>
      routes.flatMap((route) =>
        route.checkpoints.map((cp, i) => (
          <Circle
            key={`${route.id}-${i}`}
            center={[cp.lat, cp.lon]}
            radius={HEAT_RADIUS_M}
            interactive={false}
            pathOptions={{ stroke: false, fillColor: RISK[cp.hourly_risk[hour]].color, fillOpacity: 0.3 }}
          />
        ))
      ),
    [routes, hour]
  );
  return (
    <Pane name="heat" style={{ zIndex: 350 }}>
      {circles}
    </Pane>
  );
}

function Legend() {
  return (
    <div className="legend">
      {RISK.map((r) => (
        <div key={r.name}>
          <span className="dot" style={{ background: r.color }} /> {r.name}
        </div>
      ))}
    </div>
  );
}

export default function MapView({ result, selected, hour, focus }) {
  const heatHour = useDeferredValue(hour); // keeps the slider responsive on slower devices
  const routes = result?.routes ?? [];
  // Draw the selected route last so it sits on top of the others.
  const drawOrder = [...routes].sort((a, b) => (a.id === selected) - (b.id === selected));

  return (
    <MapContainer center={[39.5, -98.35]} zoom={4} scrollWheelZoom={false} className="map">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        maxZoom={19}
      />
      <FitBounds result={result} selected={selected} />
      <FlyTo focus={focus} />
      <ClosePopups result={result} />

      {result && <HeatLayer routes={routes} hour={heatHour} />}

      {/* Each route = white outline underneath + coloured line on top, so it stands out on any map */}
      {drawOrder.map((route) => {
        const isSelected = route.id === selected;
        return [
          <Polyline
            key={`${route.id}-casing`}
            positions={route.geometry}
            pathOptions={{ color: "#fff", weight: isSelected ? 10 : 7, opacity: 0.9 }}
          />,
          <Polyline
            key={`${route.id}-line`}
            positions={route.geometry}
            pathOptions={{
              color: ROUTE_COLORS[route.id],
              weight: isSelected ? 6 : 4,
              opacity: isSelected ? 1 : 0.8,
            }}
          />,
        ];
      })}

      <Checkpoints routes={drawOrder} />

      {result &&
        [result.origin, result.destination].map((place, i) => (
          <CircleMarker
            key={place.name + i}
            center={[place.lat, place.lon]}
            radius={9}
            pathOptions={{ color: "#1f2937", weight: 3, fillColor: "#fff", fillOpacity: 1 }}
          >
            <Tooltip permanent direction="top" offset={[0, -8]}>
              {place.name}
            </Tooltip>
          </CircleMarker>
        ))}

      <Legend />
      <ShowAll result={result} />
    </MapContainer>
  );
}