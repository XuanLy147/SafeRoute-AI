from fastapi.testclient import TestClient

from app.main import app
from app.modules.routing.fixtures import FIXTURE_DESTINATION, FIXTURE_ORIGIN

client = TestClient(app)


def test_routing_compare_success(monkeypatch):
    """Kiểm tra gọi POST /api/v1/routes/compare trả về 200 OK kèm danh sách tuyến và đề xuất an toàn."""
    monkeypatch.setenv("ROUTING_PROVIDER", "osrm")
    from app.modules.routing.adapter import GoogleRoutesAdapter
    from app.modules.routing.fixtures import FIXTURE_GOOGLE_ROUTES_TWO_CANDIDATES
    from app.modules.routing.osrm_adapter import OsrmRoutesAdapter

    candidates = GoogleRoutesAdapter().parse_routes_response(FIXTURE_GOOGLE_ROUTES_TWO_CANDIDATES)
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
    assert "SafeRoute AI không cam kết tuyến đường an toàn tuyệt đối" in data["disclaimer"]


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
    from app.modules.routing.adapter import GoogleRoutesAdapter
    from app.modules.routing.fixtures import FIXTURE_GOOGLE_ROUTES_TWO_CANDIDATES
    from app.modules.routing.osrm_adapter import OsrmRoutesAdapter

    monkeypatch.delenv("ROUTING_PROVIDER", raising=False)
    candidates = GoogleRoutesAdapter().parse_routes_response(FIXTURE_GOOGLE_ROUTES_TWO_CANDIDATES)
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
