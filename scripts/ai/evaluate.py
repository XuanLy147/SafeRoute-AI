"""Evaluate a SafeRoute checkpoint on a labelled detection split and write the evidence.

Measures what the app actually relies on: per-class precision/recall/mAP, precision and
recall at the confidence the backend uses (0.25), the confusion matrix and CPU latency.
Runs locally at no cost (CPU is fine). Nothing is uploaded.

Usage (inside the pinned runtime: backend/requirements.txt + requirements-ai.txt):
  python scripts/ai/evaluate.py --coco DATASET/test/_annotations.coco.json \
      --name uav-test --source "crddc22_china_spain_uav v2 (Roboflow, CC BY 4.0)" \
      --caveat "Possible overlap with RDD2022 training data; drone viewpoint."

Accepts a COCO export (as Roboflow produces) or an Ultralytics data YAML (--yaml/--split).
"""

import argparse
import csv
import hashlib
import json
import shutil
import statistics
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLASSES = ["D00", "D10", "D20", "D40", "Repair"]
OPERATING_CONF = 0.25  # backend/app/modules/ai/service.py predict(conf=0.25)


def coco_to_yolo(coco_json: Path, out: Path) -> tuple[Path, int, int, dict]:
    """Write a YOLO dataset for one COCO split; classes are matched by name, not id."""
    data = json.loads(coco_json.read_text(encoding="utf-8"))
    by_name = {c["name"]: c["id"] for c in data["categories"]}
    to_model = {by_name[name]: i for i, name in enumerate(CLASSES) if name in by_name}
    images_dir, labels_dir = out / "images" / "test", out / "labels" / "test"
    images_dir.mkdir(parents=True)
    labels_dir.mkdir(parents=True)
    per_image: dict[int, list[str]] = {}
    counts = {name: 0 for name in CLASSES}
    skipped = 0
    images = {img["id"]: img for img in data["images"]}
    for ann in data["annotations"]:
        cls = to_model.get(ann["category_id"])
        img = images[ann["image_id"]]
        x, y, w, h = ann["bbox"]
        if cls is None or w <= 0 or h <= 0:
            skipped += 1
            continue
        W, H = img["width"], img["height"]
        line = f"{cls} {(x + w / 2) / W:.6f} {(y + h / 2) / H:.6f} {w / W:.6f} {h / H:.6f}"
        per_image.setdefault(img["id"], []).append(line)
        counts[CLASSES[cls]] += 1
    for img in images.values():
        src = coco_json.parent / img["file_name"]
        dst = images_dir / Path(img["file_name"]).name
        shutil.copyfile(src, dst)
        (labels_dir / (dst.stem + ".txt")).write_text("\n".join(per_image.get(img["id"], [])), encoding="utf-8")
    yaml = out / "data.yaml"
    yaml.write_text(
        f"path: {out.as_posix()}\ntrain: images/test\nval: images/test\ntest: images/test\n"
        + "names:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(CLASSES)),
        encoding="utf-8",
    )
    return yaml, len(images), sum(counts.values()), {"per_class": counts, "skipped_annotations": skipped}


def at_conf(curve, conf: float) -> list[float]:
    """Per-class value of an Ultralytics P or R curve (sampled on 1000 points over [0, 1])."""
    index = min(len(curve[0]) - 1, round(conf * (len(curve[0]) - 1)))
    return [float(row[index]) for row in curve]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", default=str(ROOT / "model ai" / "weights" / "best.pt"))
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--coco", type=Path, help="COCO annotation JSON of one split")
    group.add_argument("--yaml", type=Path, help="Ultralytics data YAML")
    parser.add_argument("--split", default="test")
    parser.add_argument("--name", required=True, help="Short run name, used for the output folder")
    parser.add_argument("--source", required=True, help="Dataset name, version and licence")
    parser.add_argument("--caveat", default="", help="Known limits: overlap with training data, domain, size")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--latency-images", type=int, default=30)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()

    import torch
    import ultralytics
    from ultralytics import YOLO

    weights = Path(args.weights)
    sha = hashlib.sha256(weights.read_bytes()).hexdigest()
    model = YOLO(str(weights))
    if [model.names[i] for i in range(len(model.names))] != CLASSES:
        raise SystemExit(f"Class order mismatch: {model.names}")

    work = Path(tempfile.mkdtemp(prefix="saferoute-eval-"))
    try:
        if args.coco:
            data_yaml, n_images, n_instances, label_stats = coco_to_yolo(args.coco, work / "data")
            split = "test"
        else:
            data_yaml, split, n_images, n_instances, label_stats = args.yaml, args.split, None, None, {}
        metrics = model.val(data=str(data_yaml), split=split, imgsz=args.imgsz, batch=8, device=args.device,
                            plots=True, project=str(work), name="val", verbose=False)
        box = metrics.box
        p_op, r_op = at_conf(box.p_curve, OPERATING_CONF), at_conf(box.r_curve, OPERATING_CONF)
        present = list(box.ap_class_index)
        per_class = {}
        for k, cls in enumerate(present):
            per_class[CLASSES[cls]] = {
                "precision": round(float(box.p[k]), 4), "recall": round(float(box.r[k]), 4),
                "map50": round(float(box.ap50[k]), 4), "map50_95": round(float(box.ap[k]), 4),
                f"precision_at_conf_{OPERATING_CONF}": round(p_op[k], 4),
                f"recall_at_conf_{OPERATING_CONF}": round(r_op[k], 4),
            }
        matrix = metrics.confusion_matrix.matrix.astype(int).tolist()

        images = []
        if args.coco:
            images = sorted((Path(data_yaml).parent / "images" / "test").glob("*"))[: args.latency_images]
        timings = []
        for i, image in enumerate(images):
            start = time.perf_counter()
            model.predict(str(image), imgsz=args.imgsz, conf=OPERATING_CONF, device=args.device, verbose=False)
            if i:  # first call includes warm-up
                timings.append((time.perf_counter() - start) * 1000)

        result = {
            "run": args.name, "date": datetime.now(UTC).isoformat(timespec="seconds"),
            "weights_sha256": sha, "dataset": args.source, "split": split, "caveat": args.caveat,
            "n_images": n_images, "n_instances": n_instances, "labels": label_stats,
            "runtime": {"python": sys.version.split()[0], "torch": torch.__version__,
                        "ultralytics": ultralytics.__version__, "device": args.device, "imgsz": args.imgsz},
            "overall": {"precision": round(float(box.mp), 4), "recall": round(float(box.mr), 4),
                        "map50": round(float(box.map50), 4), "map50_95": round(float(box.map), 4)},
            "per_class": per_class,
            "operating_conf": OPERATING_CONF,
            "confusion_matrix": {"labels": CLASSES + ["background"], "rows_predicted_cols_true": matrix},
            "latency_ms_cpu": None if not timings else {
                "n": len(timings), "median": round(statistics.median(timings), 1),
                "p90": round(sorted(timings)[int(0.9 * (len(timings) - 1))], 1)},
        }
        out = ROOT / "model ai" / "evaluation" / args.name
        out.mkdir(parents=True, exist_ok=True)
        (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        for plot in ("confusion_matrix_normalized.png", "BoxPR_curve.png", "PR_curve.png"):
            found = next((work / "val").glob(plot), None)
            if found:
                shutil.copyfile(found, out / plot)
        table = ROOT / "model ai" / "evaluation" / "results.csv"
        if not table.exists():
            shutil.copyfile(ROOT / "model ai" / "evaluation" / "results_template.csv", table)
        with table.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([
                "SafeRoute-YOLOv12s-v1.1", f"{args.name}:{split}", n_images, n_instances,
                result["overall"]["precision"], result["overall"]["recall"], result["overall"]["map50"],
                result["overall"]["map50_95"], result["latency_ms_cpu"]["median"] if timings else "",
                args.device, args.caveat,
            ])
        print(json.dumps(result["overall"] | {"latency": result["latency_ms_cpu"]}, ensure_ascii=False))
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
