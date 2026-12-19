import { formatTime } from "../lib.js";

export default function ForecastSlider({ result, hour, onChange }) {
  const max = result?.forecast_hours ?? 48;
  const label = result
    ? formatTime(Date.parse(result.departure_utc) + hour * 3600 * 1000, result.timezone)
    : "Plan a trip to enable the forecast";

  return (
    <section className="slider-card">
      <div className="slider-head">
        <strong>Weather forecast: next {max} hours</strong>
        <span>{result ? (hour === 0 ? "Departure · " : `+${hour} h · `) + label : label}</span>
      </div>
      <input
        type="range"
        min="0"
        max={max}
        step="1"
        value={hour}
        disabled={!result}
        onChange={(e) => onChange(Number(e.target.value))}
        aria-label="Hours after departure"
      />
      <div className="ticks">
        {[0, 12, 24, 36, 48].map((h) => (
          <span key={h}>{h === 0 ? "Departure" : `+${h} h`}</span>
        ))}
      </div>
      <p className="muted">The map colours show the weather risk at each checkpoint at that hour, for your load.</p>
    </section>
  );
}
