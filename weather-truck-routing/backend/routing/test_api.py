"""End-to-end test of POST /api/plan with the three external APIs mocked."""
import json
from datetime import date, timedelta
from itertools import count
from unittest.mock import patch

from django.test import SimpleTestCase

from .services import PlanError

PLACES = {
    "Chicago, IL": {"name": "Chicago, Illinois", "lat": 41.88, "lon": -87.63, "timezone": "America/Chicago"},
    "Dallas, TX": {"name": "Dallas, Texas", "lat": 32.78, "lon": -96.80, "timezone": "America/Chicago"},
}


def fake_osrm(counter):
    def osrm_routes(coords, alternatives):
        n = next(counter)
        line = [(coords[0][0] + (coords[-1][0] - coords[0][0]) * t / 20,
                 coords[0][1] + (coords[-1][1] - coords[0][1]) * t / 20) for t in range(21)]
        return [{"distance_mi": 960 + 40 * n, "duration_s": (15 + n) * 3600, "geometry": line}]
    return osrm_routes


def fake_weather(wind):
    def fetch_hourly(points, start, end):
        return {p: [(wind, 0.0, 0.0)] * 120 for p in points}
    return fetch_hourly


class PlanApiTests(SimpleTestCase):
    def post(self, **overrides):
        body = {"origin": "Chicago, IL", "destination": "Dallas, TX",
                "departure_date": (date.today() + timedelta(days=2)).isoformat(),
                "departure_time": "08:00", "load_lb": 45000}
        body.update(overrides)
        return self.client.post("/api/plan", json.dumps(body), content_type="application/json")

    @patch("routing.services.fetch_hourly", side_effect=fake_weather(40.0))
    @patch("routing.services.osrm_routes", side_effect=fake_osrm(count()))
    @patch("routing.services.geocode", side_effect=lambda q: PLACES[q])
    def test_returns_three_routes_with_checkpoints_and_forecast(self, *_):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual([r["id"] for r in data["routes"]], ["A", "B", "C"])
        self.assertEqual(sum(r["via_detour"] for r in data["routes"]), 2)  # OSRM gave 1, we added 2
        route = data["routes"][0]
        self.assertEqual([c["mile"] for c in route["checkpoints"]][:3], [0, 25, 50])
        self.assertEqual(len(route["checkpoints"][0]["hourly_risk"]), 49)
        # 40 mph wind + 45,000 lb load -> Severe everywhere (load rule), so all miles are Severe miles
        self.assertEqual({c["risk_label"] for c in route["checkpoints"]}, {"Severe"})
        self.assertAlmostEqual(route["severe_miles"], route["distance_mi"], delta=0.2)
        self.assertEqual(data["recommended"], "A")  # all tie on risk -> shortest time
        self.assertTrue(data["reason"])

    @patch("routing.services.fetch_hourly", side_effect=fake_weather(40.0))
    @patch("routing.services.osrm_routes", side_effect=fake_osrm(count()))
    @patch("routing.services.geocode", side_effect=lambda q: PLACES[q])
    def test_light_load_in_same_wind_is_only_high(self, *_):
        data = self.post(load_lb=20000).json()
        self.assertEqual({c["risk_label"] for c in data["routes"][0]["checkpoints"]}, {"High"})
        self.assertEqual(data["routes"][0]["severe_miles"], 0)

    @patch("routing.services.geocode", side_effect=PlanError("Could not find a city.", 404, "bad_city"))
    def test_bad_city_returns_a_clear_error(self, _):
        response = self.post(origin="Nowhereville")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "bad_city")

    def test_validation_error(self):
        response = self.post(load_lb=-5)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "validation")
