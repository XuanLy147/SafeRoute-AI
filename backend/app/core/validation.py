"""Checks every request shares, made before any handler or query runs."""

import math
from typing import Annotated

from fastapi import HTTPException, Query, Request
from pydantic import AfterValidator, EmailStr

# One person, one account: the address is the same account however it is typed.
Email = Annotated[EmailStr, AfterValidator(str.lower)]

Offset = Annotated[int, Query(ge=0, le=1_000_000)]


def _storable(root) -> bool:
    """PostgreSQL text holds neither NUL nor half an emoji, and NaN or Infinity are not JSON numbers."""
    waiting = [root]  # Not recursive: a body may be nested deeper than Python can call.
    while waiting:
        value = waiting.pop()
        if isinstance(value, str):
            if "\x00" in value or any("\ud800" <= c <= "\udfff" for c in value):
                return False
        elif isinstance(value, float):
            if not math.isfinite(value):
                return False
        elif isinstance(value, dict):
            waiting.extend(value.keys())
            waiting.extend(value.values())
        elif isinstance(value, list):
            waiting.extend(value)
    return True


async def refuse_unstorable_input(request: Request) -> None:
    values = list(request.query_params.values())
    if "json" in request.headers.get("content-type", "") and await request.body():
        try:
            values.append(await request.json())  # Parsed once by FastAPI and kept on the request.
        except (ValueError, RecursionError):
            raise HTTPException(422, "Nội dung gửi lên không phải JSON hợp lệ.") from None
    if not _storable(values):
        raise HTTPException(422, "Dữ liệu chứa ký tự hoặc số không hợp lệ.")
