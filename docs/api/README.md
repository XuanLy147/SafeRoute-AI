# OpenAPI — TV3 sở hữu

Chỉ lưu `openapi.json` khi xuất được từ FastAPI thật (sinh lại bằng `app.openapi()`;
`scripts/qa/verify_contract.py` so khớp với runtime). Lock request/response JSON và errors trước khi Android/AI/Routing tích hợp; không để file OpenAPI rỗng giả hợp lệ.

## Thay đổi 2026-11-29 (giai đoạn F: siết backend)

- `user_id` trong báo cáo có thể là `null`: chỉ người gửi và REVIEWER/ADMIN thấy. Trường mới
  `is_mine` cho biết người đang xem có phải người gửi không. Danh tính người duyệt
  (`audit_logs[].reviewer_id`, `review_logs[].actor_id`) chỉ hiện cho REVIEWER/ADMIN; quyết
  định và lý do vẫn công khai.
- `GET /reports/{id}` trả 404 cho báo cáo REJECTED trừ người gửi và REVIEWER/ADMIN.
- `POST /reports/{id}/votes`: 403 khi bình chọn báo cáo của chính mình, 409 khi báo cáo đã
  có quyết định. `PATCH /reports/{id}/status`: 403 khi tự duyệt báo cáo của mình.
- `GET /reports/mine` và `GET /review/queue` có `limit`/`offset` (mặc định 200 và 100).
- 429 kèm `Retry-After` khi vượt giới hạn theo địa chỉ: đăng nhập 10/phút, đăng ký 5/10 phút,
  `/ai/detect` 20/phút, tải ảnh 30/phút, so sánh tuyến 30/phút.
- Đăng nhập sai luôn trả cùng một thông báo, dù email có tồn tại hay không.
- Ảnh tải lên được mã hóa lại phía server, bỏ EXIF/GPS/XMP; hướng ảnh được giữ đúng.

## Thay đổi 2026-11-29 (giai đoạn G: AI)

- `GET /reports/{id}` thêm `server_detections` (null: chưa kiểm tra; []: không phát hiện) và
  `server_model_version`: kết quả model của server chạy lại trên ảnh đã lưu, sau khi báo cáo được
  tạo. `ai_detections` và `model_version` vẫn là nhãn người gửi xác nhận trong app.
  `ai_predictions[].source` là `USER_CONFIRMED` hoặc `SERVER`. Không thay đổi status/severity.

## Thay đổi 2026-12-29 (giai đoạn H: hoàn thiện sản phẩm)

- **Vòng đời báo cáo.** Trạng thái mới `RESOLVED`. `PATCH /reports/{id}/status` nhận PENDING → VERIFIED hoặc
  REJECTED, VERIFIED → RESOLVED; bước khác trả 409. `GET /reports` chỉ trả báo cáo còn hiệu lực (đã xác minh: 180
  ngày từ lần xác nhận cuối; chờ duyệt: 30 ngày); `?status=RESOLVED` lấy báo cáo đã sửa.
- Báo cáo thêm `last_confirmed_at`, `still_there_count`, `fixed_count`, `is_expired`.
- `GET`/`PUT /reports/{id}/condition` với `state` là `STILL_THERE` hoặc `FIXED`, chỉ cho báo cáo VERIFIED. Người gửi
  không tự xác nhận "vẫn còn" (403). `GET /review/fixed-claims` liệt kê báo cáo được báo là đã sửa.
- **Gửi lặp an toàn.** `POST /reports` nhận `client_request_id` (UUID; gửi lại trả 200 cùng báo cáo) và `observed_at`
  (có múi giờ, tối đa 7 ngày trước; giờ ở tương lai được lưu thành lúc nhận). `category_user` chỉ nhận danh sách cố định. Giới hạn 30 báo cáo/10 phút.
- **Thông báo.** `GET /notifications`, `POST /notifications/read?up_to=<id>`.
- **Tài khoản.** `POST /auth/change-password`, `/auth/reset-password`, `/auth/delete-account`,
  `POST /admin/users/{id}/reset-code`. Mật khẩu mới tối thiểu 8 ký tự. Đổi hoặc đặt lại mật khẩu kết thúc các phiên cũ.
  Xóa tài khoản: báo cáo chờ duyệt bị xóa; báo cáo bị từ chối mất ảnh và mô tả nhưng giữ quyết định kiểm duyệt; báo cáo
  đã xác minh hoặc đã sửa ở lại, không gắn với ai.
- **Chấm điểm tuyến** `recorded-hazards-v2-2026-12-29` chạy ở mọi môi trường, `risk_policy_status` là `EXPERIMENTAL`.
  Các báo cáo cùng loại trong 15 m tính là một nguy cơ. `/ready` trả `risk_policy_revision` và `risk_policy_status`.
- **Ảnh.** `GET /images/{id}`: người dùng đã đăng nhập xem được ảnh của báo cáo không bị từ chối; các ảnh khác vẫn chỉ dành
  cho người gửi và REVIEWER/ADMIN (403). Khách nhận 401.
