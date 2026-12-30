import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api.v1.api import api_router
from app.core.config import settings
from app.core.validation import refuse_unstorable_input
from app.db.session import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("saferoute")
logging.getLogger("alembic").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.SECRET_KEY_EPHEMERAL:
        logger.warning("SECRET_KEY not set: using a random development key; sign-ins end on restart")
    from app.modules.ai.service import ai_service

    # Load the checkpoint once at startup, off the event loop. Failure leaves manual reporting.
    await asyncio.to_thread(ai_service.ensure_loaded)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "SafeRoute AI Backend API — Hackathon 24H COME FOR FOOD.\n"
        "Hỗ trợ báo cáo nguy cơ đường bộ (YOLOv12s RDD2022) và tìm kiếm tuyến đường an toàn ít nguy cơ (OSRM + PostGIS)."
    ),
    openapi_url="/api/v1/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
    dependencies=[Depends(refuse_unstorable_input)],
)

# CORS only matters to browsers. The Android client needs none, so it is off unless
# BACKEND_CORS_ORIGINS lists explicit web origins.
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )


@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse(status_code=409, content={"detail": "Conflicting persisted state"})


@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    logger.exception("Database error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable"})


@lru_cache(maxsize=1)
def alembic_head() -> str:
    """The newest migration in this build, read from the migrations folder."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    return ScriptDirectory.from_config(config).get_current_head()


# 3. Endpoint GET /health (Task T03 - P0)
@app.get("/health", tags=["System"])
def health_check():
    """
    Kiểm tra trạng thái hoạt động của hệ thống backend và cơ sở dữ liệu PostGIS.
    Không làm sập app nếu DB tạm thời chưa sẵn sàng.
    """
    db_status = "offline"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1;"))
            db_status = "connected"
    except Exception:
        db_status = "offline"

    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "database": db_status,
        "timestamp": datetime.now(UTC).isoformat(),
    }


# 4. Gắn router chính v1
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/ready", tags=["System"])
def readiness():
    from app.modules.ai.service import ai_service
    from app.modules.routing.evidence_scoring import REVISION, STATUS

    try:
        with engine.connect() as conn:
            revision = conn.scalar(text("SELECT version_num FROM alembic_version"))
            conn.execute(text("SELECT PostGIS_Version()"))
        if revision != alembic_head():
            return JSONResponse(status_code=503, content={"detail": "Migration required"})
    except Exception:
        return JSONResponse(status_code=503, content={"detail": "Dependencies unavailable"})
    return {
        "status": "ready",
        "ai_ready": ai_service.is_model_ready(),
        "risk_ready": True,
        "risk_policy_revision": REVISION,
        "risk_policy_status": STATUS,
    }
