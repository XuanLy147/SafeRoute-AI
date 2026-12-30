"""Polyline, coordinate and candidate handling. Scoring is in test_evidence_scoring."""

from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.modules.routing.exceptions import NoRouteFoundError
from app.modules.routing.fixtures import two_candidates
from app.modules.routing.osrm_adapter import OsrmRoutesAdapter
from app.modules.routing.polyline import calculate_bounds, decode_polyline, encode_polyline, to_geojson_linestring
from app.modules.routing.schemas import LatLng, RouteCandidate
from app.modules.routing.service import SAFE_ROUTE_DISCLAIMER, RoutingService

A, B = LatLng(latitude=10.7725, longitude=106.6980), LatLng(latitude=10.7599, longitude=106.6823)


def service(routes):
    adapter = Mock()
    adapter.compute_routes.return_value = routes
    return RoutingService(adapter)


def test_polyline_decode_and_encode_roundtrip():
    """Verify roundtrip fidelity of polyline encoding and decoding."""
    coords = [
        (10.77250, 106.69800),
        (10.76800, 106.69200),
        (10.76300, 106.68600),
        (10.75990, 106.68230),
    ]
    encoded = encode_polyline(coords)
    assert isinstance(encoded, str)
    assert len(encoded) > 0

    decoded = decode_polyline(encoded)
    assert len(decoded) == len(coords)
    for orig, dec in zip(coords, decoded):
        assert pytest.approx(orig[0], abs=1e-5) == dec[0]
        assert pytest.approx(orig[1], abs=1e-5) == dec[1]


def test_polyline_empty_handling():
    """Verify empty input handling for polyline functions."""
    assert decode_polyline("") == []
    assert encode_polyline([]) == ""


def test_calculate_bounds():
    """Verify bounding box calculation."""
    coords = [(10.1, 106.2), (10.5, 106.8), (10.3, 106.1)]
    min_lat, min_lng, max_lat, max_lng = calculate_bounds(coords)
    assert min_lat == 10.1
    assert max_lat == 10.5
    assert min_lng == 106.1
    assert max_lng == 106.8

    with pytest.raises(ValueError):
        calculate_bounds([])


def test_to_geojson_linestring_lon_lat_order():
    """CRITICAL: Verify GeoJSON format flips (lat, lon) to [lon, lat] for PostGIS."""
    coords = [(10.7725, 106.6980), (10.7599, 106.6823)]
    geojson = to_geojson_linestring(coords)
    assert geojson["type"] == "LineString"
    assert geojson["coordinates"] == [
        [106.6980, 10.7725],
        [106.6823, 10.7599],
    ]


def test_route_candidate_to_geojson():
    """Verify RouteCandidate.to_geojson() exports [lon, lat] LineString for PostGIS ST_GeomFromGeoJSON."""
    candidate = RouteCandidate(
        id="route_1",
        summary="Test",
        distance_meters=1000,
        duration_seconds=120,
        polyline="dummy",
        coordinates=[(10.7725, 106.6980), (10.7599, 106.6823)],
    )
    geojson = candidate.to_geojson()
    assert geojson["type"] == "LineString"
    assert geojson["coordinates"] == [
        [106.6980, 10.7725],
        [106.6823, 10.7599],
    ]


def test_coordinate_validation_out_of_bounds():
    """Verify out-of-bounds coordinates raise InvalidCoordinatesError or ValidationError."""
    with pytest.raises(ValidationError):
        LatLng(latitude=95.0, longitude=106.0)

    with pytest.raises(ValidationError):
        LatLng(latitude=10.0, longitude=190.0)


def test_service_defaults_to_free_osrm():
    assert isinstance(RoutingService().adapter, OsrmRoutesAdapter)


def test_candidates_pass_through_unchanged_and_unscored():
    routes = two_candidates()
    result = service(routes).candidates(A, B)
    assert [(r.id, r.duration_seconds, r.distance_meters, r.polyline) for r in result.routes] == [
        (r.id, r.duration_seconds, r.distance_meters, r.polyline) for r in routes
    ]
    assert all(r.risk is None and r.nearby_hazards is None for r in result.routes)
    assert result.risk_assessment_status == "UNAVAILABLE"
    assert result.recommended_route_id is None
    assert result.disclaimer == SAFE_ROUTE_DISCLAIMER


def test_one_provider_route_stays_one():
    assert len(service(two_candidates()[:1]).candidates(A, B).routes) == 1


def test_no_route_and_duplicate_ids_are_errors():
    with pytest.raises(NoRouteFoundError):
        service([]).candidates(A, B)
    with pytest.raises(ValueError, match="Duplicate candidate route IDs"):
        service([two_candidates()[0]] * 2).candidates(A, B)
