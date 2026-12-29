"""Fetch real candidate routes and build the response that evidence scoring completes."""

from typing import Protocol

from .exceptions import NoRouteFoundError
from .osrm_adapter import OsrmRoutesAdapter
from .schemas import EvaluatedRoute, LatLng, RouteCandidate, RouteCompareResponse, TravelMode

SAFE_ROUTE_DISCLAIMER = (
    "SafeRoute AI không cam kết tuyến đường an toàn tuyệt đối. "
    "Luôn quan sát điều kiện giao thông thực tế."
)


class RouteProvider(Protocol):
    """Any free route provider returning real candidates (OSRM by default)."""

    def compute_routes(
        self, origin: LatLng, destination: LatLng, travel_mode: TravelMode = TravelMode.DRIVE
    ) -> list[RouteCandidate]: ...


class RoutingService:
    def __init__(self, adapter: RouteProvider | None = None):
        self.adapter = adapter or OsrmRoutesAdapter()

    def candidates(
        self, origin: LatLng, destination: LatLng, travel_mode: TravelMode = TravelMode.DRIVE
    ) -> RouteCompareResponse:
        """Exactly the routes the provider returned: same count, order and ids, no invented
        alternative and no risk yet. assess_comparison() adds scores and the recommendation."""
        routes = self.adapter.compute_routes(origin=origin, destination=destination, travel_mode=travel_mode)
        if not routes:
            raise NoRouteFoundError("No route found between the two points")
        ids = [r.id for r in routes]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate candidate route IDs detected: {ids}")
        return RouteCompareResponse(
            origin=origin,
            destination=destination,
            travel_mode=travel_mode,
            routes=[
                EvaluatedRoute(
                    id=r.id,
                    summary=r.summary,
                    distance_meters=r.distance_meters,
                    duration_seconds=r.duration_seconds,
                    polyline=r.polyline,
                )
                for r in routes
            ],
            disclaimer=SAFE_ROUTE_DISCLAIMER,
            risk_assessment_status="UNAVAILABLE",
        )
