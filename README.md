# Saro

*Cùng bạn đi đường an toàn.*

Saro là ứng dụng Android giúp mọi người báo cho nhau chỗ đường hư. Bạn chụp một tấm ảnh, AI gợi ý
loại hư hỏng, người kiểm duyệt xác minh, rồi chỗ đó hiện lên bản đồ cho ai cũng thấy. Khi tìm đường,
Saro cho biết tuyến nào có **ít nguy cơ đã được ghi nhận hơn**.

![Màn chào, bản đồ, AI nhận ra ổ gà, báo cáo đã xác minh, so sánh hai tuyến](docs/design/readme/screens.jpg)

*Ảnh chụp trên điện thoại thật với dữ liệu minh họa. Ảnh đường: © KartaView contributors,
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), đã cắt lại.
Bản đồ: © OpenStreetMap contributors, OpenFreeMap.*

Dự án bắt đầu từ Hackathon SGU 2026–2027 (nhóm COME FOR FOOD) với tên SafeRoute AI. Saro là tên hiển thị;
repository, package Android, API và mô hình vẫn dùng tên SafeRoute.

## Làm được gì

**Người dùng**

- Xem bản đồ các chỗ hư hỏng, lọc theo loại, xem mức độ; đăng nhập để xem ảnh. Chỗ chưa xác minh luôn được ghi rõ.
- Gửi báo cáo bằng ảnh và vị trí. AI chỉ gợi ý; bạn sửa lại được, hoặc tự chọn khi AI không nhận ra.
- Mất mạng thì báo cáo nằm chờ trên máy và tự gửi khi có mạng, không bị gửi hai lần.
- Bình chọn, bấm "Vẫn còn" hoặc "Đã sửa", nhận thông báo trong app khi báo cáo có kết quả.
- So sánh các tuyến đường theo số nguy cơ đã ghi nhận trên từng tuyến.
- Đổi mật khẩu, xóa tài khoản, dùng giao diện sáng hoặc tối.

**Người kiểm duyệt và quản trị viên**

- Duyệt hàng chờ: xác minh hoặc từ chối kèm lý do, đánh dấu đã sửa, xem báo cáo nghi trùng.
- Quản trị viên cấp quyền, cấp mã đặt lại mật khẩu và xem lịch sử cấp quyền.

### Một báo cáo đi qua những bước nào

```mermaid
flowchart LR
    A[Gửi báo cáo] --> B[Chờ xác minh]
    B -->|người kiểm duyệt| C[Đã xác minh]
    B -->|người kiểm duyệt| D[Bị từ chối]
    C -->|đã sửa đường| E[Đã khắc phục]
```

Bình chọn không thay cho xác minh, và không ai được tự duyệt báo cáo của mình. Báo cáo tự rời bản đồ khi quá lâu
không ai xác nhận lại: 180 ngày nếu đã xác minh, 30 ngày nếu còn chờ.

## Bên trong

```mermaid
flowchart LR
    App[App Android] -->|HTTP| API[FastAPI]
    App --> Tiles[OpenFreeMap]
    API --> DB[(PostgreSQL + PostGIS)]
    API --> AI[YOLOv12s chạy CPU]
    API --> OSRM[OSRM]
```

| Phần | Công nghệ | Thư mục |
|---|---|---|
| Ứng dụng | Java 17, Android XML Views, MapLibre Native, Android 8.0 trở lên | [`frontend/`](frontend/README.md) |
| Máy chủ | Python 3.11, FastAPI, Alembic | [`backend/`](backend/README.md) |
| Dữ liệu | PostgreSQL 16, PostGIS 3.4 | `backend/migrations/` |
| AI | YOLOv12s, nhãn `D00` `D10` `D20` `D40` `Repair` | [`model ai/`](model%20ai/MODEL_CARD.md) |
| Hạ tầng | Docker trên máy, GitHub Actions | [`infra/`](infra/README.md) |

Dự án theo **chính sách 0 đồng**: không khóa API trả phí, không dịch vụ đòi gắn thẻ, không máy chủ đám mây tính phí.
Một cổng tự động kiểm tra điều này ở mỗi lần push.

## Chạy thử

Cần có: Docker Desktop, Python 3 (để tạo khóa ngẫu nhiên), Android Studio với SDK 35.

**1. Máy chủ** (PowerShell, tại thư mục gốc)

```powershell
git clone https://github.com/XuanLy147/SafeRoute-AI.git
cd SafeRoute-AI
$env:POSTGRES_PASSWORD = python -c "import secrets; print(secrets.token_hex(20))"
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
docker compose -f backend/docker-compose.yml up --build -d
```

Cất hai giá trị này ở nơi riêng tư, lần chạy sau dùng lại đúng chúng. Mở <http://localhost:8000/ready> để xem
máy chủ, AI và chấm điểm đã sẵn sàng chưa; tài liệu API ở <http://localhost:8000/docs>.

**2. Ứng dụng**

- Máy ảo: mở `frontend/` bằng Android Studio rồi bấm Run. Địa chỉ máy chủ mặc định đã đúng.
- Điện thoại thật: cắm USB, bật gỡ lỗi USB, rồi chạy:

```powershell
adb reverse tcp:8000 tcp:8000
frontend\gradlew.bat -p frontend :app:installDebug "-PAPI_BASE_URL=http://127.0.0.1:8000/"
```

**3. Tài khoản quản trị đầu tiên**: đăng ký trong app, rồi cấp quyền bằng lệnh sau. Từ đó cấp quyền cho người khác ngay trong app.

```powershell
docker compose -f backend/docker-compose.yml exec backend python -m app.bootstrap_admin --email EMAIL_DA_DANG_KY
```

Sao lưu, khôi phục, cấp mã mật khẩu và tạo bản phát hành: xem [hướng dẫn vận hành](docs/OPERATIONS.md).

## Kiểm thử

```sh
# Android
./frontend/gradlew -p frontend :app:testDebugUnitTest :app:lintDebug :app:assembleDebug

# Máy chủ: lint và toàn bộ test trên PostGIS tạm trong Docker
sh scripts/qa/run_backend_tests.sh
python scripts/qa/verify_contract.py
python scripts/qa/verify_zero_cost.py

# Container thật: quyền riêng tư, dữ liệu xấu, nhiều người bấm cùng lúc
docker build -f backend/Dockerfile -t saferoute-tv345:integration .
python scripts/qa/verify_container.py
python scripts/qa/verify_edge_cases.py
```

Trừ `verify_zero_cost.py`, các script Python cần Python 3.11 đã cài `backend/requirements-dev.txt` và `backend/requirements-ai.txt`,
xem [cài đặt để phát triển](docs/handoff/LOCAL_DEVELOPMENT.md).

Lần chạy ngày 30/12/2026: 172 test Android và 230 test máy chủ đều đạt; đã dùng thử trọn luồng trên Redmi Note 11.
Chi tiết trong [nhật ký dự án](AI_TRACKER.md). GitHub Actions chạy lại các test khi có pull request vào `main`.

## Giới hạn cần biết

- **Saro không hứa tuyến nào an toàn.** Không có cảnh báo chỉ có nghĩa là chưa ai báo.
- **AI còn yếu và chưa được đo trên đường Việt Nam.** Trên 289 ảnh chụp từ drone, mAP50 chỉ đạt 0,174;
  vì vậy AI chỉ gợi ý, con người quyết định. Xem [model card](model%20ai/MODEL_CARD.md).
- **Thang điểm nguy cơ là bản thử nghiệm**, chưa kiểm chứng ngoài thực địa.
- **Tuyến là tuyến ô tô**, chưa có tuyến riêng cho xe máy hay giao thông trực tiếp. OSRM công cộng chỉ hợp cho demo nhỏ.
- **Chưa có máy chủ công khai.** Muốn dùng thì phải tự chạy trên máy mình.

Danh sách đầy đủ: [giới hạn đã biết](docs/release/KNOWN_LIMITATIONS.md).

## Tài liệu

[Vận hành](docs/OPERATIONS.md) · [Cài đặt để phát triển](docs/handoff/LOCAL_DEVELOPMENT.md) ·
[API](docs/api/README.md) · [Thiết kế giao diện](docs/design/README.md) ·
[Kịch bản demo](docs/release/DEMO_SCRIPT.md) · [Quy tắc cho AI agent](AGENTS.md)

Không đưa `.env`, `local.properties`, khóa, ảnh cá nhân hay file build lên Git.

## Giấy phép

Repository chưa chọn giấy phép mã nguồn. Phông chữ Be Vietnam Pro theo
[SIL OFL](frontend/third_party_licenses/BeVietnamPro-OFL.txt). Giấy phép của mô hình AI và dữ liệu huấn luyện
cần được xác nhận trước khi phân phối rộng.
