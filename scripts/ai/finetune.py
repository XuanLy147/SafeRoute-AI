"""Fine-tune the SafeRoute checkpoint on new labelled data and package a candidate.

Free GPU: a Kaggle notebook (no card needed; GPU quota is weekly). See
"model ai/training/README.md". The output is only a *candidate*: it replaces the
shipped model only after scripts/ai/evaluate.py shows it does better on a held-out
set that was not used for training.

Usage:
  python scripts/ai/finetune.py --data path/to/data.yaml --out runs/candidate \
      --epochs 50 --imgsz 640 --batch 16 --device 0
"""

import argparse
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLASSES = ["D00", "D10", "D20", "D40", "Repair"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path, help="Ultralytics data YAML with names D00..Repair")
    parser.add_argument("--base", type=Path, default=ROOT / "model ai" / "weights" / "best.pt")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="0", help="0 for the first GPU, cpu for a smoke run")
    parser.add_argument("--freeze", type=int, default=0, help="Freeze the first N layers (small datasets)")
    parser.add_argument("--patience", type=int, default=15)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    import torch
    import ultralytics
    import yaml
    from ultralytics import YOLO

    names = yaml.safe_load(args.data.read_text(encoding="utf-8")).get("names")
    names = [names[i] for i in sorted(names)] if isinstance(names, dict) else names
    if names != CLASSES:
        raise SystemExit(f"Dataset classes {names} must be exactly {CLASSES} in this order")

    model = YOLO(str(args.base))
    run = model.train(
        data=str(args.data), epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, device=args.device,
        freeze=args.freeze or None, patience=args.patience, seed=args.seed, deterministic=True,
        project=str(args.out), name="train", exist_ok=True, plots=True, verbose=False,
    )
    best = Path(run.save_dir) / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit("Training produced no best.pt")
    candidate = args.out / "candidate.pt"
    shutil.copyfile(best, candidate)
    card = {
        "status": "CANDIDATE - not shipped until evaluate.py on held-out data beats the current model",
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "base_weights_sha256": sha256(args.base),
        "candidate_sha256": sha256(candidate),
        "data": str(args.data),
        "params": {k: getattr(args, k) for k in ("epochs", "imgsz", "batch", "freeze", "patience", "seed")},
        "runtime": {"torch": torch.__version__, "ultralytics": ultralytics.__version__,
                    "cuda": torch.cuda.is_available()},
        "val_on_training_split": {
            "map50": round(float(run.box.map50), 4) if hasattr(run, "box") else None,
            "note": "Validation split of the training data; not evidence for shipping.",
        },
    }
    (args.out / "candidate.json").write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"candidate": str(candidate), "sha256": card["candidate_sha256"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
