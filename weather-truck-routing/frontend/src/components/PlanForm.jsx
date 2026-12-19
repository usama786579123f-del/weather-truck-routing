import { useState } from "react";

const tomorrow = () => {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return d.toLocaleDateString("en-CA"); // YYYY-MM-DD in local time
};

export default function PlanForm({ onSubmit, loading, error }) {
  const [origin, setOrigin] = useState("Chicago, IL");
  const [destination, setDestination] = useState("Dallas, TX");
  const [date, setDate] = useState(tomorrow());
  const [time, setTime] = useState("08:00");
  const [load, setLoad] = useState("45000");
  const [formError, setFormError] = useState("");

  function submit(e) {
    e.preventDefault();
    const weight = Number(load);
    if (!origin.trim() || !destination.trim()) return setFormError("Enter an origin and a destination.");
    if (!date || !time) return setFormError("Choose a departure date and time.");
    if (!Number.isFinite(weight) || weight < 0 || weight > 200000)
      return setFormError("Load weight must be between 0 and 200,000 lb.");
    setFormError("");
    onSubmit({
      origin: origin.trim(),
      destination: destination.trim(),
      departure_date: date,
      departure_time: time,
      load_lb: weight,
    });
  }

  return (
    <form onSubmit={submit} noValidate>
      <h2>Plan your trip</h2>
      <p className="muted">Compare three routes using the forecast for the hour you reach each point.</p>

      <label>
        Origin
        <input value={origin} onChange={(e) => setOrigin(e.target.value)} placeholder="City, ST" />
      </label>
      <label>
        Destination
        <input value={destination} onChange={(e) => setDestination(e.target.value)} placeholder="City, ST" />
      </label>
      <div className="row">
        <label>
          Departure date
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </label>
        <label>
          Time (origin local)
          <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
        </label>
      </div>
      <label>
        Load weight (lb)
        <input type="number" min="0" max="200000" step="100" value={load} onChange={(e) => setLoad(e.target.value)} />
      </label>

      <button type="submit" className="primary" disabled={loading}>
        {loading ? "Planning…" : "Plan safest route"}
      </button>

      {(formError || error) && (
        <p className="error" role="alert">
          {formError || error}
        </p>
      )}
    </form>
  );
}
