# Design system — SafeRoute

Hướng thiết kế: tự nhiên, điềm tĩnh, ít icon và không dùng emoji. Chữ, khoảng cách và
màu sắc làm nên giao diện; icon chỉ dùng khi giúp nhận diện nhanh hơn.

| Thành phần | Vị trí |
|---|---|
| Màu (sáng/tối) | `frontend/app/src/main/res/values/colors.xml`, `values-night/colors.xml` |
| Thang chữ (Be Vietnam Pro, OFL) | `res/values/type.xml`, `res/font/` |
| Theme Material 3, splash | `res/values/themes.xml` |
| Style component | `res/values/styles_polish.xml` |
| Logo, launcher icon | `scripts/design/generate_logo.py` |

Quy ước: bo góc 10/14/22dp, nút cao 52dp, không đổ bóng cho control, màu nhấn hổ phách
chỉ dành cho cảnh báo/nguy cơ.

## Xem lại giao diện không cần thiết bị

```
gradlew :app:testDebugUnitTest -Pscreenshots --tests "*ScreenshotGalleryTest*"
```
Ảnh nằm ở `frontend/app/build/screenshots/` (bản đồ nền cần OpenGL nên trống, lớp phủ vẫn hiển thị).
Trên Windows có đường dẫn chứa dấu cách: dùng JDK 17 của Android Studio và thêm
`-ProbolectricRuntimeDir=<đường dẫn 8.3 chứa android-all-instrumented jar>`.

Ảnh trước/sau từng giai đoạn: `docs/design/phase-*/`.
