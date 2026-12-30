"""Fetch real candidate routes and build the response that evidence scoring completes."""

from typing import Protocol

from .exceptions import NoRouteFoundError
from .osrm_adapter import OsrmRoutesAdapter
from .polyline import decode_polyline, meters_between
from .schemas import EvaluatedRoute, LatLng, RouteCandidate, RouteCompareResponse, TravelMode

SAFE_ROUTE_DISCLAIMER = (
    "Ứng dụng không cam kết tuyến đường an toàn tuyệt đối. "
    "Luôn quan sát điều kiện giao thông thực tế."
)

# A route that stops further than this from a chosen point does not lead there.
MAX_GAP_METERS = 5000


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
        """The routes the provider returned, same order and ids, without those that end far from a
        chosen point; no invented alternative and no risk yet. assess_comparison() adds scores and the recommendation."""
        routes = self.adapter.compute_routes(origin=origin, destination=destination, travel_mode=travel_mode)
        if not routes:
            raise NoRouteFoundError("No route found between the two points")
        ids = [r.id for r in routes]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate candidate route IDs detected: {ids}")
        gaps = {}
        for r in routes:
            points = r.coordinates or decode_polyline(r.polyline)
            gaps[r.id] = [
                round(meters_between(chosen.latitude, chosen.longitude, *end))
                for chosen, end in ((origin, points[0]), (destination, points[-1]))
            ]
        routes = [r for r in routes if max(gaps[r.id]) <= MAX_GAP_METERS]
        if not routes:
            raise NoRouteFoundError("No road near one of the chosen points")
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
                    origin_gap_meters=gaps[r.id][0],
                    destination_gap_meters=gaps[r.id][1],
                )
                for r in routes
            ],
            disclaimer=SAFE_ROUTE_DISCLAIMER,
            risk_assessment_status="UNAVAILABLE",
        )
