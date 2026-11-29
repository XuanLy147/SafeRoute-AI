# AI evaluation — TV4

Each run of `scripts/ai/evaluate.py` adds a folder with `metrics.json` (per-class
precision/recall/mAP50/mAP50-95, precision and recall at the backend threshold 0.25, confusion
matrix, CPU latency, dataset, licence, caveats) and the PR/confusion plots, plus one row in
`results.csv`. Avoid data leakage: never evaluate on images used for training.

Run it inside the pinned runtime (backend/requirements.txt + requirements-ai.txt):

```
python scripts/ai/evaluate.py --coco <split>/_annotations.coco.json --name <run> \
    --source "<dataset, version, licence>" --caveat "<overlap, viewpoint, size>"
```

| Run | Images | mAP50 | Recall | Notes |
|---|---:|---:|---:|---|
| `crddc22-uav-test` | 289 | 0.17 | 0.24 | Drone views; not representative of phone photos. See `../MODEL_CARD.md`. |

No Vietnamese street-level test set exists yet; field accuracy is unknown.
