# Image Recolor Tool

Ứng dụng full-stack xử lý ảnh chạy local, gồm backend FastAPI và frontend HTML/CSS/JS thuần.

Hệ thống hiện hỗ trợ 3 workflow chính:

- Recolor: phân tích màu chủ đạo bằng K-means rồi thay màu theo mapping.
- Sharpen: làm nét ảnh bằng unsharp mask, có thể chọn nguồn là ảnh gốc hoặc ảnh đã xử lý gần nhất.
- Remove background: tách nền với rembg/GrabCut/K-means, hỗ trợ nền transparent, solid color hoặc blur.

## Tính năng nổi bật

- Upload ảnh và xem preview ngay trên giao diện.
- Trích xuất cụm màu chủ đạo (k từ 2 đến 10), hiển thị HEX/RGB/tỉ lệ xuất hiện.
- Đổi màu từng cụm bằng color picker, xuất kết quả PNG.
- Sharpen với cường độ tùy chỉnh (0.1 đến 5.0).
- Xóa nền với cơ chế fallback thông minh:
- Ưu tiên method người dùng chọn.
- Nếu mask không đạt chất lượng, tự thử method khác.
- Trả về thông tin method thực tế đã dùng, có fallback hay không, và mask coverage.
- Lưu toàn bộ metadata cục bộ theo từng image_id để truy vết lịch sử xử lý.

## Công nghệ sử dụng

- Backend: FastAPI, Pydantic
- Xử lý ảnh: OpenCV, NumPy, scikit-learn (KMeans)
- Tách nền AI (tùy chọn): rembg (model mặc định: isnet-general-use)
- Frontend: HTML + CSS + JavaScript (không framework)

## Cấu trúc dự án

```text
.
├─ backend/
│  ├─ app/
│  │  ├─ api/routes/images.py          # API endpoints
│  │  ├─ core/config.py                # Settings + tạo thư mục lưu trữ
│  │  ├─ models/schemas.py             # Request/Response + metadata schema
│  │  ├─ processing/color_processor.py # K-means, recolor, sharpen, remove bg
│  │  ├─ services/image_service.py     # Business logic
│  │  └─ storage/local_storage.py      # Lưu file ảnh/metadata local
│  └─ storage/
│     ├─ uploads/                      # Ảnh upload gốc
│     ├─ processed/                    # Ảnh đã xử lý
│     ├─ masks/                        # Mask tách nền
│     └─ metadata/                     # Metadata JSON theo image_id
├─ frontend/
│  ├─ index.html
│  ├─ css/styles.css
│  ├─ js/app.js
│  └─ img/
├─ requirements.txt
└─ README.md
```

## Cài đặt và chạy local

1. Tạo virtual environment.

```bash
python -m venv .venv
```

2. Kích hoạt môi trường:

- Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

- macOS/Linux:

```bash
source .venv/bin/activate
```

3. Cài dependencies:

```bash
pip install -r requirements.txt
```

4. Chạy server:

```bash
uvicorn backend.app.main:app --reload
```

5. Truy cập ứng dụng:

- UI: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- Healthcheck: http://127.0.0.1:8000/health

## API hiện có

Base path: `/api/images`

1. `POST /upload`
- Input: `multipart/form-data`, field `file`
- Output: `image_id`, `preview_url`, `original_filename`

2. `POST /analyze`
- Body:

```json
{
  "image_id": "<id>",
  "k": 5
}
```

- `k` trong khoảng 2..10

3. `POST /recolor`
- Body:

```json
{
  "image_id": "<id>",
  "color_mapping": {
    "#AABBCC": "#112233"
  }
}
```

4. `POST /sharpen`
- Body:

```json
{
  "image_id": "<id>",
  "source_version": "original",
  "intensity": 1.2
}
```

- `source_version`: `original` hoặc `processed`
- `intensity`: > 0 và <= 5

5. `POST /remove-background`
- Body:

```json
{
  "image_id": "<id>",
  "source_version": "original",
  "method": "rembg",
  "background_mode": "transparent",
  "background_color": "#FFFFFF",
  "blur_strength": 9
}
```

- `method`: `rembg` | `grabcut` | `kmeans`
- `background_mode`: `transparent` | `solid` | `blur`

6. `GET /{image_id}`
- Trả về ảnh gốc đã upload.

7. `GET /{image_id}/info`
- Trả về metadata của ảnh: lịch sử xử lý, kết quả phân tích màu, lần sharpen gần nhất, lần remove background gần nhất.

## Luồng xử lý trong UI

1. Chọn ảnh và bấm Upload.
2. Tab Recolor:
- Chọn số cụm màu `k`.
- Bấm Analyze Colors.
- Chỉnh màu mục tiêu từng swatch.
- Bấm Apply Recolor.
3. Tab Sharpen:
- Chọn nguồn ảnh (gốc hoặc processed).
- Chọn intensity.
- Bấm Apply Sharpen.
4. Tab Background:
- Chọn nguồn ảnh.
- Chọn method và background mode.
- Nếu mode là solid thì chọn màu nền.
- Nếu mode là blur thì chọn blur strength (số lẻ, 1..51).
- Bấm Remove Background.
5. Dùng Download Result để tải ảnh kết quả mới nhất.

## Chi tiết lưu trữ local

- Ảnh gốc: `backend/storage/uploads/<image_id>.<ext>`
- Ảnh kết quả: `backend/storage/processed/<image_id>-<suffix>.png`
- Mask tách nền: `backend/storage/masks/<image_id>-mask-<suffix>.png`
- Metadata: `backend/storage/metadata/<image_id>.json`

Mỗi thao tác xử lý tạo thêm một ảnh kết quả mới và cập nhật `latest_processed_image` trong metadata.

## Lưu ý vận hành

- Nếu `rembg` không sẵn sàng hoặc cho mask không đạt chất lượng, hệ thống sẽ tự fallback sang `grabcut` hoặc `kmeans`.
- Với `source_version = processed`, cần có kết quả xử lý trước đó; nếu chưa có API sẽ trả lỗi 400.
- Ảnh xuất hiện dưới `/storage/...` là static files được mount trực tiếp bởi FastAPI.

## Hướng phát triển đề xuất

- Bổ sung endpoint xóa ảnh cũ và dọn storage theo TTL.
- Thêm test tự động cho pipeline xử lý ảnh.
- Khóa phiên bản dependency trong `requirements.txt` để tăng tính tái lập môi trường.
