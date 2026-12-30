"""Checks every request shares, made before any handler or query runs."""

import math
from typing import Annotated

from fastapi import HTTPException, Query, Request
from pydantic import AfterValidator, EmailStr

# One person, one account: the address is the same account however it is typed.
Email = Annotated[EmailStr, AfterValidator(str.lower)]

Offset = Annotated[int, Query(ge=0, le=1_000_000)]


def _storable(value) -> bool:
    """PostgreSQL text cannot hold NUL, and NaN or Infinity are not JSON numbers."""
    if isinstance(value, str):
        return "\x00" not in value
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(_storable(k) and _storable(v) for k, v in value.items())
    if isinstance(value, list):
        return all(map(_storable, value))
    return True


async def refuse_unstorable_input(request: Request) -> None:
    values = list(request.query_params.values())
    if "json" in request.headers.get("content-type", "") and await request.body():
        values.append(await request.json())  # Parsed once by FastAPI and kept on the request.
    if not _storable(values):
        raise HTTPException(422, "Dữ liệu chứa ký tự hoặc số không hợp lệ.")
