"""Synthetic routes for tests and offline development. Not live provider responses."""

from .schemas import RouteCandidate

# Ben Thanh Market to Saigon University.
FIXTURE_ORIGIN = {"latitude": 10.7725, "longitude": 106.6980}
FIXTURE_DESTINATION = {"latitude": 10.7599, "longitude": 106.6823}


def two_candidates() -> list[RouteCandidate]:
    return [
        RouteCandidate(
            id="route_1", summary="Đ. Trần Hưng Đạo", distance_meters=2950, duration_seconds=450,
            polyline="c_w`AomfjSb[nd@f^nd@jRbV",
        ),
        RouteCandidate(
            id="route_2", summary="Đ. Võ Văn Kiệt và Đ. Nguyễn Văn Cừ", distance_meters=3480, duration_seconds=510,
            polyline="c_w`AomfjSzT_Xvj@vj@vj@~p@s]j\\",
        ),
    ]
