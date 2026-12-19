from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

EARTH_RADIUS_METERS = 6_371_000.0


def haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_METERS * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def point_in_polygon(lat: float, lon: float, polygon: list[list[float]]) -> bool:
    """Ray-casting point-in-polygon check. polygon = [[lat, lon], ...]."""
    n = len(polygon)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        yi, xi = polygon[i][0], polygon[i][1]
        yj, xj = polygon[j][0], polygon[j][1]
        intersects = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-12) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def polygon_centroid(polygon: list[list[float]]) -> tuple[float, float]:
    lat = sum(p[0] for p in polygon) / len(polygon)
    lon = sum(p[1] for p in polygon) / len(polygon)
    return lat, lon


@dataclass
class GeofenceEvalResult:
    passed: bool
    distance_meters: float | None
    matched_geofence_id: str | None
    risk_score: float
    risk_flags: list[str] = field(default_factory=list)


def evaluate_location_against_geofences(
    latitude: float,
    longitude: float,
    accuracy_meters: float,
    captured_at: datetime,
    is_mock_location: bool,
    geofences: list,
    max_staleness_seconds: int = 120,
    previous_reading: tuple[float, float, datetime] | None = None,
) -> GeofenceEvalResult:
    now = datetime.now(timezone.utc)
    if captured_at.tzinfo is None:
        captured_at = captured_at.replace(tzinfo=timezone.utc)
    age_seconds = (now - captured_at).total_seconds()

    risk_flags: list[str] = []
    risk_score = 0.0

    if age_seconds > max_staleness_seconds or age_seconds < -60:
        risk_flags.append("STALE_LOCATION")
        risk_score += 0.35

    if is_mock_location:
        risk_flags.append("MOCK_LOCATION_INDICATOR")
        risk_score += 0.60

    if accuracy_meters < 0:
        risk_flags.append("INVALID_GPS_ACCURACY")
        risk_score += 0.40
    elif accuracy_meters == 0.0:
        risk_flags.append("SUSPICIOUS_ZERO_ACCURACY")
        risk_score += 0.25

    if previous_reading is not None:
        prev_lat, prev_lon, prev_ts = previous_reading
        if prev_ts.tzinfo is None:
            prev_ts = prev_ts.replace(tzinfo=timezone.utc)
        dt = abs((captured_at - prev_ts).total_seconds())
        if 1 <= dt <= 3600:
            dist = haversine_distance_meters(prev_lat, prev_lon, latitude, longitude)
            speed_mps = dist / dt
            if speed_mps > 120.0:  # > 432 km/h impossible ground jump
                risk_flags.append("IMPOSSIBLE_TRAVEL_SPEED")
                risk_score += 0.50

    if not geofences:
        risk_flags.append("NO_GEOFENCE_CONFIGURED")
        return GeofenceEvalResult(
            passed=False, distance_meters=None, matched_geofence_id=None,
            risk_score=min(1.0, round(risk_score, 3)), risk_flags=risk_flags,
        )

    best_distance: float | None = None
    matched_id: str | None = None
    accuracy_failed = False

    for gf in geofences:
        if not gf.is_active:
            continue
        if accuracy_meters > gf.max_accuracy_meters:
            accuracy_failed = True
            continue
        if gf.geofence_type == "polygon" and gf.polygon_coords:
            inside = point_in_polygon(latitude, longitude, gf.polygon_coords)
            clat, clon = polygon_centroid(gf.polygon_coords)
            dist = haversine_distance_meters(latitude, longitude, clat, clon)
            if best_distance is None or dist < best_distance:
                best_distance = dist
            if inside:
                matched_id = str(gf.id)
                break
        elif gf.center_latitude is not None and gf.center_longitude is not None and gf.radius_meters is not None:
            dist = haversine_distance_meters(latitude, longitude, gf.center_latitude, gf.center_longitude)
            if best_distance is None or dist < best_distance:
                best_distance = dist
            if dist <= gf.radius_meters:
                matched_id = str(gf.id)
                break

    if matched_id is None:
        if accuracy_failed:
            risk_flags.append("INSUFFICIENT_GPS_ACCURACY")
        else:
            risk_flags.append("OUTSIDE_CAMPUS_GEOFENCE")
        risk_score += 0.40

    passed = (
        matched_id is not None
        and "STALE_LOCATION" not in risk_flags
        and "MOCK_LOCATION_INDICATOR" not in risk_flags
        and "IMPOSSIBLE_TRAVEL_SPEED" not in risk_flags
        and "INVALID_GPS_ACCURACY" not in risk_flags
    )

    return GeofenceEvalResult(
        passed=passed,
        distance_meters=round(best_distance, 2) if best_distance is not None else None,
        matched_geofence_id=matched_id,
        risk_score=min(1.0, round(risk_score, 3)),
        risk_flags=risk_flags,
    )
