"""Clients for the three free external APIs: Open-Meteo geocoding, OSRM, Open-Meteo forecast."""
import requests
from django.core.cache import cache

from .geo import METERS_PER_MILE

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
HEADERS = {"User-Agent": "weather-aware-truck-routing/1.0 (coding assessment)"}
TIMEOUT_S = 30
WEATHER_CHUNK = 40  # locations per Open-Meteo request
CACHE_TTL_S = 30 * 60

# --- Unit conversion -------------------------------------------------------
# Open-Meteo returns metric values by default. We convert explicitly:
KMH_TO_MPH = 0.621371  # wind_speed_10m: km/h -> mph
MM_TO_INCH = 1 / 25.4  # rain, showers: millimetres per hour -> inches per hour
CM_TO_INCH = 1 / 2.54  # snowfall: centimetres per hour -> inches per hour


def convert_hour(wind_kmh, rain_mm, snow_cm):
    """Open-Meteo metric units -> (wind mph, rain in/hr, snow in/hr)."""
    return (wind_kmh * KMH_TO_MPH, rain_mm * MM_TO_INCH, snow_cm * CM_TO_INCH)


class PlanError(Exception):
    """An error with a user-friendly message and an HTTP status."""

    def __init__(self, message, status=400, code="error"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


def _api_down(service, exc=None):
    err = PlanError(
        f"{service} is not responding right now. Please try again in a minute.", 502, "api_down"
    )
    err.__cause__ = exc
    return err


def _request(url, params, service):
    try:
        response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        raise _api_down(service, exc)
    try:
        return response.status_code, response.json()
    except ValueError as exc:
        raise _api_down(service, exc)


def _get_json(url, params, service):
    status, data = _request(url, params, service)
    if status >= 500:
        raise _api_down(service)
    if status >= 400:
        reason = data.get("reason") if isinstance(data, dict) else None
        raise PlanError(reason or f"{service} rejected the request.", 400, "bad_request")
    return data


# --- Geocoding -------------------------------------------------------------
US_STATES = dict(
    pair.split(":")
    for pair in (
        "AL:Alabama,AK:Alaska,AZ:Arizona,AR:Arkansas,CA:California,CO:Colorado,"
        "CT:Connecticut,DE:Delaware,FL:Florida,GA:Georgia,HI:Hawaii,ID:Idaho,"
        "IL:Illinois,IN:Indiana,IA:Iowa,KS:Kansas,KY:Kentucky,LA:Louisiana,ME:Maine,"
        "MD:Maryland,MA:Massachusetts,MI:Michigan,MN:Minnesota,MS:Mississippi,"
        "MO:Missouri,MT:Montana,NE:Nebraska,NV:Nevada,NH:New Hampshire,NJ:New Jersey,"
        "NM:New Mexico,NY:New York,NC:North Carolina,ND:North Dakota,OH:Ohio,"
        "OK:Oklahoma,OR:Oregon,PA:Pennsylvania,RI:Rhode Island,SC:South Carolina,"
        "SD:South Dakota,TN:Tennessee,TX:Texas,UT:Utah,VT:Vermont,VA:Virginia,"
        "WA:Washington,WV:West Virginia,WI:Wisconsin,WY:Wyoming,DC:District of Columbia"
    ).split(",")
)
COUNTRY_ALIASES = {"US": "united states", "USA": "united states", "UK": "united kingdom"}


def _normalise_hint(hint):
    upper = hint.strip().upper()
    return US_STATES.get(upper, COUNTRY_ALIASES.get(upper, hint.strip())).lower()


def geocode(query):
    """'Dallas, TX' -> {'name', 'lat', 'lon', 'timezone'} using Open-Meteo geocoding.

    The API searches by city name only, so text after the first comma ("TX",
    "Texas", "USA") is used to pick the matching result.
    """
    parts = [p.strip() for p in query.split(",") if p.strip()]
    if not parts:
        raise PlanError("Please enter a city name.", 400, "bad_city")
    hints = [_normalise_hint(h) for h in parts[1:]]
    data = _get_json(
        GEOCODE_URL,
        {"name": parts[0], "count": 10, "language": "en", "format": "json"},
        "The geocoding service (Open-Meteo)",
    )
    for place in data.get("results") or []:
        fields = {
            str(place.get(key, "")).lower()
            for key in ("admin1", "admin2", "country", "country_code")
        }
        if all(h in fields for h in hints):
            label = ", ".join(filter(None, [place["name"], place.get("admin1")]))
            return {
                "name": label,
                "lat": place["latitude"],
                "lon": place["longitude"],
                "timezone": place.get("timezone", "UTC"),
            }
    raise PlanError(
        f'Could not find a city called "{query}". Try the form "City, ST", e.g. "Dallas, TX".',
        404,
        "bad_city",
    )


# --- Routing ---------------------------------------------------------------
def summarise_roads(osrm_route, min_miles=8.0):
    """Main roads of a route in driving order: [{'name': 'I 55', 'miles': 281.4}, ...].

    Uses the road number (ref) when there is one, otherwise the road name. Unnamed
    pieces (ramps, junctions) count towards the road before them; stretches shorter
    than `min_miles` are left out so the list stays readable.
    """
    merged = []
    for leg in osrm_route.get("legs", []):
        for step in leg.get("steps", []):
            label = (step.get("ref") or step.get("name") or "").split(";")[0].strip()
            miles = step.get("distance", 0) / METERS_PER_MILE
            if not label:
                if not merged:
                    continue
                label = merged[-1][0]
            if merged and merged[-1][0] == label:
                merged[-1][1] += miles
            else:
                merged.append([label, miles])
    major = []
    for label, miles in merged:
        if miles < min_miles:
            continue
        if major and major[-1][0] == label:
            major[-1][1] += miles
        else:
            major.append([label, miles])
    return [{"name": name, "miles": round(miles, 1)} for name, miles in major]


def osrm_routes(coords, alternatives):
    """Routes through [(lat, lon), ...]. Returns [] if no route exists.

    `alternatives` is 3 for "up to 3 routes" or False for a single route.
    Each route: {'distance_mi', 'duration_s', 'geometry': [(lat, lon), ...], 'roads': [...]}.
    """
    path = ";".join(f"{lon},{lat}" for lat, lon in coords)
    status, data = _request(
        f"{OSRM_URL}/{path}",
        {
            "alternatives": str(alternatives).lower(),
            "overview": "simplified",
            "geometries": "geojson",
            "steps": "true",
        },
        "The routing service (OSRM)",
    )
    code = data.get("code") if isinstance(data, dict) else None
    if code == "Ok":
        return [
            {
                "distance_mi": r["distance"] / METERS_PER_MILE,
                "duration_s": r["duration"],
                "geometry": [(lat, lon) for lon, lat in r["geometry"]["coordinates"]],
                "roads": summarise_roads(r),
            }
            for r in data["routes"]
        ]
    if code in ("NoRoute", "NoSegment"):
        return []
    raise _api_down("The routing service (OSRM)")


# --- Weather ---------------------------------------------------------------
def fetch_hourly(points, start_date, end_date):
    """Hourly weather for each (lat, lon) from 00:00 UTC on start_date to 23:00 UTC on end_date.

    Returns {point: [(wind_mph, rain_in_hr, snow_in_hr), ...]} where list index 0 is
    00:00 UTC on start_date. One call per chunk of locations; results are cached so
    repeated plans for the same corridor do not hit Open-Meteo again.
    """
    result, missing = {}, []
    for point in points:
        cached = cache.get(_cache_key(point, start_date, end_date))
        if cached is not None:
            result[point] = cached
        else:
            missing.append(point)

    for i in range(0, len(missing), WEATHER_CHUNK):
        chunk = missing[i : i + WEATHER_CHUNK]
        data = _get_json(
            FORECAST_URL,
            {
                "latitude": ",".join(str(p[0]) for p in chunk),
                "longitude": ",".join(str(p[1]) for p in chunk),
                "hourly": "wind_speed_10m,rain,showers,snowfall",
                "timezone": "UTC",
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
            },
            "The weather service (Open-Meteo)",
        )
        entries = data if isinstance(data, list) else [data]  # 1 location -> dict
        if len(entries) != len(chunk):
            raise _api_down("The weather service (Open-Meteo)")
        for point, entry in zip(chunk, entries):
            h = entry["hourly"]
            series = [
                # Open-Meteo can return null for hours it has no data for -> treat as 0.
                convert_hour(wind or 0, (rain or 0) + (showers or 0), snow or 0)
                for wind, rain, showers, snow in zip(
                    h["wind_speed_10m"], h["rain"], h["showers"], h["snowfall"]
                )
            ]
            cache.set(_cache_key(point, start_date, end_date), series, CACHE_TTL_S)
            result[point] = series
    return result


def _cache_key(point, start_date, end_date):
    return f"om:{point[0]}:{point[1]}:{start_date}:{end_date}"