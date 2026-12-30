"""OSRM adapter. Public FOSSGIS service is for small, single-process demos."""
import math
import os
import threading
import time

import httpx

from .exceptions import (
    InvalidCoordinatesError,
    NoRouteFoundError,
    RouteServiceConnectionError,
    RouteServiceError,
    RouteServiceQuotaError,
    RouteServiceTimeoutError,
)
from .polyline import decode_polyline
from .schemas import RouteCandidate, TravelMode

_lock = threading.Lock()
_next = 0.0  # When the provider may be asked again.
_cache: dict[tuple, tuple[float, list[RouteCandidate]]] = {}
SPACING_SECONDS = 1.1
MAX_WAIT_SECONDS = 8.0
CACHE_SECONDS = 60.0
CACHE_ENTRIES = 256


def _wait_for_turn() -> None:
    """One request at a time for the whole server; people asking together wait briefly in line."""
    global _next
    with _lock:
        now = time.monotonic()
        turn = max(now, _next)
        if turn - now > MAX_WAIT_SECONDS:
            raise RouteServiceQuotaError("Please wait before requesting another route")
        _next = turn + SPACING_SECONDS
    if turn > now:
        time.sleep(turn - now)


def _remembered(key) -> list[RouteCandidate] | None:
    """Road geometry only. Recorded hazards are read again for every comparison."""
    with _lock:
        kept = _cache.get(key)
        return kept[1] if kept and kept[0] > time.monotonic() else None


def _remember(key, routes: list[RouteCandidate]) -> None:
    with _lock:
        now = time.monotonic()
        for old in [k for k, v in _cache.items() if v[0] <= now]:
            del _cache[old]
        while len(_cache) >= CACHE_ENTRIES:
            del _cache[next(iter(_cache))]
        _cache[key] = (now + CACHE_SECONDS, routes)


class OsrmRoutesAdapter:
    def __init__(self, client=None):
        self.client = client
        self.base = os.getenv("OSRM_BASE_URL", "https://routing.openstreetmap.de").rstrip("/")
        self.url_style = os.getenv("OSRM_URL_STYLE", "fossgis")

    def compute_routes(self, origin, destination, travel_mode=TravelMode.DRIVE):
        # LatLng already enforces the coordinate ranges.
        if origin == destination:
            raise InvalidCoordinatesError("Origin and destination cannot be identical")
        profiles = {TravelMode.DRIVE: "car", TravelMode.BICYCLE: "bike", TravelMode.WALK: "foot"}
        if travel_mode not in profiles:
            raise InvalidCoordinatesError("OSRM demo does not support motorcycle routing")
        profile = profiles[travel_mode]
        if self.url_style not in ("fossgis", "standard"):
            raise RouteServiceError("Invalid OSRM URL style")
        # A standalone osrm-routed instance has one graph/profile. This app uses car.
        if self.url_style == "standard" and travel_mode != TravelMode.DRIVE:
            raise InvalidCoordinatesError("Configured standalone OSRM supports DRIVE only")
        prefix = f"/routed-{profile}" if self.url_style == "fossgis" else ""
        coords = f"{origin.longitude},{origin.latitude};{destination.longitude},{destination.latitude}"
        path = f"{prefix}/route/v1/driving/{coords}"
        key = (self.base, path)
        if (known := _remembered(key)) is not None:
            return known
        _wait_for_turn()
        if (known := _remembered(key)) is not None:  # Someone ahead asked for the same trip.
            return known
        client = self.client or httpx.Client(timeout=15)
        try:
            response = client.get(
                self.base + path,
                params={"alternatives": "true", "overview": "full", "geometries": "polyline", "steps": "false"},
                headers={"User-Agent": "SafeRouteAI-AcademicDemo/1.0"},
            )
            if response.status_code == 429:
                raise RouteServiceQuotaError("Routing service busy")
            if response.status_code != 200:
                raise RouteServiceError("Routing service unavailable")
            data = response.json()
            if data.get("code") == "NoRoute":
                raise NoRouteFoundError("No route found")
            if data.get("code") != "Ok":
                raise RouteServiceError("Invalid routing response")
            routes = []
            for i, route in enumerate(data.get("routes", []), 1):
                distance, duration = float(route["distance"]), float(route["duration"])
                points = decode_polyline(route["geometry"])
                if (len(points) < 2
                        or not all(math.isfinite(v) and v >= 0 for v in (distance, duration))
                        or not all(-90 <= lat <= 90 and -180 <= lon <= 180 for lat, lon in points)):
                    raise RouteServiceError("Invalid route geometry or metrics")
                routes.append(RouteCandidate(
                    id=f"route_{i}", summary=f"Tuyến {i} · OSRM",
                    distance_meters=round(distance), duration_seconds=round(duration),
                    polyline=route["geometry"], coordinates=points,
                ))
            if not routes:
                raise NoRouteFoundError("No route found")
            _remember(key, routes)
            return routes
        except httpx.TimeoutException:
            raise RouteServiceTimeoutError("Routing timed out") from None
        except httpx.RequestError:
            raise RouteServiceConnectionError("Routing unavailable") from None
        except (ValueError, KeyError, TypeError, AttributeError):
            raise RouteServiceError("Invalid routing response") from None
        finally:
            if self.client is None:
                client.close()
