"""Export reviewer-verified community reports as a YOLO dataset for fine-tuning.

This is how the model can learn Vietnamese roads: photos taken by users, labels the
user confirmed or corrected in the app, decision made by a reviewer.

Rules
- Only VERIFIED (or since RESOLVED) reports with a photo, created on or after --since. Set --since to the
  date the in-app privacy notice started telling users their photos may be used to
  improve the model; reports sent before that are never exported.
- Boxes come from the submitter's confirmed detections (AI box, user-chosen class).
  Photos labelled manually without boxes go to needs_boxes.csv for annotation instead.
- No account ids, names or emails. Location is rounded to about 1 km, enough to split
  train/validation by area (avoids near-duplicate leakage) without pinpointing anyone.
- Photos were already stripped of EXIF/GPS at upload.

Usage (from backend/, with DATABASE_URL and UPLOAD_DIR of the instance):
  python -m app.modules.ai.dataset_export --out ../exports/vn-2027-01 \
      --since 2027-01-01 --privacy-notice-covers-training
"""

import argparse
import csv
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.db.geo import point_to_coords
from app.models.entities import Report, ReportStatus

CLASSES = ["D00", "D10", "D20", "D40", "Repair"]


def _client_boxes(report: Report) -> list[tuple[int, list[float]]]:
    boxes = []
    for prediction in report.predictions:
        if prediction.source == "SERVER":
            continue
        for d in prediction.detections:
            if d.class_code in CLASSES:
                boxes.append((CLASSES.index(d.class_code), json.loads(d.bbox_xyxy)))
    return boxes


def export(db: Session, out: Path, since: datetime, upload_dir: str | None = None) -> dict:
    upload_dir = Path(upload_dir or settings.UPLOAD_DIR)
    (out / "images").mkdir(parents=True, exist_ok=False)
    (out / "labels").mkdir(parents=True)
    (out / "needs_boxes").mkdir(parents=True)
    reports = (
        db.query(Report)
        .options(selectinload(Report.images), selectinload(Report.predictions))
        .filter(Report.status.in_([ReportStatus.VERIFIED, ReportStatus.RESOLVED]), Report.observed_at >= since)
        .order_by(Report.id)
        .all()
    )
    rows, needs_boxes, missing = [], [], 0
    for r in reports:
        if not r.images:
            continue
        source = upload_dir / r.images[0].object_key
        if not source.is_file():
            missing += 1
            continue
        name = f"report-{r.id}{source.suffix.lower()}"
        lat, lon = point_to_coords(r.location)
        area = f"{round(lat, 2)},{round(lon, 2)}"
        boxes = _client_boxes(r)
        if not boxes:
            # Kept out of images/: without a label file YOLO would learn "no damage here".
            needs_boxes.append({"report_id": r.id, "image": name, "category_user": r.category_user, "area": area})
            shutil.copyfile(source, out / "needs_boxes" / name)
            continue
        shutil.copyfile(source, out / "images" / name)
        lines = [
            f"{cls} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}"
            for cls, (x1, y1, x2, y2) in boxes
        ]
        (out / "labels" / (Path(name).stem + ".txt")).write_text("\n".join(lines) + "\n", encoding="utf-8")
        rows.append({"report_id": r.id, "image": name, "boxes": len(boxes),
                     "classes": " ".join(sorted({CLASSES[c] for c, _ in boxes})), "area": area})

    for file, items, fields in (("manifest.csv", rows, ["report_id", "image", "boxes", "classes", "area"]),
                                ("needs_boxes.csv", needs_boxes, ["report_id", "image", "category_user", "area"])):
        with (out / file).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(items)
    (out / "data.yaml").write_text(
        "# SafeRoute community export; split train/val by the 'area' column of manifest.csv.\n"
        f"path: {out.resolve().as_posix()}\ntrain: images\nval: images\n"
        + "names:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(CLASSES)),
        encoding="utf-8",
    )
    summary = {"exported_with_boxes": len(rows), "needs_boxes": len(needs_boxes), "missing_files": missing,
               "since": since.isoformat(), "created": datetime.now(UTC).isoformat(timespec="seconds")}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="New, empty folder")
    parser.add_argument("--since", required=True, help="YYYY-MM-DD: privacy notice covering training took effect")
    parser.add_argument("--privacy-notice-covers-training", action="store_true",
                        help="Confirm the in-app notice tells users photos may be used to improve the model")
    args = parser.parse_args()
    if not args.privacy_notice_covers_training:
        parser.error("Refusing to export: confirm --privacy-notice-covers-training (see module docstring)")
    since = datetime.fromisoformat(args.since).replace(tzinfo=UTC)
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        print(json.dumps(export(db, args.out, since), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
