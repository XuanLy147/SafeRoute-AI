# Giới hạn đã biết (cập nhật 2026-12-29)

- **AI chưa được đo trên đường Việt Nam.** Model học từ dữ liệu nước ngoài; chưa có ảnh điện thoại
  chụp đường Việt Nam đã gắn nhãn để đo hay huấn luyện thêm. Giấy phép của checkpoint gốc cần được
  xác nhận trước khi phân phối rộng.
- **Thang điểm nguy cơ là bản thử nghiệm.** Trọng số do nhóm chọn, chưa kiểm chứng ngoài thực địa.
  Không có cảnh báo không có nghĩa là đường an toàn.
- **Tuyến là tuyến ô tô.** OSRM công cộng không có hồ sơ xe máy hay giao thông trực tiếp và chỉ hợp cho demo nhỏ.
- **Chưa có máy chủ công khai.** Backend chỉ chạy trên máy của người duy trì, một tiến trình.
- **Không có thông báo đẩy hay email.** Thông báo nằm trong app; quên mật khẩu cần mã từ quản trị viên.
- **Ảnh không được làm mờ tự động.** Người dùng đã đăng nhập xem được ảnh của báo cáo công khai; app nhắc đừng gửi ảnh
  thấy rõ mặt người hoặc biển số, người kiểm duyệt cần từ chối ảnh như vậy.
- Màn hình bản đồ khi xoay ngang dùng được nhưng chật: hai nút che một phần hàng bộ lọc. App thiết kế cho màn dọc.
- Báo cáo chờ quá 7 ngày trên máy sẽ bị máy chủ từ chối; app nói rõ và giữ lại cho người dùng xóa.
- Ảnh đã tải lên nhưng báo cáo không được gửi sẽ nằm lại riêng tư trên máy chủ.
- Bản nháp chưa vào hàng chờ có thể phải chọn lại ảnh nếu app bị dừng hẳn hoặc ảnh gốc bị xóa.
- Test với ảnh và tọa độ tổng hợp không chứng minh độ chính xác hay độ an toàn ngoài thực địa.

Phần dưới là ghi chép lịch sử, không mô tả trạng thái hiện tại.

## Provider retest and local cleanup — 2026-11-07

User supplied a Routes key, now stored only in ignored backend/.env. Direct
Google Routes request returned HTTP 403 / API_KEY_ANDROID_APP_BLOCKED; the real
backend adapter raised RouteServiceAuthError (HTTP 502 mapping). No live Routes
success is claimed. This supersedes earlier missing-key status. See
evidence/routes-provider-auth.txt. Use a separate server-authorized Routes key.

At user choice, C:/dev retains SafeRoute-AI (original dirty repository) and
SafeRoute-AI-full-release (most complete integration). Other SafeRoute backups
and the backend runtime worktree were relocated under .local-archive, ignored
locally; frontend duplicate worktrees were unregistered. A baseline directory
remnant was archived after Windows long-path deletion failed. Other projects
were untouched. Main is still not merged.
