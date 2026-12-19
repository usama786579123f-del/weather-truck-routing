import { useRef, useState } from "react";
import { planTrip } from "./api.js";
import PlanForm from "./components/PlanForm.jsx";
import MapView from "./components/MapView.jsx";
import ForecastSlider from "./components/ForecastSlider.jsx";
import RouteCards from "./components/RouteCards.jsx";
import RouteDetails from "./components/RouteDetails.jsx";

export default function App() {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);
  const [hour, setHour] = useState(0);
  const [focus, setFocus] = useState(null);
  const latestRequest = useRef(0); // ignores answers from older, superseded requests

  async function handlePlan(payload) {
    const requestId = ++latestRequest.current;
    // Start from a clean screen: no old routes, cards, popups or forecast while loading.
    setLoading(true);
    setError("");
    setResult(null);
    setSelected(null);
    setFocus(null);
    setHour(0);
    try {
      const data = await planTrip(payload);
      if (requestId !== latestRequest.current) return;
      setResult(data);
      setSelected(data.recommended);
      setHour(0);
      setFocus(null);
    } catch (err) {
      if (requestId !== latestRequest.current) return;
      setResult(null); // an error never leaves old results on screen
      setSelected(null);
      setFocus(null);
      setError(err.message);
    } finally {
      if (requestId === latestRequest.current) setLoading(false);
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <h1>Weather-Aware Truck Routing</h1>
      </header>

      <div className="layout">
        <aside className="panel">
          <PlanForm onSubmit={handlePlan} loading={loading} error={error} />
        </aside>

        <main className="main">
          <div className="map-wrap">
            <MapView result={result} selected={selected} hour={hour} focus={focus} />
            {loading && (
              <div className="overlay" role="status">
                <div className="spinner" />
                <p>Finding routes and loading weather…</p>
                <small>This can take 10–20 seconds.</small>
              </div>
            )}
          </div>
          <ForecastSlider result={result} hour={hour} onChange={setHour} />
        </main>
      </div>

      <RouteCards result={result} selected={selected} onSelect={setSelected} />
      <RouteDetails result={result} selected={selected} onFocus={(cp) => setFocus({ lat: cp.lat, lon: cp.lon, at: Date.now() })} />
    </div>
  );
}