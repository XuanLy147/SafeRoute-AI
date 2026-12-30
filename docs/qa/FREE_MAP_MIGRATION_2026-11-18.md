# Chuyển bản đồ miễn phí — 18–19/11/2026

## Kết quả
Đã thay Google Maps SDK bằng MapLibre Native Android 11.8.0 + OpenFreeMap (Liberty). Backend mặc định OSRM/FOSSGIS; không cần Google Maps/Routes key. Giữ adapter Google tùy chọn legacy. Thực hiện trong repository SafeRoute-AI.

## Phạm vi và khác biệt
- Giữ các API báo cáo, đăng nhập, RBAC, dữ liệu và chính sách chấm điểm hiện có.
- App gửi DRIVE: tuyến ô tô tham khảo, không dành riêng xe máy; không có giao thông trực tiếp. UI hiển thị giới hạn này.
- Chọn vị trí báo cáo bằng chạm/nhấn giữ thay kéo ghim hoặc chọn POI.
- Chọn tuyến bằng thẻ tuyến; chưa hỗ trợ chạm trực tiếp polyline. Ghim vẫn mở báo cáo; trạng thái xác minh hiện trong thông tin ghim. Màu ghim mặc định MapLibre.
- Nút vị trí vẫn dùng GPS để đưa camera về vị trí; chưa có lớp chấm xanh theo dõi vị trí.
- Android Geocoder và Google Play location vẫn được giữ; đây không phải loại bỏ mọi dịch vụ Google trên thiết bị.
- Bản đồ phụ thuộc Internet; khi style không tải, chưa có cơ chế retry tự động riêng. Mở lại màn hình để thử lại.

## Cấu hình
Compose mặc định ROUTING_PROVIDER=osrm, OSRM_BASE_URL=https://routing.openstreetmap.de, OSRM_URL_STYLE=fossgis.
Public server chỉ dành demo nhỏ, tối đa 1 request/giây. Adapter giới hạn 1,1 giây/process; chạy một process/một instance. Không dùng public server cho tải lớn hoặc autoscale.
Tự host OSRM car: đặt OSRM_BASE_URL đến máy chủ của nhóm và OSRM_URL_STYLE=standard. Phần mềm miễn phí nhưng hạ tầng tự host có thể tốn chi phí. Cloud Run template yêu cầu địa chỉ self-host, chưa deploy.
Không cần xóa key local cũ; APK không còn metadata Google Maps key.

## Kiểm thử ngày 19/11
- Android JVM + APK debug + lint: PASS (free-maps-device-build.log).
- Backend: 244 bài + 12 subtests PASS, database tạm đã dọn. Ruff phát hiện 1 lỗi thứ tự import; đã sửa, kiểm tra lại PASS.
- Runtime OpenAPI và examples: PASS.
- Backend local /health, /ready: 200; compare tọa độ mẫu công khai: 200, 2 tuyến OSRM.
- Cài APK qua adb install -r: Success; lệnh mở MainActivity thành công, process ứng dụng tồn tại. Không có crash SafeRoute trong crash buffer đã kiểm tra.
- Chưa xác minh bằng mắt nền bản đồ và tương tác toàn bộ trên điện thoại sau migration; người dùng tiếp tục test.
- Chưa chạy lại bộ E2E Google cũ với provider mới; không coi fixtures JVM là bằng chứng render OpenGL.

## Cách test trên điện thoại
APK trỏ http://127.0.0.1:8000/; adb reverse tcp:8000 tcp:8000 đã thiết lập.
Giữ máy tính, Docker, Internet và USB hoạt động. Khi cắm lại USB cần thiết lập lại adb reverse.
Backend local dùng volume dữ liệu cũ, không xóa app hoặc tài khoản.

## Nguồn và bằng chứng
- https://openfreemap.org/quick_start/
- https://routing.openstreetmap.de/about.html
- Log local được Git bỏ qua: frontend/build/reports/qa-roles/free-maps-device-build.log, free-backend-verified.log.
- APK: frontend/app/build/outputs/apk/debug/app-debug.apk.
- Chưa commit/push trong task này.
