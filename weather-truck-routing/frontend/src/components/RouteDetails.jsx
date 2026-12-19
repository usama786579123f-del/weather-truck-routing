import { RISK, ROUTE_COLORS } from "../lib.js";

// Everything a driver needs in plain text: which roads to take, and the weather at every checkpoint.
export default function RouteDetails({ result, selected, onFocus }) {
  if (!result) return null;
  const route = result.routes.find((r) => r.id === selected);
  if (!route) return null;

  return (
    <section className="details">
      <div>
        <h3>
          <span className="dot" style={{ background: ROUTE_COLORS[route.id] }} />
          Route {route.id}: roads to take
        </h3>
        {route.roads.length ? (
          <ul className="roads">
            {route.roads.map((road, i) => (
              <li key={i}>
                <strong>{road.name}</strong>
                <span>{road.miles} mi</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">Road names are not available for this route.</p>
        )}
      </div>

      <div>
        <h3>Checkpoints every 25 miles (click a row to see it on the map)</h3>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Mile</th>
                <th>Arrival</th>
                <th>Wind</th>
                <th>Rain</th>
                <th>Snow</th>
                <th>Risk</th>
              </tr>
            </thead>
            <tbody>
              {route.checkpoints.map((cp, i) => (
                <tr key={i} onClick={() => onFocus(cp)}>
                  <td>{cp.mile}</td>
                  <td>{cp.arrival_label}</td>
                  <td>{cp.wind_mph} mph</td>
                  <td>{cp.rain_in_hr} in/hr</td>
                  <td>{cp.snow_in_hr} in/hr</td>
                  <td>
                    <span className="risk-chip" style={{ background: RISK[cp.risk].color }}>
                      {cp.risk_label}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}