# Vận hành SafeRoute

Dành cho người duy trì. Mọi thứ chạy bằng Docker trên máy của bạn, không dùng dịch vụ tính phí.

## Chạy backend

```powershell
$env:POSTGRES_PASSWORD = python -c "import secrets; print(secrets.token_hex(20))"
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
docker compose -f backend/docker-compose.yml up --build -d
```

Giữ lại hai giá trị này ở nơi riêng tư. Mất `POSTGRES_PASSWORD` thì không vào lại được database cũ;
đổi `SECRET_KEY` thì mọi người phải đăng nhập lại.

`/health` cho biết tiến trình còn sống. `/ready` cho biết database, AI và chấm điểm đã sẵn sàng.
Chỉ chạy **một** tiến trình backend: giới hạn tần suất và nhịp gọi OSRM nằm trong bộ nhớ tiến trình.

## Quản trị viên đầu tiên

Đăng ký tài khoản trong app, rồi:

```powershell
docker compose -f backend/docker-compose.yml exec backend python -m app.bootstrap_admin --email EMAIL_DA_DANG_KY
```

Lệnh hỏi lại email để xác nhận. Sau đó cấp quyền cho người khác trong app: Quản trị, Tài khoản.

## Người dùng quên mật khẩu

App không gửi email. Quản trị viên mở tài khoản đó, chọn "Cấp mã mật khẩu" và đưa mã cho đúng chủ
tài khoản. Mã dùng một lần, hết hạn sau 30 phút, máy chủ chỉ giữ bản băm. Người dùng nhập mã ở màn
"Quên mật khẩu". Không cấp mã cho chính mình được; dùng "Đổi mật khẩu".

## Sao lưu và khôi phục

Chạy trong Git Bash, thay tên container theo `docker ps`:

```sh
sh scripts/ops/backup.sh DB_CONTAINER APP_CONTAINER
sh scripts/ops/restore.sh backups/THU_MUC DB_CONTAINER APP_CONTAINER
```

Bản sao lưu gồm database và ảnh riêng tư: đừng để vào Git hay nơi công khai. Khôi phục chỉ chạy trên
database chưa có người dùng, nên không ghi đè dữ liệu đang dùng.

## Bản phát hành Android

Tạo khóa một lần, lưu **ngoài** repository và sao lưu kỹ. Mất khóa thì không cập nhật được app đã cài.

```powershell
keytool -genkeypair -keystore C:\khoa\saferoute.jks -alias saferoute -keyalg RSA -keysize 4096 -validity 10000
$env:SAFEROUTE_KEYSTORE = "C:\khoa\saferoute.jks"
$env:SAFEROUTE_KEY_ALIAS = "saferoute"
$env:SAFEROUTE_KEYSTORE_PASSWORD = "..."
$env:SAFEROUTE_KEY_PASSWORD = "..."
frontend\gradlew.bat -p frontend :app:assembleRelease "-PAPI_BASE_URL=https://DIA_CHI_BACKEND/"
```

Bản phát hành chỉ chấp nhận HTTPS. Tăng `versionCode` trong `frontend/app/build.gradle.kts` trước mỗi lần.

## Routing cho nhiều người dùng

OSRM công cộng chỉ hợp cho demo nhỏ (1 yêu cầu/giây, tuyến ô tô). Khi mở rộng, tự chạy OSRM bằng Docker
rồi đặt `OSRM_BASE_URL` và `OSRM_URL_STYLE`. Tuyến xe máy cần hồ sơ (profile) riêng lúc dựng dữ liệu.

## Mở ra internet

Chưa làm và chưa kiểm chứng. Tối thiểu cần: một máy luôn bật, HTTPS phía trước backend, sao lưu định kỳ,
và chỉ dùng gói miễn phí không yêu cầu gắn thẻ (AGENTS.md mục 11).
