"""Phase F hardening that needs no database: limits, tokens, keys, CORS, photo metadata."""

import io
from types import SimpleNamespace

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from app.core import rate_limit
from app.core.config import Settings, settings
from app.core.security import create_access_token, decode_access_token
from app.main import alembic_head, app
from app.modules.images.service import strip_metadata

client = TestClient(app)


def _request(host="203.0.113.7"):
    return SimpleNamespace(client=SimpleNamespace(host=host))


def test_rate_limit_blocks_after_limit_per_address_with_retry_after(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    limit = rate_limit.RateLimit("test", limit=3, window_seconds=60)
    for _ in range(3):
        limit(_request())
    with pytest.raises(HTTPException) as blocked:
        limit(_request())
    assert blocked.value.status_code == 429
    assert 1 <= int(blocked.value.headers["Retry-After"]) <= 60
    limit(_request("198.51.100.1"))  # another address keeps its own allowance


def test_rate_limit_window_slides(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    clock = [1000.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: clock[0])
    limit = rate_limit.RateLimit("slide", limit=2, window_seconds=10)
    limit(_request())
    limit(_request())
    clock[0] += 10
    limit(_request())


def test_detect_endpoint_is_rate_limited_over_http(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    rate_limit.reset_all()
    codes = [client.post("/api/v1/ai/detect").status_code for _ in range(rate_limit.detect_limit.limit + 1)]
    assert codes[:-1] == [422] * rate_limit.detect_limit.limit
    assert codes[-1] == 429


def test_tokens_are_pyjwt_and_tampering_is_rejected():
    token = create_access_token({"sub": "7", "role": "USER"})
    assert decode_access_token(token)["sub"] == "7"
    forged = jwt.encode({"sub": "7", "exp": 4102444800}, "not-the-server-key", algorithm="HS256")
    with pytest.raises(HTTPException) as bad:
        decode_access_token(forged)
    assert bad.value.status_code == 401
    unsigned = jwt.encode({"sub": "7", "exp": 4102444800}, key=None, algorithm="none")
    with pytest.raises(HTTPException):
        decode_access_token(unsigned)


def test_development_without_key_gets_random_ephemeral_key():
    first = Settings(_env_file=None, ENVIRONMENT="development", SECRET_KEY="")
    second = Settings(_env_file=None, ENVIRONMENT="development", SECRET_KEY="")
    assert first.SECRET_KEY_EPHEMERAL and len(first.SECRET_KEY) == 64
    assert first.SECRET_KEY != second.SECRET_KEY
    assert "saferoute" not in first.SECRET_KEY


def test_production_without_key_refuses_to_start():
    config = Settings(_env_file=None, ENVIRONMENT="production", SECRET_KEY="", PERSISTENT_UPLOADS=True)
    assert not config.SECRET_KEY_EPHEMERAL
    with pytest.raises(ValueError):
        config.validate_production_security()


def test_cors_is_off_by_default_and_wildcard_blocked_in_production():
    assert Settings(_env_file=None).cors_origins == []
    assert Settings(_env_file=None, BACKEND_CORS_ORIGINS="http://a.test, http://b.test").cors_origins == [
        "http://a.test",
        "http://b.test",
    ]
    response = client.options(
        "/api/v1/ping", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert "access-control-allow-origin" not in response.headers
    config = Settings(
        _env_file=None, ENVIRONMENT="production", SECRET_KEY="k" * 64, PERSISTENT_UPLOADS=True, BACKEND_CORS_ORIGINS="*"
    )
    with pytest.raises(ValueError):
        config.validate_production_security()


def _jpeg_with_gps_rotated() -> bytes:
    image = Image.new("RGB", (60, 40), (120, 130, 140))
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation: rotate 90° clockwise to display
    exif[0x8825] = {1: "N", 2: (10.0, 45.0, 45.0), 3: "E", 4: (106.0, 39.0, 36.0)}  # GPS IFD
    exif[0x010F] = "PhoneMaker"
    out = io.BytesIO()
    image.save(out, "JPEG", exif=exif)
    return out.getvalue()


def test_uploaded_photo_loses_location_and_device_metadata_but_stays_upright():
    source = _jpeg_with_gps_rotated()
    assert Image.open(io.BytesIO(source)).getexif().get_ifd(0x8825), "fixture must carry GPS"
    cleaned, width, height = strip_metadata(source, "JPEG")
    result = Image.open(io.BytesIO(cleaned))
    exif = result.getexif()
    assert not exif.get_ifd(0x8825) and 0x010F not in exif and 0x0112 not in exif
    assert (width, height) == (40, 60) == result.size
    assert "exif" not in result.info and "xmp" not in result.info


def test_png_text_chunks_are_dropped():
    from PIL import PngImagePlugin

    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", "home address")
    out = io.BytesIO()
    Image.new("RGB", (8, 8)).save(out, "PNG", pnginfo=info)
    cleaned, _, _ = strip_metadata(out.getvalue(), "PNG")
    assert "Comment" not in Image.open(io.BytesIO(cleaned)).info


def test_readiness_compares_against_migration_head():
    assert alembic_head() == "0004_prediction_source"
