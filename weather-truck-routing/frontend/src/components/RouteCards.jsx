import { ROUTE_COLORS } from "../lib.js";

// The three longest roads of a route, in driving order, e.g. "I 55, I 44".
function mainRoads(roads) {
  const top = [...roads].sort((a, b) => b.miles - a.miles).slice(0, 3).map((x) => x.name);
  return [...new Set(roads.filter((x) => top.includes(x.name)).map((x) => x.name))].join(", ");
}

export default function RouteCards({ result, selected, onSelect }) {
  if (!result) {
    return <p className="empty">Enter your trip and choose “Plan safest route” to compare three routes.</p>;
  }
  return (
    <section>
      <p className="reason">
        <strong>Why Route {result.recommended}:</strong> {result.reason}
      </p>
      <div className="cards">
        {result.routes.map((r) => {
          const recommended = r.id === result.recommended;
          return (
            <article
              key={r.id}
              className={`card ${recommended ? "recommended" : ""} ${r.id === selected ? "selected" : ""}`}
              onClick={() => onSelect(r.id)}
            >
              <header>
                <span className="dot" style={{ background: ROUTE_COLORS[r.id] }} />
                <h3>Route {r.id}</h3>
                {r.via_detour && <span className="tag">detour</span>}
                {recommended && <span className="badge">✓ Recommended</span>}
              </header>
              {r.roads?.length > 0 && <p className="via">Via {mainRoads(r.roads)}</p>}
              <dl>
                <div><dt>Distance</dt><dd>{r.distance_mi.toLocaleString()} mi</dd></div>
                <div><dt>Travel time</dt><dd>{r.duration_label}</dd></div>
                <div><dt>ETA</dt><dd>{r.eta_label}</dd></div>
                <div><dt>Severe miles</dt><dd className="sev">{r.severe_miles} mi</dd></div>
                <div><dt>High miles</dt><dd className="high">{r.high_miles} mi</dd></div>
                <div>
                  <dt>Average risk</dt>
                  <dd><span className={`pill ${r.avg_risk_label.replace(" ", "").toLowerCase()}`}>{r.avg_risk_label}</span></dd>
                </div>
              </dl>
            </article>
          );
        })}
      </div>
    </section>
  );
}