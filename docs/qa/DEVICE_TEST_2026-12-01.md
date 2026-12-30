# Kiểm thử trên thiết bị thật — 2026-12-01

**Thiết bị:** Redmi Note 11 (2201117TG), Android 13 (API 33), MIUI 14, 1080×2400 @440dpi,
kết nối gỡ lỗi không dây.
**Backend:** image `saferoute-tv345:integration` build từ commit `8e32161`, PostGIS tạm trong
Docker, `ENVIRONMENT=production`, model YOLO thật (`ai_ready: true`). Điện thoại gọi backend qua
`adb reverse tcp:8000`. Không dùng dịch vụ trả phí.

## Kết quả

| Bộ test | Kết quả |
|---|---|
| `LiveBackendDeviceTest` (đăng ký → ảnh → AI thật → báo cáo → tài khoản khác bình chọn và duyệt → bản đồ OpenFreeMap → so sánh tuyến OSRM thật) | PASS (chạy 2 lần) |
| `AccountReportDeviceTest` | PASS |
| `AuthRbacDeviceTest` | PASS |
| `HtmlFlowDeviceTest` | PASS |
| `MapRoutingDeviceTest` (6 test) | PASS |
| `AddressDeviceTest` (geocoder thật) | PASS |

Tổng: **11/11 PASS**. Sau khi chạy, backend có báo cáo VERIFIED, công khai không lộ `user_id`
hay người duyệt, và server đã tự chạy AI trên ảnh đã lưu (`server_model_version` có giá trị).

## Lỗi tìm thấy và đã sửa

1. **Test thiết bị lỗi thời** (có từ 08/11): khách đã xem giới thiệu mở app vào màn Đăng nhập, và
   soạn báo cáo cần tài khoản, nhưng 3 test vẫn giả định khách vào thẳng bản đồ. Đã cập nhật
   theo luồng hiện tại.
2. **Màn "Chưa gửi được báo cáo"**: bốn nút xanh đặc dính nhau, không thứ bậc. Giờ một nút
   chính, hai nút viền, hai nút chữ (bỏ bản nháp màu đỏ nhạt), có khoảng cách.
3. **Chế độ tối**: bản đồ vẫn dùng style sáng. Giờ dùng style `dark` miễn phí của OpenFreeMap
   khi máy ở chế độ tối (`MapStyleTest`).

## Lưu ý khi chạy lại

- MIUI chặn mở activity từ nền: chạy `LiveBackendDeviceTest` **không** kèm `physicalDevice=true`.
- MIUI chặn `input`, `pm clear`, `settings put` qua adb nếu chưa bật "Gỡ lỗi USB (Cài đặt bảo mật)".
- Kết nối không dây có thể rớt sau vài phút; chạy theo từng nhóm test nhỏ.
- Các test dùng phiên giả (`HtmlFlow`, `AccountReport`, `AuthRbac`) cần **gỡ** `adb reverse`,
  để app ở chế độ không có backend như thiết kế của test.

Ảnh (đã bỏ ảnh có thông báo hoặc màn hình chính cá nhân): `evidence/device-2026-12-01/`.
