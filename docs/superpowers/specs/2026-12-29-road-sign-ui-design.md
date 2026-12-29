# Giao diện "Biển chỉ đường"

Ngày 29/12/2026. Chủ dự án đã xem ba hướng vẽ với nội dung thật của ứng dụng và chọn hướng này cho toàn bộ app.

## Sửa đổi sau khi xem bản dựng (29/12/2026)

Chủ dự án thấy các khối xanh đặc xấu. **Bỏ hoàn toàn tấm biển xanh và đường viền trắng bên trong.** Phần này thay cho mọi
chỗ bên dưới nói về "tấm biển":

- Ô tìm đường, thẻ tài khoản và tuyến đề xuất là thẻ trắng. Tuyến đề xuất nhận ra nhờ nhãn và số phút màu xanh.
- Xanh đặc chỉ còn ở nút chính (`#2257D6`, bản tối `#3563D9`), phẳng, bo góc 14 dp. Lựa chọn đang bật dùng nền xanh rất nhạt.
- Nền trang trung tính hơn: `#F3F6FB`. Chữ `#14213D`, chữ phụ `#566381`.
- Màn chào là một cảnh đường qua đồi, không phải mảng xanh. Màn khởi động dùng màu nền trang.

Giữ nguyên biển tam giác, dải đường, ảnh nhỏ, ảnh tràn ngang và nút quay lại.

## Mục đích

Giao diện cũ dùng được nhưng màn nào cũng giống nhau: nền trắng, chữ đen, hộp xám, nút xanh; không có ảnh,
không có gì gợi đến đường sá. Bản mới phải đẹp hơn và nhìn là biết ứng dụng về đường, không đổi luồng hay quy tắc nào.

## Ý tưởng

Biển chỉ đường Việt Nam: tấm xanh đặc, một đường viền trắng mảnh nằm lùi vào trong. Tấm biển chỉ dành cho thứ quan
trọng nhất của màn hình (ô tìm đường, tuyến được đề xuất, thẻ tài khoản, nút chính). Mọi thứ còn lại nằm yên trên nền
xanh nhạt và thẻ trắng. Nguy cơ vẽ bằng biển tam giác vàng viền đỏ.

## Màu và hình

| Vai trò | Sáng | Tối |
|---|---|---|
| Tấm biển | `#1746B8` | `#1D4CC2` |
| Nền trang | `#EDF2FA` | `#0B1426` |
| Thẻ | `#FFFFFF` | `#13203A` |
| Chữ / chữ phụ | `#0F2350` / `#50618A` | `#EAF0FC` / `#A9B7D6` |
| Vàng / đỏ của biển báo | `#FFC928` / `#D8392B` | như bản sáng |
| Mặt đường | `#33415F`, trên tấm biển là `#0C2E80` | như bản sáng |

- Bo góc: thẻ 16, nút 12, ảnh nhỏ 10, nhãn 7 dp. Nhãn là hình chữ nhật bo góc, không phải viên thuốc.
- Mức độ đi theo dải vàng nâu, cam, đỏ; màu xanh lá chỉ còn nghĩa "đã xác minh".
- Phông Be Vietnam Pro có sẵn, tiêu đề đậm và lớn hơn. Không tải phông mới.

## Quyết định theo màn

- **Bản đồ:** tấm biển "Bạn muốn đi đâu?" mở tìm đường, chuông nằm trong tấm biển. Bộ lọc, "Gần bạn" và "Tìm khu vực"
  là ba nút nhỏ bên dưới. Danh sách có ảnh nhỏ.
- **Ghim:** đã xác minh thì viền liền, nền đặc; chưa xác minh thì nền trắng, viền đứt. Mức cao lớn hơn và nền đỏ, mức
  thấp nhỏ hơn. Nhãn vẫn là "Chưa xác minh".
- **Chi tiết báo cáo:** ảnh tràn ngang, tấm trắng kéo lên trên ảnh, thanh mức độ ba nấc.
- **So sánh tuyến:** bản đồ trên cùng. Mỗi tuyến có một dải đường cho thấy nguy cơ nằm ở đoạn nào, tính trên máy từ vị
  trí nguy cơ và hình học tuyến do máy chủ trả về. Không thêm con số mới. Nhãn "Ít hư hỏng hơn" chỉ hiện khi điểm của
  tuyến đề xuất thật sự thấp hơn mọi tuyến khác.
- **Ảnh nhỏ:** chỉ tải khi hàng hiện ra trên màn, giữ trong bộ nhớ, tách theo phiên đăng nhập. Khách, báo cáo không có
  ảnh hoặc ảnh lỗi thì thấy biển tam giác thay cho ảnh.
- **Nút quay lại:** một kiểu duy nhất cho mọi màn.

## Không đổi

Luồng, quy tắc nghiệp vụ, API, id của view, chú thích OpenStreetMap/OSRM và các ghi chú an toàn. Logo giữ nguyên.

## Kiểm tra

`AccessibilityAuditTest`, `ColorContrastTest` (thêm các cặp màu của tấm biển), test cho phép tính vị trí trên dải đường,
xem ảnh chụp mọi màn ở bản sáng và các màn chính ở bản tối, chạy trên điện thoại thật.
