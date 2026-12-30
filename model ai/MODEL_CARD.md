# Model card — SafeRoute-YOLOv12s-v1.1

| | |
|---|---|
| File | `model ai/weights/best.pt`, 18,930,714 bytes |
| SHA-256 | `ab42e303396857560995dd0fd4d54262015ef77851709220c2f20ca5fc6a4f4c` |
| Architecture | YOLOv12s, 9.2 M parameters, 21.2 GFLOPs at 640 px |
| Classes (order) | `D00` longitudinal crack, `D10` transverse crack, `D20` alligator crack, `D40` pothole, `Repair` patched area |
| Runtime verified | Python 3.11, PyTorch 2.6.0+cpu, Ultralytics 8.4.21 |
| Used by | `POST /api/v1/ai/detect` (suggestions while drafting) and the server's own check of each report photo |

## Provenance

The team's notebook (`SafeRoute_AI_YOLOv12s_RDD2022_Kaggle_Test.ipynb`) loads
`rezzzq/yolo12s-road-damage-rdd2022` (file `yolo12s_RDD2022_best.pt`) from Hugging Face, and the
classes match. The checkpoint was therefore most likely trained by that third party on RDD2022,
not by this team. **Not verified here:** that the file hashes are identical, the exact training
recipe, and the model's licence. Check the licences of the model and of RDD2022 before any use
beyond a non-commercial demo.

## Intended use

A **suggestion** shown to the person reporting, who confirms or corrects it, and a second
opinion for reviewers. It never sets a report's status or severity. Confidence is not severity.
No detection does not mean the road is fine; manual reporting always remains available.

## Evaluation

Tool: `scripts/ai/evaluate.py` (all evidence in `model ai/evaluation/`).

**crddc22_china_spain_uav v2, test split** — 289 images, 780 boxes, CC BY 4.0, CPU, 640 px.

| Class | Boxes | Precision | Recall | mAP50 | mAP50-95 |
|---|---:|---:|---:|---:|---:|
| D00 | 179 | 0.26 | 0.20 | 0.10 | 0.03 |
| D10 | 117 | 0.47 | 0.62 | 0.52 | 0.23 |
| D20 | 31 | 0.17 | 0.32 | 0.10 | 0.03 |
| D40 | 364 | 0.23 | 0.07 | 0.05 | 0.01 |
| Repair | 89 | — (no predictions) | 0.00 | 0.10 | 0.06 |
| **All** | 780 | **0.43** | **0.24** | **0.17** | **0.07** |

At the backend's threshold (confidence 0.25) the per-class figures are essentially the same
(see `metrics.json`). CPU latency: median 164 ms, p90 232 ms per 640 px image (Intel i5-12450HX,
Docker).

What this does and does not show:
- The images are **drone views from above**, resized to 640×640; the app takes phone photos at
  street level. The failure is mostly **missed damage** (90% of potholes and 88% of repairs read
  as background), the pattern expected from a viewpoint the model was not trained on.
- The data comes from the same CRDDC2022 family as RDD2022, so some overlap with training images
  is possible; that would make these scores optimistic, not pessimistic.
- **Accuracy on phone photos of Vietnamese roads is unknown.** No such labelled set exists yet.
  Do not quote these numbers as field performance.

## Known limits

- Very weak on potholes (`D40`) and patched areas (`Repair`) outside its training viewpoint.
- No night, rain or flooded-road evidence.
- Classes outside the five (open drains, debris, flooding) are never detected; users label them
  manually.

## Improving it (free)

1. Collect: `python -m app.modules.ai.dataset_export` exports reviewer-verified community reports
   in YOLO format (only after the privacy notice covers training; see `training/README.md`).
2. Hold out a Vietnamese test set by area, never used for training.
3. Fine-tune on a free Kaggle GPU with `scripts/ai/finetune.py`.
4. Ship a candidate only if `evaluate.py` on the held-out set beats this card, then update the
   SHA-256 in `weights/best.pt.sha256`, `EXPECTED_SHA256` in `backend/app/modules/ai/service.py`
   and this card.
