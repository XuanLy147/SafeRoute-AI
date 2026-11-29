"""Offline parser for recorded legacy route fixtures. Makes NO network calls.

The paid Google Routes provider was removed under the zero-cost policy
(AGENTS.md). Runtime routing uses OSRM only (osrm_adapter.py). This module
keeps coordinate validation and a parser for recorded fixtures used by tests.
Do not reintroduce HTTP calls to paid providers here.
"""

from typing import Any

from .exceptions import InvalidCoordinatesError, RouteServiceAuthError
from .polyline import decode_polyline
from .schemas import LatLng, RouteCandidate, TravelMode


def validate_coordinates(origin: LatLng, destination: LatLng) -> None:
    """Validate geographical coordinates."""
    if not (-90.0 <= origin.latitude <= 90.0 and -180.0 <= origin.longitude <= 180.0):
        raise InvalidCoordinatesError(f"Origin coordinates invalid: ({origin.latitude}, {origin.longitude})")
    if not (-90.0 <= destination.latitude <= 90.0 and -180.0 <= destination.longitude <= 180.0):
        raise InvalidCoordinatesError(
            f"Destination coordinates invalid: ({destination.latitude}, {destination.longitude})"
        )
    if origin.latitude == destination.latitude and origin.longitude == destination.longitude:
        raise InvalidCoordinatesError("Origin and destination cannot be identical")


class GoogleRoutesAdapter:
    """Legacy fixture parser kept for regression tests; the paid provider is disabled."""

    def _validate_coordinates(self, origin: LatLng, destination: LatLng) -> None:
        validate_coordinates(origin, destination)

    @staticmethod
    def _parse_duration(duration_raw: Any) -> int:
        """Parse a recorded duration string (e.g. '450s' or '3600.5s') to integer seconds."""
        if isinstance(duration_raw, (int, float)):
            return int(duration_raw)
        if isinstance(duration_raw, str):
            clean = duration_raw.rstrip("s")
            try:
                return round(float(clean))
            except ValueError:
                pass
        return 0

    def parse_routes_response(self, response_data: dict[str, Any]) -> list[RouteCandidate]:
        """Normalize raw Google Routes API JSON into a list of RouteCandidate models.

        Args:
            response_data: Parsed JSON dictionary of a recorded fixture.

        Returns:
            List of RouteCandidate objects.
        """
        raw_routes = response_data.get("routes", [])
        if not raw_routes:
            return []

        candidates: list[RouteCandidate] = []
        for idx, r in enumerate(raw_routes, start=1):
            route_id = f"route_{idx}"
            summary = r.get("description", "").strip() or f"Tuyến {idx}"
            distance_meters = int(r.get("distanceMeters", 0))
            duration_seconds = self._parse_duration(r.get("duration", 0))

            polyline_obj = r.get("polyline", {})
            encoded_polyline = polyline_obj.get("encodedPolyline", "")

            # Decode polyline into list of (lat, lon) coordinates
            coordinates = decode_polyline(encoded_polyline) if encoded_polyline else []

            # Extract warnings
            raw_warnings = r.get("warnings", [])
            warnings = [w if isinstance(w, str) else str(w) for w in raw_warnings]

            candidate = RouteCandidate(
                id=route_id,
                summary=summary,
                distance_meters=distance_meters,
                duration_seconds=duration_seconds,
                polyline=encoded_polyline,
                coordinates=coordinates,
                warnings=warnings,
            )
            candidates.append(candidate)

        return candidates

    def compute_routes(
        self,
        origin: LatLng,
        destination: LatLng,
        travel_mode: TravelMode = TravelMode.DRIVE,
    ) -> list[RouteCandidate]:
        """Always refuses: paid routing providers are permanently disabled (zero-cost policy)."""
        validate_coordinates(origin, destination)
        raise RouteServiceAuthError("Paid routing provider disabled by zero-cost policy; use OSRM")
