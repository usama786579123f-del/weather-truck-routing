"""Weather-risk logic. Small, pure functions: no I/O, no Django, easy to unit-test.

Units: wind in mph, rain and snow in inches per hour, load in pounds.

Threshold convention (the spec's ranges overlap at their edges, so we pick one rule):
  * A value reaches a band when it is >= the band's lower bound
    (wind 25 is Moderate, wind 35 is High, rain 0.25 is High, ...).
  * The No Travel limits for rain and snow are strictly greater than, exactly as
    written in the spec (rain > 1.00, snow > 3.0). Wind uses >= 55.
"""

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)
LEVEL_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"]

# Lower bound of Moderate, High, Severe, No Travel (in that order).
WIND_STEPS = (25, 35, 45, 55)  # mph
RAIN_STEPS = (0.10, 0.25, 0.50, 1.00)  # in/hr
SNOW_STEPS = (0.5, 1.0, 2.0, 3.0)  # in/hr

# Load rules (pounds / mph)
MAX_LOAD_STRONG_WIND = 30_000  # wind 45-54 mph and heavier than this -> No Travel
MAX_LOAD_GUSTY_WIND = 40_000  # wind 35-44 mph and heavier than this -> at least Severe


def _band(value, steps, strict_top):
    """Return 0-4: how many steps `value` has reached."""
    level = LOW
    for index, step in enumerate(steps, start=1):
        is_top = index == len(steps)
        reached = value > step if (strict_top and is_top) else value >= step
        if reached:
            level = index
    return level


def wind_level(wind_mph):
    return _band(wind_mph, WIND_STEPS, strict_top=False)


def rain_level(rain_in_hr):
    return _band(rain_in_hr, RAIN_STEPS, strict_top=True)


def snow_level(snow_in_hr):
    return _band(snow_in_hr, SNOW_STEPS, strict_top=True)


def weather_level(wind_mph, rain_in_hr, snow_in_hr):
    """Worst of the three weather factors."""
    return max(wind_level(wind_mph), rain_level(rain_in_hr), snow_level(snow_in_hr))


def apply_load_rules(level, wind_mph, load_lb):
    """Raise the level for heavy loads in wind. Never lowers it."""
    if wind_mph >= WIND_STEPS[3]:  # >= 55 mph: No Travel for any load
        return NO_TRAVEL
    if wind_mph >= WIND_STEPS[2] and load_lb > MAX_LOAD_STRONG_WIND:  # 45-54 mph
        return NO_TRAVEL
    if wind_mph >= WIND_STEPS[1] and load_lb > MAX_LOAD_GUSTY_WIND:  # 35-44 mph
        return max(level, SEVERE)
    return level


def checkpoint_risk(wind_mph, rain_in_hr, snow_in_hr, load_lb):
    """Final risk level (0-4) for one checkpoint."""
    return apply_load_rules(
        weather_level(wind_mph, rain_in_hr, snow_in_hr), wind_mph, load_lb
    )


def average_risk(levels, weights):
    """Mileage-weighted mean risk level (0.0 - 4.0)."""
    total = sum(weights)
    if total <= 0:
        return 0.0
    return sum(level * weight for level, weight in zip(levels, weights)) / total


def level_from_score(score):
    """Nearest level name for an average score, e.g. 1.4 -> 'Moderate'."""
    return LEVEL_NAMES[max(LOW, min(NO_TRAVEL, int(score + 0.5)))]
