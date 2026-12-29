# Design system — SafeRoute

Hướng thiết kế: **biển chỉ đường**. Tấm xanh đặc với đường viền trắng mảnh nằm lùi vào trong, chỉ
dành cho thứ quan trọng nhất của màn hình; mọi thứ còn lại nằm yên trên nền xanh nhạt và thẻ trắng.
Ít icon, không dùng emoji. Lý do và các quyết định theo màn:
`docs/superpowers/specs/2026-12-29-road-sign-ui-design.md`.

| Thành phần | Vị trí |
|---|---|
| Màu (sáng/tối) | `frontend/app/src/main/res/values/colors.xml`, `values-night/colors.xml` |
| Thang chữ (Be Vietnam Pro, OFL) | `res/values/type.xml`, `res/font/` |
| Theme Material 3, splash | `res/values/themes.xml` |
| Style component | `res/values/styles_polish.xml` |
| Logo, launcher icon, splash | `scripts/design/generate_logo.py` (ghim bản đồ chứa con đường, chấm cam là nguy cơ; 4 hướng đã cân nhắc: `logo-concepts.png`) |
| Tấm biển, viền trong của nút | `res/drawable/bg_sign.xml`, `fg_sign_line.xml` |
| Biển tam giác (ghim, danh sách, dải đường) | `feature/map/HazardSign.java` |
| Dải đường của một tuyến | `feature/routing/RoadStripView.java`, `RouteProgress.java` |
| Ảnh nhỏ trong danh sách | `feature/reports/ReportThumbs.java` |
| Hình minh họa | `scripts/design/generate_illustrations.py` |
| Chuyển màn, rung, skeleton | `feature/shared/Motion.java`, `Haptics.java`, `Skeleton.java`, `res/animator/` |

Quy ước:

- Bo góc: thẻ 16dp, nút và ô nhập 12dp, ảnh nhỏ 10dp, nhãn 7dp. Nút cao 54dp.
- Nút chính dùng `Widget.SafeRoute.Primary` (có viền trong). Nút khai báo trong XML luôn ghi rõ `style`,
  vì style mặc định của theme không mang viền này.
- Xanh lá chỉ có nghĩa "đã xác minh". Mức độ đi theo vàng nâu, cam, đỏ và luôn có chữ hoặc kích thước đi kèm.
- Biển viền liền là đã xác minh, viền đứt là chưa xác minh. Mức cao thì lớn hơn và nền đỏ.
- Nút quay lại chỉ có một kiểu: `Widget.SafeRoute.Back`.

## Xem lại giao diện không cần thiết bị

```
gradlew :app:testDebugUnitTest -Pscreenshots --tests "*ScreenshotGalleryTest*"
```
Ảnh nằm ở `frontend/app/build/screenshots/` (bản đồ nền cần OpenGL nên trống, lớp phủ vẫn hiển thị).
Trên Windows có đường dẫn chứa dấu cách: dùng JDK 17 của Android Studio và thêm
`-ProbolectricRuntimeDir=<đường dẫn 8.3 chứa android-all-instrumented jar>`.

Ảnh trước/sau từng giai đoạn: `docs/design/phase-*/`. Bản hiện tại: `docs/design/road-sign/`.
Ảnh hiện trường trong các hình là hình vẽ bằng mã, không phải ảnh thật.

## Chuyển động và phản hồi

- Mở màn con: hiện dần và trồi lên 16dp (khoảng 280ms); bấm quay lại thì chạy ngược. Đổi tab: chỉ
  hiện dần. Khi người dùng tắt hiệu ứng trong cài đặt máy thì không chạy hiệu ứng nào.
- Rung chỉ khi một thao tác hoàn tất hoặc bị từ chối: gửi báo cáo, bình chọn, duyệt. Chạm thường
  không rung.
- Trong lúc tải, khung giữ chỗ có cùng hình dạng với nội dung thật và nhấp nháy chậm (không dùng
  hiệu ứng quét), nên bố cục không bị nhảy khi dữ liệu về.

## Khả năng tiếp cận (kiểm bằng test, chạy mỗi lần build)

- `AccessibilityAuditTest`: duyệt các màn chính, báo lỗi khi vùng chạm nhỏ hơn 48dp, khi nút
  không có nhãn đọc được, hoặc khi ảnh không có nhãn mà cũng không được đánh dấu là trang trí.
- `ColorContrastTest`: chữ đạt tương phản 4.5:1, chấm trạng thái và marker đạt 3:1, ở cả chế độ
  sáng lẫn tối. 
