# Kiến trúc SafeRoute AI

```text
Android Java + XML (TV1/TV2)
   | HTTPS / REST
   v
FastAPI (TV3)
   |-- Auth/Reports/Votes/Review --> PostgreSQL/PostGIS
   |-- AI detect (TV4) -------> YOLOv12s v1.1
   |-- Routing (TV5) --------> OSRM + chấm điểm nguy cơ trên PostGIS
```

## Chức năng P0

1. Ảnh + vị trí GPS → AI gợi ý → người dùng sửa/nhập thủ công → tạo report PENDING → marker trên map.
2. Reviewer xác minh/từ chối; vote cộng đồng không thay quyền reviewer. Báo cáo đã xác minh có thể chuyển sang RESOLVED, hoặc rời bản đồ khi quá hạn mà không ai xác nhận lại.
3. Điểm A/B → OSRM trả các tuyến → phân tích nguy cơ ghi nhận trên dữ liệu PostGIS → đề xuất tuyến và lý do, không bảo đảm tuyệt đối an toàn.

## Hợp đồng

[OpenAPI](api/openapi.json) sinh từ backend thật, kèm [các thay đổi theo ngày](api/README.md).
