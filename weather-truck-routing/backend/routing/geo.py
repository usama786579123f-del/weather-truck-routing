"""Geometry helpers. Points are (lat, lon) tuples; distances in miles."""
import math

EARTH_RADIUS_MI = 3958.8
METERS_PER_MILE = 1609.344


def haversine_mi(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MI * math.asin(math.sqrt(h))


def checkpoints_along(geometry, total_miles, spacing=25.0):
    """Return [(mile, lat, lon)] at mile 0, 25, 50, ... plus the final point.

    The polyline length is rescaled to the routing engine's distance so the miles
    printed on screen match the route distance.
    """
    if len(geometry) < 2:
        geometry = [geometry[0], geometry[0]]
    cumulative = [0.0]
    for p, q in zip(geometry, geometry[1:]):
        cumulative.append(cumulative[-1] + haversine_mi(p, q))
    scale = total_miles / cumulative[-1] if cumulative[-1] > 0 else 0.0
    cumulative = [c * scale for c in cumulative]

    marks, mile = [], 0.0
    while mile < total_miles:
        marks.append(mile)
        mile += spacing
    marks.append(total_miles)

    points, i = [], 0
    for mark in marks:
        while i < len(cumulative) - 2 and cumulative[i + 1] < mark:
            i += 1
        span = cumulative[i + 1] - cumulative[i]
        f = 0.0 if span <= 0 else min(1.0, max(0.0, (mark - cumulative[i]) / span))
        (lat1, lon1), (lat2, lon2) = geometry[i], geometry[i + 1]
        points.append((mark, lat1 + (lat2 - lat1) * f, lon1 + (lon2 - lon1) * f))
    return points


def segment_weights(marks, total_miles):
    """Miles each checkpoint represents: the stretch halfway to its neighbours."""
    bounds = [0.0] + [(a + b) / 2 for a, b in zip(marks, marks[1:])] + [total_miles]
    return [bounds[i + 1] - bounds[i] for i in range(len(marks))]


def via_point(origin, destination, geometry, fraction, side):
    """A point beside the middle of a route, used to force a detour.

    `fraction` is the sideways offset as a share of the straight-line trip length;
    `side` is +1 or -1 (left / right of the direction of travel).
    """
    mid_lat, mid_lon = geometry[len(geometry) // 2]
    cos_lat = max(0.1, math.cos(math.radians((origin[0] + destination[0]) / 2)))
    dy = destination[0] - origin[0]
    dx = (destination[1] - origin[1]) * cos_lat
    length = math.hypot(dx, dy) or 1e-9
    perp_x, perp_y = -dy / length, dx / length  # unit vector, 90 degrees left
    shift = fraction * length  # in degrees
    lat = max(-85.0, min(85.0, mid_lat + side * perp_y * shift))
    lon = mid_lon + side * perp_x * shift / cos_lat
    return (lat, lon)
