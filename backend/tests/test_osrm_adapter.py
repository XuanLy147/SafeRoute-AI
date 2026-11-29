import httpx
import pytest

from app.modules.routing import osrm_adapter as module
from app.modules.routing.exceptions import InvalidCoordinatesError, NoRouteFoundError, RouteServiceQuotaError
from app.modules.routing.osrm_adapter import OsrmRoutesAdapter
from app.modules.routing.schemas import LatLng, TravelMode

A=LatLng(latitude=10,longitude=106)
B=LatLng(latitude=10.1,longitude=106.1)
def adapter(handler):
    module._last=0
    return OsrmRoutesAdapter(httpx.Client(transport=httpx.MockTransport(handler)))
def test_route_contract():
    def handler(req):
        assert "/routed-car/route/v1/driving/106.0,10.0;106.1,10.1" in str(req.url)
        assert req.headers["user-agent"].startswith("SafeRoute")
        return httpx.Response(200,json={"code":"Ok","routes":[{"distance":100,"duration":20,"geometry":"_p~iF~ps|U_ulLnnqC_mqNvxq`@"}]})
    routes=adapter(handler).compute_routes(A,B,TravelMode.DRIVE)
    assert len(routes)==1 and routes[0].distance_meters==100 and len(routes[0].coordinates)==3
def test_no_fake_routes():
    with pytest.raises(NoRouteFoundError):
        adapter(lambda r:httpx.Response(200,json={"code":"NoRoute"})).compute_routes(A,B,TravelMode.DRIVE)
def test_not_motorcycle():
    with pytest.raises(InvalidCoordinatesError):
        adapter(lambda r:pytest.fail("No request allowed")).compute_routes(A,B,TravelMode.TWO_WHEELER)
def test_throttle():
    module._last=module.time.monotonic()
    with pytest.raises(RouteServiceQuotaError):
        OsrmRoutesAdapter().compute_routes(A,B,TravelMode.DRIVE)


@pytest.mark.parametrize("status", [429, 500])
def test_upstream_errors(status):
    from app.modules.routing.exceptions import RoutingError
    with pytest.raises(RoutingError):
        adapter(lambda r: httpx.Response(status)).compute_routes(A, B)


@pytest.mark.parametrize("route", [
    {"distance": -1, "duration": 10, "geometry": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"},
    {"distance": 10, "duration": float("inf"), "geometry": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"},
    {"distance": 10, "duration": 10, "geometry": ""},
])
def test_invalid_metrics_and_geometry(route):
    import json

    from app.modules.routing.exceptions import RouteServiceError
    with pytest.raises(RouteServiceError):
        adapter(lambda r: httpx.Response(200, content=json.dumps({"code": "Ok", "routes": [route]}))).compute_routes(A, B)


def test_timeout():
    from app.modules.routing.exceptions import RouteServiceTimeoutError
    def fail(request):
        raise httpx.ReadTimeout("timeout", request=request)
    with pytest.raises(RouteServiceTimeoutError):
        adapter(fail).compute_routes(A, B)


def test_standalone_path(monkeypatch):
    monkeypatch.setenv("OSRM_URL_STYLE", "standard")
    def handler(request):
        assert request.url.path.startswith("/route/v1/driving/")
        return httpx.Response(200, json={"code": "NoRoute"})
    with pytest.raises(NoRouteFoundError):
        adapter(handler).compute_routes(A, B)
