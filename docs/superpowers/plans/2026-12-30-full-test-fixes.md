# Kế hoạch sửa lỗi sau đợt kiểm thử toàn diện 30/12/2026

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan
> task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** sửa 11 nhóm lỗi tìm thấy khi chạy hệ thống thật, ưu tiên lỗi làm người dùng thấy sai hoặc mất dữ liệu.

**Architecture:** máy chủ chuẩn hóa và chặn dữ liệu xấu ở lớp nhận yêu cầu; app tải nguy cơ theo vùng đang xem;
tuyến trả thêm khoảng hở giữa điểm chọn và đường thật. Không thêm dịch vụ mới.

**Tech stack:** FastAPI, SQLAlchemy, Alembic, PostGIS; Android Java 17 + XML.

**Spec:** bảng lỗi bên dưới và `AGENTS.md`. Nhánh: `feature/i-road-sign-ui` (commit `2877b8a`).

## Đã kiểm tra

| Phần | Kết quả |
|---|---|
| Android: test, lint, build | PASS: 151 test, 0 lỗi lint, 287 cảnh báo |
| Backend: test, ruff, migration | PASS: 195 test |
| Hợp đồng API, chính sách 0 đồng | PASS |
| Container thật: khởi động lại vẫn giữ dữ liệu | PASS |
| Sao lưu rồi khôi phục 20.007 báo cáo; từ chối ghi đè | PASS |
| 105 phép thử trực tiếp (AI thật, PostGIS thật) | 85 đạt, 20 hỏng; 1 hỏng do dữ liệu thử, đã thử lại và đạt; 19 còn lại nằm trong bảng dưới |
| Chỉ đường OSRM thật | Tính đúng nguy cơ, bỏ báo cáo đã sửa và quá hạn; lỗi 3 và 5 |
| Tải: 20.000 báo cáo, 30 máy cùng mở bản đồ | PASS: 150/150 yêu cầu; danh sách trung vị dưới 150 ms |
| 50 ảnh dựng màn hình | Đã xem 46 màn dọc; màn ngang chào đã xem trước đó |
| Điện thoại thật | NOT_RUN: chưa kết nối |
| Quét khóa bí mật (gitleaks) | NOT_RUN: máy chưa có công cụ; CI có chạy |

## Lỗi

| # | Mức | Lỗi | Bằng chứng |
|---|---|---|---|
| 1 | Nặng | Bản đồ chỉ nhận 200 báo cáo mới nhất của toàn hệ thống, không theo vùng đang xem | Có 20.005 báo cáo, app nhận 200; ổ gà đã xác minh 20 ngày trước không hiện |
| 2 | Nặng | Email phân biệt hoa thường: không đăng nhập được, tạo được tài khoản thứ hai, mã đặt lại báo sai | API trả 401 / 200 / 400; app gửi nguyên chữ hoa |
| 3 | Nặng | Chọn điểm không có đường tới, app vẫn vẽ tuyến tới chỗ khác mà không báo | Côn Đảo: tuyến dừng cách 88 km; ngoài khơi Vũng Tàu: 25 km |
| 4 | Nặng | Hết phiên (24 giờ) khi đang viết báo cáo thì mất bản nháp | Test tạm: mô tả, vị trí, loại đều bị xóa |
| 5 | Vừa | Nhiều người tìm đường cùng lúc thì bị từ chối | 3 người cùng lúc: 1 được, 2 nhận 429 |
| 6 | Vừa | "Nguy cơ quanh bạn" không dùng vị trí, hiện cả nơi khác | `MapFlowFragment` hiện nguyên danh sách chung |
| 7 | Vừa | Ký tự NUL, số NaN, `offset` quá lớn làm máy chủ lỗi 500/503 | 10 phép thử |
| 8 | Vừa | "Góp ý báo cáo" trong Tài khoản là ngõ cụt: gửi luôn báo chưa chọn báo cáo | `AppNavigation` mở màn không kèm báo cáo |
| 9 | Vừa | Hàng chờ duyệt dừng ở 100, "Báo cáo của tôi" dừng ở 200, số đếm sai theo; giờ hiện dạng thô | Đọc code: không có phân trang |
| 10 | Nhẹ | Một báo cáo nhận 20.000 khung AI giả | API trả 201 |
| 11 | Nhẹ | API: vote rỗng thành "ủng hộ"; `votes/mine` lộ báo cáo bị từ chối có tồn tại; lọc "ổ gà" ra rỗng; ảnh MPO bị từ chối; `/ai/detect` không xoay ảnh theo EXIF | 4 mục đầu: phép thử. EXIF: mới đọc code. App không bị vì tự xoay và nén lại ảnh |

## Global Constraints

- 0 đồng: không thêm dịch vụ. OSRM công cộng: tối đa 1 yêu cầu mỗi 1,1 giây cho cả máy chủ.
- Không hứa tuyến an toàn. Không dựng tuyến giả.
- Báo cáo REJECTED không công khai. Bản nháp của người này không được hiện cho người khác.
- Đổi API thì sinh lại `docs/api/openapi.json` và chạy `verify_contract.py`.
- Mỗi task: viết test hỏng trước, sửa, chạy lại, commit cục bộ. Không tự push.

## Review Focus

1. Kéo bản đồ liên tục: kết quả của vùng cũ không được đè vùng mới (Task 1).
2. Database đã có `An@x.com` và `an@x.com`: migration không được tự gộp hay xóa (Task 2).
3. Đăng xuất chủ động hoặc người khác đăng nhập: bản nháp phải mất (Task 4).
4. Chuỗi tiếng Việt, xuống dòng, emoji trong mô tả vẫn gửi được sau khi chặn NUL (Task 5).
5. Điểm trong hẻm cách đường 100 m vẫn tìm được đường, không bị cảnh báo (Task 3).

---

### Task 1: Bản đồ và "quanh bạn" theo vùng (lỗi 1, 6)

**Files:** `core/network/ApiService.java`, `NetworkDataSource.java`, `feature/shared/MapRoutingDataSource.java`,
`MapRoutingViewModel.java`, `feature/map/MapFragment.java`, `MapFlowFragment.java`; test `MapAreaTest.java`.

**Interfaces:** `Area(double west, double south, double east, double north)` có `static Area around(Point, double km)`;
`loadReports(Area, Callback)`; `reports(west, south, east, north, limit)` với `limit = 500`.

- [ ] Test: mở bản đồ gửi `west/south/east/north`; kéo bản đồ gửi vùng mới sau 400 ms dừng tay; trả lời muộn của vùng cũ bị bỏ;
      nhận đủ 500 thì hiện "Phóng to để xem đủ các điểm trong vùng này".
- [ ] Test: "quanh bạn" hỏi vị trí, tải bán kính 5 km, xếp gần trước, ghi khoảng cách; từ chối GPS thì dùng tâm bản đồ và nói rõ.
- [ ] Sửa, chạy test, commit.

### Task 2: Email không phân biệt hoa thường (lỗi 2)

**Files:** `modules/auth/schemas.py`, `bootstrap_admin.py`, migration `0006_email_lowercase.py`, `models/entities.py`; test `test_auth_rbac.py`, `test_migrations.py`.

**Interfaces:** `Email = Annotated[EmailStr, AfterValidator(str.lower)]` dùng cho đăng nhập, đăng ký, đặt lại mật khẩu; chỉ mục duy nhất trên `lower(email)`.

- [ ] Test: đăng ký `An@x.com` rồi đăng nhập `an@x.com` được 200; đăng ký lại khác hoa thường nhận 409; mã đặt lại nhận email hoa.
- [ ] Test migration: email cũ thành chữ thường; có hai tài khoản trùng thì dừng, in số tài khoản, không đổi gì.
- [ ] Kiểm database trên máy chủ dự án có cặp trùng không **trước khi** chạy migration. Sửa, commit.

### Task 3: Báo khi đường không tới điểm đã chọn (lỗi 3)

**Files:** `modules/routing/schemas.py`, `service.py`, `router.py`, `docs/api/openapi.json`; app `Route.java`, `NetworkDataSource.java`, `RouteResultFragment.java`; test `test_routing_api.py`, `RouteAndHazardTest.java`.

**Interfaces:** `EvaluatedRoute.origin_gap_meters: int`, `destination_gap_meters: int`, đo từ điểm chọn tới đầu/cuối polyline.

- [ ] Test: hở 100 m không cảnh báo; hở trên 300 m app hiện "Tuyến dừng cách điểm đến khoảng X"; hở trên 5 km trả 404 và app nói không có đường tới điểm đó.
- [ ] Sửa, sinh lại OpenAPI, chạy `verify_contract.py`, commit.

### Task 4: Giữ bản nháp khi hết phiên (lỗi 4)

**Files:** `MainActivity.java`, `feature/report/ReportDraft.java`; test `AuthFlowTest.java`.

**Interfaces:** `ReportDraft.owner(): String`, `owner(String)`; `claim(String email)` xóa nháp nếu chủ khác.

- [ ] Test: máy chủ trả 401 khi gửi, đăng nhập lại cùng tài khoản thì về đúng bước, còn đủ ảnh, vị trí, loại, mô tả.
- [ ] Test: đăng nhập tài khoản khác hoặc bấm Đăng xuất thì nháp trống. Sửa, commit.

### Task 5: Chặn dữ liệu xấu (lỗi 7, 10, 11)

**Files:** `main.py`, `core/validation.py` (mới), các `schemas.py`, `modules/votes/router.py`, `modules/images/service.py`, `modules/ai/router.py`; test `test_hardening.py`.

- [ ] Test, tất cả nhận 422: NUL trong mọi ô chữ và tham số tìm; NaN; `offset` trên 1.000.000; hơn 100 khung AI; vote thiếu `vote` và `vote_type`.
- [ ] Test: mô tả có tiếng Việt, emoji, xuống dòng vẫn 201; `votes/mine` của báo cáo REJECTED trả 404 cho người ngoài;
      lọc `category=ổ gà` ra D40; ảnh MPO được nhận và lưu thành JPEG; `/ai/detect` xoay ảnh theo EXIF trước khi suy luận.
- [ ] Đưa bộ phép thử trực tiếp vào `scripts/qa/verify_edge_cases.py`. Sửa, commit.

### Task 6: Nhiều người tìm đường cùng lúc (lỗi 5)

**Files:** `modules/routing/osrm_adapter.py`; test `test_osrm_adapter.py`.

- [ ] Test (đồng hồ giả): 3 yêu cầu cùng lúc đều được, cách nhau ít nhất 1,1 giây; chờ quá 8 giây thì 429;
      cùng điểm đi, điểm đến, phương tiện trong 60 giây dùng lại hình tuyến, còn nguy cơ luôn đọc mới. Sửa, commit.

### Task 7: Danh sách dài và ngõ cụt (lỗi 8, 9)

**Files:** `ModerationFragment.java`, `FlowPageFragment.java`, `MyReportsFragment.java`, `ProfileFragment.java`, `AppNavigation.java`; test `AccountReportIntegrationTest.java`.

- [ ] Test: hàng chờ duyệt có trang sau, giờ dạng `30/12/2026 15:24`; "Báo cáo của tôi" có "Xem thêm".
- [ ] Bỏ mục "Góp ý báo cáo" ở Tài khoản; bình chọn vẫn nằm trong chi tiết báo cáo. Sửa, commit.

### Task 8: Kiểm lại tất cả

- [ ] Chạy lại toàn bộ bảng "Đã kiểm tra". Mọi phép thử trực tiếp phải đạt.
- [ ] Trên điện thoại: build lại backend, cài Saro, kiểm bản đồ, ảnh, gửi báo cáo, mất mạng, chế độ tối, xoay ngang.
- [ ] Cập nhật `AI_TRACKER.md`.
