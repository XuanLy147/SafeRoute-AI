"""Second opinion from the server's own model on a submitted report photo.

The client sends the detections its user confirmed or corrected; anyone can claim
anything there. After a report with a photo is saved, the server runs the same
checkpoint on the stored (metadata-free) image and keeps that result separately,
marked SERVER. Reviewers can compare the two. It never changes the report's status
or severity, and any failure only means there is no second opinion.
"""

import json
import logging
from pathlib import Path

from app.core.config import settings
from app.db import session as db_session
from app.models.entities import AiDetection, AiPrediction, Report

logger = logging.getLogger(__name__)
SERVER, CLIENT = "SERVER", "CLIENT"


def session_factory():
    """Separate session: the request's own session is closed before background work runs."""
    return db_session.SessionLocal()


def verify_report_photo(report_id: int) -> None:
    from app.modules.ai.service import ai_service

    db = session_factory()
    try:
        if not ai_service.is_model_ready():
            return
        report = db.get(Report, report_id)
        if report is None or not report.images:
            return
        if any(p.source == SERVER for p in report.predictions):
            return  # already checked
        path = Path(settings.UPLOAD_DIR) / report.images[0].object_key
        result = ai_service.predict(path.read_bytes(), filename=path.name)
        prediction = AiPrediction(report_id=report.id, model_version=result.model_version, source=SERVER)
        db.add(prediction)
        db.flush()
        for d in result.detections:
            db.add(AiDetection(prediction_id=prediction.id, class_code=d.class_code,
                               confidence=d.confidence, bbox_xyxy=json.dumps(d.bbox)))
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Server AI check failed for report %s", report_id)
    finally:
        db.close()
