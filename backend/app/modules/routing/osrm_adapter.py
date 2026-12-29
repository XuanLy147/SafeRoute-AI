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
_last = 0.0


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
        global _last
        # One process only for the public demo; reject instead of queuing unbounded work.
        with _lock:
            if time.monotonic() - _last < 1.1:
                raise RouteServiceQuotaError("Please wait before requesting another route")
            _last = time.monotonic()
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
