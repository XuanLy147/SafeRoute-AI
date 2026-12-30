from fastapi.testclient import TestClient

from app.main import app
from app.modules.routing.fixtures import FIXTURE_DESTINATION, FIXTURE_ORIGIN, two_candidates

client = TestClient(app)


def test_routing_compare_success(monkeypatch):
    """Kiểm tra gọi POST /api/v1/routes/compare trả về 200 OK kèm danh sách tuyến và đề xuất an toàn."""
    monkeypatch.setenv("ROUTING_PROVIDER", "osrm")
    from app.modules.routing.osrm_adapter import OsrmRoutesAdapter

    candidates = two_candidates()
    monkeypatch.setattr(OsrmRoutesAdapter, "compute_routes", lambda *a, **kw: candidates)
    payload = {
        "origin": FIXTURE_ORIGIN,
        "destination": FIXTURE_DESTINATION,
        "travel_mode": "DRIVE",
    }
    response = client.post("/api/v1/routes/compare", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "routes" in data
    assert len(data["routes"]) > 0
    assert "recommended_route_id" in data
    assert "disclaimer" in data
    assert "Ứng dụng không cam kết tuyến đường an toàn tuyệt đối" in data["disclaimer"]


def test_routing_compare_identical_coordinates_returns_400():
    """Điểm đi và điểm đến trùng nhau -> Bắt buộc 400 Bad Request."""
    payload = {
        "origin": FIXTURE_ORIGIN,
        "destination": FIXTURE_ORIGIN,
        "travel_mode": "TWO_WHEELER",
    }
    response = client.post("/api/v1/routes/compare", json=payload)
    assert response.status_code == 400
    assert "identical" in response.json()["detail"].lower() or "trùng" in response.json()["detail"].lower()


def test_routing_compare_invalid_coordinates_range_returns_422():
    """Tọa độ ngoài phạm vi hợp lệ [-90, 90] -> Pydantic validation trả về 422."""
    payload = {
        "origin": {"latitude": 999.0, "longitude": 106.6980},
        "destination": FIXTURE_DESTINATION,
        "travel_mode": "TWO_WHEELER",
    }
    response = client.post("/api/v1/routes/compare", json=payload)
    assert response.status_code == 422


def test_osrm_default_http_contract(monkeypatch):
    from app.modules.routing.osrm_adapter import OsrmRoutesAdapter

    monkeypatch.delenv("ROUTING_PROVIDER", raising=False)
    candidates = two_candidates()
    def compute(self, **kwargs):
        assert kwargs["travel_mode"].value == "DRIVE"
        return candidates
    monkeypatch.setattr(OsrmRoutesAdapter, "compute_routes", compute)
    response = client.post("/api/v1/routes/compare", json={
        "origin": FIXTURE_ORIGIN, "destination": FIXTURE_DESTINATION,
    })
    assert response.status_code == 200
    data = response.json()
    assert len(data["routes"]) == len(candidates)
    assert "OSRM" in data["disclaimer"]
    assert "https://www.openstreetmap.org/fixthemap" in data["disclaimer"]


def test_paid_routing_provider_is_rejected(monkeypatch):
    """Zero-cost policy: any provider other than free OSRM is refused, never called."""
    monkeypatch.setenv("ROUTING_PROVIDER", "google")
    response = client.post("/api/v1/routes/compare", json={
        "origin": FIXTURE_ORIGIN, "destination": FIXTURE_DESTINATION,
    })
    assert response.status_code == 503
    assert "OSRM" in response.json()["detail"]


def _compare_with_ends(monkeypatch, start, end):
    from app.modules.routing.osrm_adapter import OsrmRoutesAdapter
    from app.modules.routing.polyline import encode_polyline
    from app.modules.routing.schemas import RouteCandidate

    route = RouteCandidate(id="route_1", summary="x", distance_meters=2000, duration_seconds=300,
                           polyline=encode_polyline([start, end]), coordinates=[start, end])
    monkeypatch.setattr(OsrmRoutesAdapter, "compute_routes", lambda *a, **kw: [route])
    return client.post("/api/v1/routes/compare", json={
        "origin": {"latitude": 10.76, "longitude": 106.66}, "destination": {"latitude": 10.78, "longitude": 106.70}})


def test_route_says_how_far_it_ends_from_the_chosen_points(monkeypatch):
    # 0.01 degree of latitude is about 1112 m.
    route = _compare_with_ends(monkeypatch, (10.76, 106.66), (10.79, 106.70)).json()["routes"][0]
    assert route["origin_gap_meters"] == 0
    assert 1100 <= route["destination_gap_meters"] <= 1125


def test_route_that_ends_far_from_the_chosen_point_is_not_offered(monkeypatch):
    assert _compare_with_ends(monkeypatch, (10.76, 106.66), (10.83, 106.70)).status_code == 404
    assert _compare_with_ends(monkeypatch, (10.70, 106.66), (10.78, 106.70)).status_code == 404
