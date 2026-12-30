import httpx
import pytest

from app.modules.routing import osrm_adapter as module
from app.modules.routing.exceptions import InvalidCoordinatesError, NoRouteFoundError, RouteServiceQuotaError
from app.modules.routing.osrm_adapter import OsrmRoutesAdapter
from app.modules.routing.schemas import LatLng, TravelMode

A=LatLng(latitude=10,longitude=106)
B=LatLng(latitude=10.1,longitude=106.1)
def adapter(handler):
    module._next=0
    module._cache.clear()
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
OK={"code":"Ok","routes":[{"distance":100,"duration":20,"geometry":"_p~iF~ps|U_ulLnnqC_mqNvxq`@"}]}


@pytest.fixture
def clock(monkeypatch):
    """Time that only moves when the adapter waits."""
    from types import SimpleNamespace
    now=[100.0]
    monkeypatch.setattr(module,"time",SimpleNamespace(
        monotonic=lambda:now[0],sleep=lambda s:now.__setitem__(0,now[0]+s)))
    return now


def point(i):
    return LatLng(latitude=11+i/100,longitude=106)


def test_people_asking_at_once_wait_their_turn_instead_of_being_refused(clock):
    calls=[]
    service=adapter(lambda r:calls.append(clock[0]) or httpx.Response(200,json=OK))
    for i in range(3):
        assert service.compute_routes(A,point(i))
    assert all(b-a>=1.1-1e-9 for a,b in zip(calls,calls[1:])) and len(calls)==3


def test_a_wait_longer_than_eight_seconds_is_refused(clock):
    service=adapter(lambda r:pytest.fail("No request allowed"))
    module._next=clock[0]+8.1
    with pytest.raises(RouteServiceQuotaError):
        service.compute_routes(A,B)
    assert module._next==pytest.approx(clock[0]+8.1)  # A refused request takes no turn.


def test_the_same_trip_within_a_minute_asks_the_provider_once(clock):
    calls=[]
    service=adapter(lambda r:calls.append(1) or httpx.Response(200,json=OK))
    first=service.compute_routes(A,B)
    assert service.compute_routes(A,B)==first and len(calls)==1
    service.compute_routes(A,B,TravelMode.WALK)
    assert len(calls)==2  # Another way of travelling is another trip.
    clock[0]+=61
    service.compute_routes(A,B)
    assert len(calls)==3


def test_failures_are_not_remembered(clock):
    answers=[httpx.Response(500),httpx.Response(200,json=OK)]
    service=adapter(lambda r:answers.pop(0))
    from app.modules.routing.exceptions import RoutingError
    with pytest.raises(RoutingError):
        service.compute_routes(A,B)
    assert len(service.compute_routes(A,B))==1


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
