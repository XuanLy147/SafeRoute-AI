# Hạ tầng — chính sách 0 đồng

Dự án chỉ dùng dịch vụ **miễn phí, không cần API key trả phí** (xem `AGENTS.md`, mục 11).
Cổng `scripts/qa/verify_zero_cost.py` chạy trên mọi push/PR và chặn endpoint trả phí,
SDK trả phí, workflow deploy cloud và GitHub runner tính phí.

| Thành phần | Dùng | Ghi chú |
|---|---|---|
| Bản đồ | MapLibre + OpenFreeMap | Không key, không giới hạn tính phí |
| Routing | OSRM (FOSSGIS public cho demo nhỏ, hoặc OSRM tự host bằng Docker) | Public server: tối đa 1 request/giây |
| Database | PostGIS trong Docker local | |
| Ảnh | Volume Docker local | |
| AI | YOLO chạy CPU trong container local | |
| CI | GitHub Actions, runner `ubuntu-latest`, repo public | Miễn phí với repo public |

Hiện **không deploy**. Template Google Cloud Run đã gỡ khỏi repo (vẫn còn trong lịch sử Git).
Nếu sau này cần demo online, chỉ chọn gói free **không yêu cầu gắn thẻ thanh toán**
(hoặc chạy local và mở qua Cloudflare Tunnel), rồi cập nhật bảng trên và cổng kiểm tra.
