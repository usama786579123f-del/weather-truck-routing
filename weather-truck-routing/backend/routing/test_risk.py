from django.test import SimpleTestCase

from . import risk
from .risk import HIGH, LOW, MODERATE, NO_TRAVEL, SEVERE, checkpoint_risk


class RiskTests(SimpleTestCase):
    def test_low_when_everything_is_below_the_moderate_thresholds(self):
        self.assertEqual(checkpoint_risk(24.9, 0.09, 0.4, 20_000), LOW)
        self.assertEqual(checkpoint_risk(0, 0, 0, 0), LOW)

    def test_moderate_starts_exactly_at_each_lower_bound(self):
        self.assertEqual(checkpoint_risk(25, 0, 0, 20_000), MODERATE)
        self.assertEqual(checkpoint_risk(0, 0.10, 0, 20_000), MODERATE)
        self.assertEqual(checkpoint_risk(0, 0, 0.5, 20_000), MODERATE)

    def test_high_level_for_each_factor(self):
        self.assertEqual(checkpoint_risk(35, 0, 0, 20_000), HIGH)
        self.assertEqual(checkpoint_risk(0, 0.30, 0, 20_000), HIGH)
        self.assertEqual(checkpoint_risk(0, 0, 1.5, 20_000), HIGH)

    def test_severe_level_for_each_factor(self):
        self.assertEqual(checkpoint_risk(45, 0, 0, 20_000), SEVERE)
        self.assertEqual(checkpoint_risk(0, 0.75, 0, 20_000), SEVERE)
        self.assertEqual(checkpoint_risk(0, 0, 2.5, 20_000), SEVERE)

    def test_no_travel_wind_55_for_any_load_and_rain_snow_strictly_above_limit(self):
        self.assertEqual(checkpoint_risk(55, 0, 0, 1_000), NO_TRAVEL)
        self.assertEqual(checkpoint_risk(0, 1.01, 0, 20_000), NO_TRAVEL)
        self.assertEqual(checkpoint_risk(0, 0, 3.01, 20_000), NO_TRAVEL)
        # the spec says "> 1.00" and "> 3.0", so the limits themselves are still Severe
        self.assertEqual(checkpoint_risk(0, 1.00, 0, 20_000), SEVERE)
        self.assertEqual(checkpoint_risk(0, 0, 3.0, 20_000), SEVERE)

    def test_checkpoint_risk_is_the_worst_of_the_three_factors(self):
        self.assertEqual(checkpoint_risk(10, 0.30, 2.5, 20_000), SEVERE)
        self.assertEqual(checkpoint_risk(36, 0.12, 0.6, 20_000), HIGH)

    def test_load_rule_wind_45_to_54_over_30000_lb_is_no_travel(self):
        self.assertEqual(checkpoint_risk(50, 0, 0, 30_000), SEVERE)  # not over the limit
        self.assertEqual(checkpoint_risk(50, 0, 0, 30_001), NO_TRAVEL)
        self.assertEqual(checkpoint_risk(54.9, 0, 0, 45_000), NO_TRAVEL)

    def test_load_rule_wind_35_to_44_over_40000_lb_is_at_least_severe(self):
        self.assertEqual(checkpoint_risk(40, 0, 0, 40_000), HIGH)  # not over the limit
        self.assertEqual(checkpoint_risk(40, 0, 0, 40_001), SEVERE)
        self.assertEqual(checkpoint_risk(30, 0, 0, 60_000), MODERATE)  # wind too low for the rule
        # the rule only raises risk, it never lowers it
        self.assertEqual(checkpoint_risk(40, 0.8, 0, 60_000), SEVERE)
        self.assertEqual(checkpoint_risk(40, 0, 3.5, 60_000), NO_TRAVEL)

    def test_average_risk_is_weighted_by_miles(self):
        score = risk.average_risk([LOW, SEVERE], [75, 25])
        self.assertAlmostEqual(score, 0.75)
        self.assertEqual(risk.level_from_score(score), "Moderate")
