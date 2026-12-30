# Training a better model at no cost

Everything here runs on free resources: a Kaggle notebook with a free GPU (weekly quota, no
payment card; Kaggle asks for phone verification to enable GPU and internet), or a local CPU
for small smoke runs. Never use a paid cloud GPU (AGENTS.md §11).

## 1. Data

| Source | Use |
|---|---|
| Community export (`backend/app/modules/ai/dataset_export.py`) | Vietnamese street-level photos; the reason to retrain |
| RDD2022 (public, check its licence page) | Keeps general skill; mix in so the model does not forget |
| crddc22_china_spain_uav (CC BY 4.0) | Drone views only; not the app's viewpoint, use for evaluation contrast at most |

### Before exporting community photos

The privacy notice in the app (`flow_privacy_body`) currently says photos are uploaded to be
processed. It does **not** say they may be used to improve the model. Before any export:

1. Update the notice, for example: "Ảnh trong các báo cáo đã được xác minh có thể được dùng,
   không kèm thông tin tài khoản, để cải thiện mô hình nhận diện hư hỏng mặt đường."
2. Note the date the new notice ships. Export only reports from that date:

```
cd backend
python -m app.modules.ai.dataset_export --out ../exports/vn-YYYY-MM \
    --since YYYY-MM-DD --privacy-notice-covers-training
```

The export contains images, YOLO labels, `manifest.csv` (report id, classes, area rounded to
about 1 km; no account data) and `needs_boxes/` for verified photos labelled without boxes.
Draw boxes for those in a free tool (for example CVAT or Label Studio, self-hosted) before using
them. Keep exports out of Git.

### Splits

Split by `area`, not by image, so near-identical photos of the same pothole never sit on both
sides. Keep a Vietnamese **test** set that is never trained on.

## 2. Fine-tune on Kaggle

1. New notebook → Settings: Accelerator GPU, Internet on.
2. Add the dataset (upload the export as a private Kaggle dataset) and this repository's
   `scripts/ai/` plus `model ai/weights/best.pt`.
3. Install the pinned runtime: `pip install ultralytics==8.4.21`.
4. Run:

```
python scripts/ai/finetune.py --data /kaggle/input/<dataset>/data.yaml \
    --out /kaggle/working/candidate --epochs 50 --imgsz 640 --batch 16 --device 0
```

With only a few hundred Vietnamese images, try `--freeze 10` first (keeps the backbone) and
compare.

The script refuses datasets whose class order differs from `D00, D10, D20, D40, Repair`, and
writes `candidate.pt` with `candidate.json` (hashes, parameters, runtime).

## 3. Decide

```
python scripts/ai/evaluate.py --weights candidate.pt --yaml vn-test.yaml --split test \
    --name vn-test-candidate --source "..." --caveat "..."
python scripts/ai/evaluate.py --yaml vn-test.yaml --split test --name vn-test-current ...
```

Ship only if the candidate is better on the held-out Vietnamese test set, especially recall
for `D40`, and not clearly worse elsewhere. Then update the hashes listed in `MODEL_CARD.md`.

## Verified here

- `evaluate.py`: real run on the UAV test split (see `../evaluation/crddc22-uav-test/`).
- `finetune.py`: CPU smoke, 1 epoch on 16 images at 160 px, produced a candidate and card.
  Pipeline check only; no accuracy claim.
- Export tool: covered by `backend/tests/test_reports.py` on PostGIS.
