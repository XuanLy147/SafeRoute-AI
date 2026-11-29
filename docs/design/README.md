# Design system — SafeRoute

Hướng thiết kế: tự nhiên, điềm tĩnh, ít icon và không dùng emoji. Chữ, khoảng cách và
màu sắc làm nên giao diện; icon chỉ dùng khi giúp nhận diện nhanh hơn.

| Thành phần | Vị trí |
|---|---|
| Màu (sáng/tối) | `frontend/app/src/main/res/values/colors.xml`, `values-night/colors.xml` |
| Thang chữ (Be Vietnam Pro, OFL) | `res/values/type.xml`, `res/font/` |
| Theme Material 3, splash | `res/values/themes.xml` |
| Style component | `res/values/styles_polish.xml` |
| Logo, launcher icon, splash | `scripts/design/generate_logo.py` (ghim bản đồ chứa con đường, chấm cam là nguy cơ; 4 hướng đã cân nhắc: `logo-concepts.png`) |
| Chuyển màn, rung, skeleton | `feature/shared/Motion.java`, `Haptics.java`, `Skeleton.java`, `res/animator/` |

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
  sáng lẫn tối. Màu hổ phách đã chỉnh từ `#E8920C` sang `#C97A00` để đạt mức 3:1.
