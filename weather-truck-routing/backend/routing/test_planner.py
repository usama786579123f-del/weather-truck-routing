from django.test import SimpleTestCase

from . import geo, planner
from .services import MM_TO_INCH, convert_hour, summarise_roads


class PlannerHelperTests(SimpleTestCase):
    def test_checkpoints_every_25_miles_and_a_final_point(self):
        geometry = [(0.0, 0.0), (0.0, 1.0)]  # about 69 miles along the equator
        total = 69.0
        marks = geo.checkpoints_along(geometry, total, 25.0)
        self.assertEqual([round(m[0]) for m in marks], [0, 25, 50, 69])
        self.assertAlmostEqual(marks[-1][2], 1.0, places=3)  # last point is the destination

    def test_segment_weights_add_up_to_the_route_distance(self):
        weights = geo.segment_weights([0, 25, 50, 69], 69)
        self.assertAlmostEqual(sum(weights), 69)

    def test_unit_conversion_from_open_meteo_metric_units(self):
        wind, rain, snow = convert_hour(100, 25.4, 2.54)
        self.assertAlmostEqual(wind, 62.1371, places=3)  # km/h -> mph
        self.assertAlmostEqual(rain, 1.0, places=6)  # mm -> in
        self.assertAlmostEqual(snow, 1.0, places=6)  # cm -> in
        self.assertAlmostEqual(MM_TO_INCH * 25.4, 1.0)

    def test_recommendation_order(self):
        def r(i, severe, high, avg, hours):
            return {"id": i, "severe_miles": severe, "high_miles": high,
                    "avg_risk_score": avg, "duration_h": hours}

        # Fewest Severe miles wins even if slower and with more High miles
        best, reason = planner.choose_recommended([r("A", 50, 0, 0.1, 10), r("B", 0, 300, 1.5, 30)])
        self.assertEqual(best["id"], "B")
        self.assertIn("Severe", reason)
        # tie on Severe -> fewest High miles
        best, _ = planner.choose_recommended([r("A", 0, 80, 0.1, 10), r("B", 0, 20, 0.9, 30)])
        self.assertEqual(best["id"], "B")
        # tie on both -> lowest average risk, then shortest time
        best, _ = planner.choose_recommended([r("A", 0, 0, 0.9, 10), r("B", 0, 0, 0.5, 30)])
        self.assertEqual(best["id"], "B")
        best, reason = planner.choose_recommended([r("A", 0, 0, 0.5, 30), r("B", 0, 0, 0.5, 20)])
        self.assertEqual(best["id"], "B")
        self.assertIn("travel time", reason)

    def test_road_summary_merges_steps_and_drops_short_stretches(self):
        mile = 1609.344

        def step(ref, name, miles):
            return {"ref": ref, "name": name, "distance": miles * mile}

        route = {"legs": [{"steps": [
            step("I 55", "Stevenson Expressway", 100),
            step("", "", 2),                      # ramp -> counts towards I 55
            step("I 55", "", 50),
            step("", "Local Road", 3),            # short named stretch -> dropped
            step("I 44;US 66", "Will Rogers", 200),
        ]}]}
        roads = summarise_roads(route)
        self.assertEqual([r["name"] for r in roads], ["I 55", "I 44"])
        self.assertAlmostEqual(roads[0]["miles"], 152.0, places=1)