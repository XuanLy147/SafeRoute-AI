# Saro (SafeRoute AI) — COME FOR FOOD

*Cùng bạn đi đường an toàn.* Saro là tên hiển thị của ứng dụng từ 29/12/2026, viết gọn từ SafeRoute.
Repository, package Android, API và tên mô hình vẫn dùng SafeRoute.

Ứng dụng Android Java 17/XML kết nối FastAPI, PostgreSQL/PostGIS, YOLOv12s v1.1
và OSRM; bản đồ MapLibre Native/OpenFreeMap không cần Google Maps key. Báo cáo cộng đồng được người dùng xác nhận trước khi gửi ở
trạng thái PENDING_VERIFICATION; chỉ REVIEWER/ADMIN xác minh hoặc từ chối.
So sánh tuyến dựa trên nguy cơ đã ghi nhận, không cam kết tuyến tuyệt đối an toàn.

## Ứng dụng làm được gì

- Chụp hoặc chọn ảnh, AI gợi ý loại hư hỏng, người dùng sửa và xác nhận rồi gửi. Mất mạng thì
  báo cáo nằm chờ trên máy và tự gửi đúng một lần khi có mạng.
- Người kiểm duyệt xác minh, từ chối hoặc đánh dấu đã sửa; người gửi nhận thông báo trong app.
- Báo cáo đã xác minh rời bản đồ sau 180 ngày không ai xác nhận lại, báo cáo chờ duyệt sau 30 ngày.
  Người dùng đăng nhập có thể bấm "Vẫn còn" hoặc "Đã sửa".
- So sánh các tuyến OSRM trả về theo nguy cơ đã ghi nhận. Thang điểm là bản **thử nghiệm**,
  chưa được kiểm chứng ngoài thực địa.
- Đổi mật khẩu, đặt lại bằng mã do quản trị viên cấp, xóa tài khoản.

Chưa triển khai lên máy chủ công khai nào. Xem [giới hạn đã biết](docs/release/KNOWN_LIMITATIONS.md).

## Khởi chạy

```powershell
git clone https://github.com/XuanLy147/SafeRoute-AI.git
cd SafeRoute-AI
```

- Android: mở `frontend/` bằng Android Studio, SDK 35; Java source 17.
  Cấu hình backend origin theo [Android runbook](docs/release/ANDROID_CONFIGURATION.md).
  Xem [chuyển sang bản đồ miễn phí](docs/qa/FREE_MAP_MIGRATION_2026-11-18.md).
- Backend: Python 3.11, cài `backend/requirements.txt` (thêm `requirements-dev.txt` để test/lint)
  và runtime AI đã pin trong `backend/requirements-ai.txt`; xem
  [local development](docs/handoff/LOCAL_DEVELOPMENT.md). Chạy toàn bộ test backend trên PostGIS
  tạm trong Docker: `sh scripts/qa/run_backend_tests.sh`.
- PostGIS/Docker: đặt POSTGRES_PASSWORD và SECRET_KEY ngẫu nhiên trong môi trường,
  chạy `docker compose -f backend/docker-compose.yml up --build`. Compose chạy
  migrations, không dùng create_all để thay Alembic. `/health` là liveness,
  `/ready` kiểm tra DB migration và báo trạng thái AI/risk.
- Tạo USER bằng đăng ký thật trong app. Quản trị viên đầu tiên được cấp bằng lệnh trong
  [hướng dẫn vận hành](docs/OPERATIONS.md); sau đó cấp quyền ngay trong app.
- Mặc định dùng OSRM/FOSSGIS, không cần Google key. Chỉ dùng public server cho demo nhỏ,
  một process backend (giới hạn 1 request/giây); dùng OSRM tự host khi mở rộng.
  Tuyến ô tô tham khảo, không có tuyến riêng xe máy/giao thông trực tiếp.

## Kiểm thử và bàn giao

Android: `frontend/gradlew.bat -p frontend :app:testDebugUnitTest :app:assembleDebug
:app:assembleDebugAndroidTest :app:lintDebug --console=plain` (một dòng).
Backend: `sh scripts/qa/run_backend_tests.sh`, `python scripts/qa/verify_contract.py`,
`python scripts/qa/verify_zero_cost.py`.

Docker: `docker build -f backend/Dockerfile -t saferoute-tv345:integration .`,
sau đó `python scripts/qa/verify_container.py`
và `python scripts/qa/verify_edge_cases.py` (dữ liệu xấu, bấm cùng lúc, quyền riêng tư).
Android/backend thật: `python scripts/qa/verify_android_e2e.py` với emulator đang
boot, ANDROID_HOME/JAVA_HOME đã cấu hình. Xem runbook để phân biệt regression
fixtures và E2E thật. GitHub Actions chạy Android và backend trên PR/main/release.

[Vận hành](docs/OPERATIONS.md) · [OpenAPI](docs/api/openapi.json) · [API lock](docs/handoff/API_CONTRACT_LOCK.md) ·
[Demo](docs/release/DEMO_SCRIPT.md) · [Giới hạn](docs/release/KNOWN_LIMITATIONS.md) ·
[Final handoff](docs/release/FINAL_HANDOFF.md) · [Tracker](AI_TRACKER.md).

Một Android project, một shared HTTP client, một schema/migration source.
Không commit `.env`, `local.properties`, tokens, ảnh cá nhân hay build outputs.
