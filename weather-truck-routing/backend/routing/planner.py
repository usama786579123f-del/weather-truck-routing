"""Orchestrates one trip plan: geocode -> 3 routes -> checkpoints -> weather -> risk -> recommendation."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from . import geo, risk, services
from .services import PlanError

CHECKPOINT_MILES = 25.0
FORECAST_HOURS = 48  # heat-map slider range: 0..48 hours after departure
MAX_DAYS_AHEAD = 13  # Open-Meteo forecasts reach 16 days; keep room for the trip itself
# (sideways offset as a share of trip length, side) tried in order when OSRM returns < 3 routes
DETOUR_OFFSETS = [(0.15, 1), (0.15, -1), (0.30, 1), (0.30, -1), (0.50, 1), (0.50, -1)]


# --- Routes ------------------------------------------------------------------
def _is_distinct(candidate, routes):
    def differs(key):
        return all(abs(candidate[key] - r[key]) / r[key] > 0.01 for r in routes)

    return differs("distance_mi") or differs("duration_s")


def collect_routes(origin, destination):
    """Always return exactly 3 routes: OSRM alternatives first, via-point detours to fill gaps."""
    o, d = (origin["lat"], origin["lon"]), (destination["lat"], destination["lon"])
    routes = services.osrm_routes([o, d], alternatives=3)[:3]
    if not routes:
        raise PlanError("No drivable route was found between those two places.", 404, "no_route")
    for route in routes:
        route["via_detour"] = False

    spare = []  # detours that look almost identical to an existing route
    for fraction, side in DETOUR_OFFSETS:
        if len(routes) >= 3:
            break
        via = geo.via_point(o, d, routes[0]["geometry"], fraction, side)
        found = services.osrm_routes([o, via, d], alternatives=False)
        if not found:
            continue
        candidate = {**found[0], "via_detour": True}
        (routes if _is_distinct(candidate, routes) else spare).append(candidate)
    while len(routes) < 3 and spare:
        routes.append(spare.pop(0))
    if len(routes) < 3:
        raise PlanError("Could not build three route options for this trip.", 404, "no_route")
    return routes


# --- Recommendation ------------------------------------------------------------
CRITERIA = [
    ("severe_miles", "the fewest Severe miles", "mi"),
    ("high_miles", "the fewest High-risk miles", "mi"),
    ("avg_risk_score", "the lowest average risk", ""),
    ("duration_h", "the shortest travel time", "h"),
]


def choose_recommended(routes):
    """Best route = fewest Severe miles, then fewest High miles, then lowest average
    risk, then shortest travel time. Returns (route, one-line reason)."""
    best = min(routes, key=lambda r: tuple(r[key] for key, _, _ in CRITERIA))
    contenders = list(routes)
    for key, label, unit in CRITERIA:
        lowest = min(r[key] for r in contenders)
        remaining = [r for r in contenders if r[key] == lowest]
        if len(remaining) == 1:
            others = [r[key] for r in contenders if r is not remaining[0]]
            suffix = f" {unit}" if unit else ""
            return best, (
                f"Route {best['id']} has {label} "
                f"({lowest:g}{suffix} vs {min(others):g}{suffix} for the next best)."
            )
        contenders = remaining
    return best, f"Routes are tied on every criterion; Route {best['id']} listed first."


# --- Main entry point ------------------------------------------------------------
def _clamp_index(moment, series_start, length):
    index = round((moment - series_start).total_seconds() / 3600)
    return max(0, min(length - 1, index))


def _fmt_time(moment, tz):
    return moment.astimezone(tz).strftime("%b %d, %I:%M %p %Z")


def _fmt_duration(seconds):
    minutes = round(seconds / 60)
    return f"{minutes // 60} h {minutes % 60:02d} min"


def plan_trip(origin, destination, departure_date, departure_time, load_lb):
    start = services.geocode(origin)
    end = services.geocode(destination)
    if abs(start["lat"] - end["lat"]) < 0.01 and abs(start["lon"] - end["lon"]) < 0.01:
        raise PlanError("Origin and destination are the same place.", 400, "validation")

    # The departure time is read as local time at the origin.
    tz = ZoneInfo(start["timezone"])
    dep_utc = datetime.combine(departure_date, departure_time, tzinfo=tz).astimezone(timezone.utc)
    if dep_utc > datetime.now(timezone.utc) + timedelta(days=MAX_DAYS_AHEAD):
        raise PlanError(
            f"Forecasts only reach about {MAX_DAYS_AHEAD} days ahead. Pick an earlier departure.",
            400,
            "validation",
        )

    routes = collect_routes(start, end)
    marks_by_route = [
        geo.checkpoints_along(r["geometry"], r["distance_mi"], CHECKPOINT_MILES) for r in routes
    ]

    # One weather request window covering the whole trip and the 48 h slider range.
    last_eta = max(dep_utc + timedelta(seconds=r["duration_s"]) for r in routes)
    first_day = dep_utc.date()
    last_day = (max(dep_utc + timedelta(hours=FORECAST_HOURS), last_eta) + timedelta(hours=1)).date()
    points = sorted({(round(lat, 2), round(lon, 2)) for marks in marks_by_route for _, lat, lon in marks})
    series = services.fetch_hourly(points, first_day, last_day)
    series_start = datetime.combine(first_day, time.min, tzinfo=timezone.utc)

    out_routes = []
    for label, route, marks in zip("ABC", routes, marks_by_route):
        total = route["distance_mi"]
        weights = geo.segment_weights([m[0] for m in marks], total)
        checkpoints, levels = [], []
        for (mile, lat, lon), weight in zip(marks, weights):
            arrival = dep_utc + timedelta(seconds=route["duration_s"] * mile / total)
            hourly = series[(round(lat, 2), round(lon, 2))]
            # Weather for the hour the truck gets here (never "current" weather).
            wind, rain, snow = hourly[_clamp_index(arrival, series_start, len(hourly))]
            level = risk.checkpoint_risk(wind, rain, snow, load_lb)
            first = _clamp_index(dep_utc, series_start, len(hourly))
            hourly_risk = [
                risk.checkpoint_risk(*hourly[min(len(hourly) - 1, first + h)], load_lb)
                for h in range(FORECAST_HOURS + 1)
            ]
            levels.append(level)
            checkpoints.append(
                {
                    "mile": round(mile, 1),
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "segment_miles": round(weight, 1),
                    "arrival_label": _fmt_time(arrival, tz),
                    "wind_mph": round(wind, 1),
                    "rain_in_hr": round(rain, 3),
                    "snow_in_hr": round(snow, 3),
                    "risk": level,
                    "risk_label": risk.LEVEL_NAMES[level],
                    "hourly_risk": hourly_risk,
                }
            )
        eta = dep_utc + timedelta(seconds=route["duration_s"])
        avg = risk.average_risk(levels, weights)
        out_routes.append(
            {
                "id": label,
                "via_detour": route["via_detour"],
                "distance_mi": round(total, 1),
                "duration_h": round(route["duration_s"] / 3600, 2),
                "duration_label": _fmt_duration(route["duration_s"]),
                "eta_label": _fmt_time(eta, tz),
                "severe_miles": round(sum(w for lv, w in zip(levels, weights) if lv >= risk.SEVERE), 1),
                "high_miles": round(sum(w for lv, w in zip(levels, weights) if lv == risk.HIGH), 1),
                "avg_risk_score": round(avg, 2),
                "avg_risk_label": risk.level_from_score(avg),
                "roads": route.get("roads", []),
                "geometry": [[round(lat, 4), round(lon, 4)] for lat, lon in route["geometry"]],
                "checkpoints": checkpoints,
            }
        )

    best, reason = choose_recommended(out_routes)
    return {
        "origin": {"name": start["name"], "lat": start["lat"], "lon": start["lon"]},
        "destination": {"name": end["name"], "lat": end["lat"], "lon": end["lon"]},
        "timezone": start["timezone"],
        "departure_utc": dep_utc.isoformat(),
        "load_lb": load_lb,
        "forecast_hours": FORECAST_HOURS,
        "routes": out_routes,
        "recommended": best["id"],
        "reason": reason,
    }