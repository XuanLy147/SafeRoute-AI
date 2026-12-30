# Saro trên Android

Java 17, Android XML Views và ViewBinding. Một project, một `MainActivity`, một HTTP client dùng chung.

## Chạy

Mở **thư mục `frontend/`** bằng Android Studio, chờ Gradle Sync rồi bấm Run. Cần SDK 35; app chạy từ Android 8.0 (API 26).
Bản đồ dùng MapLibre và OpenFreeMap nên **không cần khóa API nào**.

App cần máy chủ đang chạy, xem [README chính](../README.md#chạy-thử):

| Chạy trên | `API_BASE_URL` |
|---|---|
| Máy ảo | `http://10.0.2.2:8000/` (mặc định) |
| Điện thoại cắm USB | `http://127.0.0.1:8000/`, sau khi chạy `adb reverse tcp:8000 tcp:8000` |
| Bản phát hành | địa chỉ HTTPS thật; bản release từ chối HTTP |

Đặt bằng `-PAPI_BASE_URL=...`, biến môi trường, hoặc một dòng trong `local.properties` (Git đã bỏ qua file này).

```powershell
.\gradlew.bat :app:testDebugUnitTest :app:lintDebug :app:assembleDebug
```

APK: `app/build/outputs/apk/debug/app-debug.apk`. Máy Xiaomi cần bật thêm "Cài đặt qua USB" trong tùy chọn nhà phát triển.

## Mã nguồn

Trong `app/src/main/java/com/comeforfood/saferoute/`:

- `core/`: mạng, dữ liệu trả về từ API, phần dùng chung.
- `feature/map`, `feature/routing`: bản đồ, vị trí, tìm và so sánh tuyến.
- `feature/report`, `feature/reports`: gửi báo cáo, danh sách, chi tiết.
- `feature/review`, `feature/admin`: kiểm duyệt và quản trị.
- `feature/auth`, `feature/profile`, `feature/community`: tài khoản và cộng đồng.

Giao diện: [DESIGN.md](DESIGN.md) và [docs/design](../docs/design/README.md).
Cấu hình và kiểm thử trên thiết bị: [Android configuration](../docs/release/ANDROID_CONFIGURATION.md).
