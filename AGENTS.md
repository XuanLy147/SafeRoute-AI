# AGENTS.md — SafeRoute AI / COME FOR FOOD

> Hướng dẫn áp dụng cho mọi AI coding agent (Codex, Antigravity, v.v.) khi làm việc trong repository này. Đọc trước khi đọc/sửa code. Root-level scope: toàn bộ repository.

## 1. Dự án & mục tiêu
SafeRoute AI — Hackathon SGU 2026–2027, nhóm COME FOR FOOD (5 thành viên).
Ứng dụng Android dùng ảnh + GPS để cộng đồng ghi nhận hư hỏng mặt đường; YOLOv12s gợi ý nhãn, người dùng xác nhận/sửa, report chờ xác minh, reviewer/admin quyết định, bản đồ hiển thị các nguy cơ và hệ thống so sánh các tuyến dựa trên **nguy cơ đã ghi nhận**. Không cam kết tuyến tuyệt đối an toàn.

## 2. Bắt đầu phiên làm việc — BẮT BUỘC
1. Đọc `README.md`, `AGENTS.md`, `AI_TRACKER.md` và tài liệu liên quan trong `docs/`.
2. Kiểm tra `git status --short`, `git branch --show-current`, `git log -1 --oneline`; tuyệt đối không xóa thay đổi chưa commit.
3. Xác định chủ sở hữu module (TV1–TV5), phạm vi task, đầu vào/đầu ra và API contract hiện hành.
4. Kiểm tra files và test hiện có; không tự suy đoán file trống = code hoàn thành.
5. Chỉ sửa những file thuộc task. Với file dùng chung, nêu tác động và phối hợp owner.
6. Trước khi bàn giao, build/test thật nếu môi trường cho phép, ghi bằng chứng vào báo cáo. Cập nhật tracker nếu đã xác minh trạng thái.

## 3. Stack đã khóa
- Android: **Java 17 + Android XML Views**, một project trong `frontend/`. Không dùng Kotlin, Compose, Flutter, React Native, WebView thay UI native.
- Maps: MapLibre Native Android + OpenFreeMap; routing mặc định OSRM (chuyển theo yêu cầu chủ dự án 18/11/2026). Google Routes đã bị gỡ khỏi runtime (chính sách 0 đồng, mục 11). Public OSRM dành cho demo nhỏ, không có profile xe máy hoặc giao thông trực tiếp.
- Backend: Python FastAPI; database PostgreSQL + PostGIS.
- AI: YOLOv12s SafeRoute AI v1.1, các class `D00`, `D10`, `D20`, `D40`, `Repair`.
- Hạ tầng: Docker local + GitHub Actions (repo public, runner miễn phí). Không deploy cloud tính phí (mục 11).
- Không tự nâng AGP/Gradle/Python/PyTorch/Ultralytics hay thay mô hình mà chưa kiểm tra compatibility và trao đổi.

## 4. Module owners
| Owner | Trách nhiệm | Vùng code chính |
|---|---|---|
| TV1 | App shell, MainActivity/navigation, Map/GPS/markers, routing UI | `frontend/` → `feature/map/`, `feature/routing/` |
| TV2 | Auth, báo cáo ảnh/AI preview/manual correction, report detail, vote, review UI, shared Retrofit/DTO | `frontend/` → `feature/{auth,report,reports,review,profile}/`, `core/network/`, `core/model/` |
| TV3 | FastAPI, PostgreSQL/PostGIS, RBAC, reports, migrations, OpenAPI | `backend/` (API + DB) |
| TV4 | Inference YOLO, class mapping, model manifest, evaluation, AI service | `model ai/`, `backend/app/modules/ai/` |
| TV5 | OSRM routing, risk scoring, Docker/CI/CD, integration | `backend/app/modules/routing/`, `infra/`, `.github/workflows/` |

**Shared contract:** TV3 giữ chuẩn OpenAPI và DB migrations; TV1 giữ Android app shell/navigation; TV2 giữ Android network/DTO; TV4/TV5 thống nhất AI/route schemas với TV3 và Android. Không tạo bản trùng của MainActivity, Retrofit client, API DTO hay database schema.

## 5. Git workflow
- `main`: tích hợp sau review.
- `frontend`: TV1 + TV2 (Android).
- `backend`: TV3 + TV4 + TV5 (API, AI, routing, cloud).
- Ưu tiên tạo `feature/tv1-...` / `feature/tv2-...` từ `frontend`; `feature/tv3-...` / `feature/tv4-...` / `feature/tv5-...` từ `backend`. Merge qua PR.
- Không tự `git reset --hard`, `git clean -fd`, force-push, tự push/merge, xóa file người khác hoặc đổi branch khi có thay đổi chưa lưu.
- Repository `SafeRoute-AI_Demo` là nguồn tham khảo code thử nghiệm riêng; không tuyên bố repo chính đã tích hợp nếu chưa có commit.

## 6. Business rules không được phá
- Report mới: `PENDING_VERIFICATION`; quyết định chính thức chỉ bởi REVIEWER/ADMIN: `VERIFIED` hoặc `REJECTED`, sau đó `VERIFIED` → `RESOLVED` khi đã sửa. Vote cộng đồng không thay thế xác minh.
- Báo cáo quá hạn rời bản đồ và không tính điểm: 180 ngày từ lần xác nhận cuối (VERIFIED), 30 ngày (PENDING). "Vẫn còn" gia hạn; "Đã sửa" chỉ là gợi ý cho reviewer.
- Gửi báo cáo phải kèm `client_request_id`; gửi lại không được tạo báo cáo thứ hai. Báo cáo chờ trên máy chỉ được gửi bởi đúng tài khoản đã viết.
- No-detection: vẫn cho nhập nhãn thủ công. User có thể sửa đề xuất AI.
- `Repair` là class của AI, **không** phải trạng thái `RESOLVED`.
- `confidence` AI ≠ mức độ nguy hiểm (`severity`).
- Pending có thể hiển thị nếu **gắn nhãn chưa xác minh**; rejected không dùng để cảnh báo như report hợp lệ.
- Không tự bình chọn hay tự duyệt báo cáo của chính mình; báo cáo đã có quyết định thì ngừng nhận bình chọn.
- Công khai không lộ ai gửi hay ai duyệt (`user_id`, `actor_id` chỉ cho người gửi/REVIEWER/ADMIN); REJECTED không công khai.
- Ảnh của báo cáo công khai: mọi người dùng đã đăng nhập xem được (quyết định của chủ dự án 29/12/2026). Ảnh của báo cáo REJECTED hoặc chưa gắn báo cáo chỉ người gửi và REVIEWER/ADMIN xem.
- Routing chỉ dùng tuyến nhà cung cấp thực sự trả về; 1 tuyến thì hiển thị đúng 1; không dựng tuyến giả. Đề xuất là **ít nguy cơ đã ghi nhận hơn**, không chắc chắn an toàn.
- GPS có thể bị từ chối; ảnh thiếu metadata, mất mạng/AI lỗi, timeout, no-hazard, empty list đều cần fallback.
- Tọa độ PostGIS/GeoJSON: chú ý (longitude, latitude) khi lưu; Android LatLng thường (latitude, longitude).

## 7. API & bảo mật
- Đừng tự bịa field JSON/multipart/bbox/status. Xem `docs/api/` và backend OpenAPI **đã sinh từ implementation thật** trước khi viết client.
- API quan trọng dự kiến: `POST /api/v1/ai/detect`, `POST /api/v1/routes/compare`, các endpoints auth/report/review — chi tiết phải được chốt bởi owners.
- Không đưa API keys/tokens, service-account JSON, private photos, model weights chưa phê duyệt, `.env`, `local.properties` lên Git.
- Backend thực thi RBAC và audit review; Android ẩn UI không thay kiểm tra quyền ở server.
- Che thông tin nhạy cảm trong log, giữ việc truy cập ảnh và vị trí ở mức cần thiết.

## 8. Quy chuẩn chất lượng/hackathon 100 điểm
BTC chấm: sáng tạo 10, thực tiễn 10, dữ liệu & mô hình 20, chất lượng triển khai 20, cộng đồng 10, chi phí AI 10, cloud 10, teamwork/demo/phản biện 10.
Mỗi task nên nêu tiêu chí liên quan, cách kiểm thử, bằng chứng, owner. Không tự chế accuracy/mAP, latency, chi phí, cloud URL, CI xanh hoặc kết quả user test.
Trạng thái task trong `AI_TRACKER.md`: `TODO`, `IN_PROGRESS`, `BLOCKED`, `DONE_VERIFIED`. Chỉ `DONE_VERIFIED` khi có bằng chứng test/build.

## 9. Quy tắc trả lời/hoàn tất
- Trình bày ngắn: mục tiêu, thay đổi file, kết quả test (PASS/FAIL/NOT_RUN), blockers, bước tiếp theo, impact lên team.
- Chủ động thực thi task được giao trong phạm vi được phép, không chỉ viết pseudocode.
- Nếu thiếu SDK, secrets, backend hoặc quyền truy cập: báo giới hạn rõ ràng, không tuyên bố đã chạy.
- Ưu tiên luồng P0 chạy thật: (A) ảnh→AI→user sửa→report PENDING→review→map; (B) A/B→OSRM→risk scoring→UI, trước tính năng trình diễn phụ.

## 10. Full-release integration — 2026-11-07

Task hiện hành cho phép sửa xuyên TV1–TV5 trong worktree
`integration/saferoute-full-release`, commit/push integration và tạo PR. Merge/push
main chỉ khi toàn bộ mandatory gates, CI và review requirements PASS. Không
bypass branch protection. Xem docs/release thay vì coi evidence backend lịch sử
là bằng chứng Android E2E. Contract tv345-contract-2026-11-07 vẫn là nguồn thật.
Giữ mọi thay đổi chưa commit trong worktree TV4 gốc. Không deploy cloud tính phí.

## 11. Chính sách chi phí 0 đồng — 2026-11-29 (bắt buộc, vô thời hạn)

Chủ dự án duy trì project một mình và yêu cầu **không bao giờ phát sinh chi phí**.
- Chỉ dùng dịch vụ miễn phí, không cần API key trả phí: MapLibre + OpenFreeMap, OSRM
  (public cho demo nhỏ hoặc tự host), PostGIS/AI chạy local trong Docker.
- Cấm thêm: Google Maps/Routes/Places/Cloud, Mapbox, MapTiler, Firebase, AWS/Azure,
  API AI trả phí, workflow deploy cloud, GitHub runner lớn/GPU, gói free yêu cầu gắn thẻ.
- `ROUTING_PROVIDER` chỉ nhận `osrm`; mọi giá trị khác trả 503 và không gọi mạng.
- Cổng `python scripts/qa/verify_zero_cost.py` chạy trên mọi push/PR
  (`.github/workflows/zero-cost.yml`); không được nới pattern để lách cổng.
- Muốn dùng dịch vụ mới: xác nhận miễn phí, không gắn thẻ, ghi vào `infra/README.md`.
