# Nội dung thuyết trình / Presentation Content

## 1. Mục tiêu - Ý nghĩa của hệ thống / Goals - Meaning of the System

### Slide 1. Giới thiệu đề tài / Topic Introduction
**VI:** Hệ thống Image Recolor Tool là một ứng dụng xử lý ảnh chạy local, cho phép người dùng tải ảnh lên, phân tích màu chủ đạo, đổi màu ảnh, làm nét ảnh và tách nền chỉ bằng vài thao tác trên giao diện web. Mục tiêu của hệ thống là biến các kỹ thuật xử lý ảnh cổ điển và AI thành một công cụ trực quan, dễ dùng và có thể chạy độc lập trên máy cá nhân.

**EN:** Image Recolor Tool is a local image-processing application that lets users upload images, extract dominant colors, recolor images, sharpen details, and remove backgrounds through a simple web interface. The goal is to turn classical image-processing and AI techniques into a practical, visual tool that can run independently on a personal machine.

### Slide 2. Ý nghĩa thực tiễn / Practical Significance
**VI:** Hệ thống có ý nghĩa ở cả mặt học thuật lẫn ứng dụng thực tế. Về học thuật, đây là ví dụ tổng hợp của nhiều kỹ thuật như K-means clustering, segmentation, compositing và unsharp masking. Về thực tế, hệ thống có thể hỗ trợ thiết kế, chỉnh ảnh sản phẩm, tạo ảnh minh họa và chuẩn bị dữ liệu cho các quy trình xử lý tiếp theo.

**EN:** The system is meaningful both academically and practically. On the academic side, it combines techniques such as K-means clustering, segmentation, compositing, and unsharp masking. In practice, it can support design work, product image editing, illustration generation, and preparation of images for downstream processing.

### Slide 3. Giá trị nổi bật / Key Value
**VI:** Điểm mạnh của hệ thống là chạy local, dễ triển khai, lưu trạng thái xử lý bằng metadata JSON và cho phép người dùng xem kết quả ngay sau khi thao tác. Ngoài ra, hệ thống còn có cơ chế fallback khi xóa nền để tăng độ ổn định.

**EN:** The strengths of the system are local execution, easy deployment, JSON-based metadata persistence, and immediate visual feedback after each action. It also includes fallback logic for background removal to improve reliability.

---

## 2. Kiến trúc - Mô hình hoạt động - Đặc điểm / Architecture - Operating Model - Characteristics

### Slide 4. Kiến trúc tổng thể / Overall Architecture
**VI:** Hệ thống được chia làm hai phần chính: backend FastAPI và frontend HTML/CSS/JavaScript thuần. Frontend gửi yêu cầu lên backend qua REST API. Backend xử lý ảnh bằng OpenCV, NumPy, scikit-learn và rembg, sau đó lưu ảnh và metadata vào bộ nhớ cục bộ.

**EN:** The system is split into two main parts: a FastAPI backend and a plain HTML/CSS/JavaScript frontend. The frontend sends requests to the backend through REST APIs. The backend processes images using OpenCV, NumPy, scikit-learn, and rembg, then stores images and metadata locally.

### Slide 5. Mô hình hoạt động / Operating Model
**VI:** Quy trình hoạt động gồm 4 bước: upload ảnh, phân tích hoặc xử lý, lưu kết quả, và hiển thị ảnh kết quả cho người dùng. Mỗi lần xử lý tạo ra một file ảnh mới và cập nhật metadata để theo dõi lịch sử thao tác.

**EN:** The workflow has four steps: upload the image, analyze or process it, save the result, and display the output to the user. Each processing step creates a new image file and updates metadata to track the history of operations.

### Slide 6. Đặc điểm hệ thống / System Characteristics
**VI:**
- Chạy local, không phụ thuộc cloud.
- Có giao diện trực quan, thao tác nhanh.
- Hỗ trợ nhiều workflow: recolor, sharpen, remove background.
- Lưu dữ liệu theo từng `image_id`.
- Có fallback khi segmentation không đạt chất lượng.

**EN:**
- Runs locally without cloud dependency.
- Provides a clear and interactive UI.
- Supports multiple workflows: recolor, sharpen, and background removal.
- Stores data per `image_id`.
- Includes fallback logic when segmentation quality is not good enough.

---

## 3. Chức năng chính kèm core code / Main Functions with Core Code

> Gợi ý trình bày: mỗi chức năng dùng 1 slide mô tả + 1 slide code core nếu cần.

### Slide 7. Upload ảnh / Image Upload
**VI:** Người dùng chọn file ảnh trên giao diện, frontend gửi ảnh lên backend bằng multipart/form-data. Backend lưu file gốc, sinh `image_id`, và tạo metadata ban đầu.

**EN:** The user selects an image file in the UI, and the frontend sends it to the backend using multipart/form-data. The backend stores the original file, generates an `image_id`, and creates the initial metadata.

**Core code:**
```python
async def upload_image(self, file_bytes: bytes, filename: str, mime_type: str | None) -> UploadResponse:
    metadata = self.storage.save_upload(
        file_bytes=file_bytes,
        original_filename=filename,
        mime_type=mime_type,
    )
    return UploadResponse(
        image_id=metadata.image_id,
        preview_url=metadata.preview_url,
        original_filename=metadata.original_filename,
    )
```

**Mô tả code / Code explanation:**
- **VI:** Hàm này là điểm vào của luồng upload. Backend nhận bytes ảnh, lưu file gốc vào storage và đồng thời tạo metadata ban đầu cho ảnh.
- **VI:** Sau khi lưu xong, API trả về `image_id` và `preview_url` để frontend có thể gọi tiếp các chức năng như phân tích màu, recolor, sharpen hoặc xóa nền.
- **EN:** This function handles upload, stores the original image with initial metadata, and returns identifiers used by the next API calls.

### Slide 8. Phân tích màu chủ đạo / Dominant Color Analysis
**VI:** Sau khi upload, hệ thống dùng K-means để gom các pixel thành `k` cụm màu. Mỗi cụm được tính RGB, HEX và phần trăm xuất hiện để tạo bảng màu có thể chỉnh sửa.

**EN:** After upload, the system uses K-means to group pixels into `k` color clusters. Each cluster is converted into RGB, HEX, and percentage coverage to build an editable palette.

**Core code:**
```python
def extract_dominant_colors(image_bgr: np.ndarray, k: int, max_sample_pixels: int = 50_000):
    image_rgb = bgr_to_rgb(image_bgr)
    pixels = image_rgb.reshape(-1, 3).astype(np.float32)

    if pixels.shape[0] > max_sample_pixels:
        rng = np.random.default_rng(42)
        sample_indices = rng.choice(pixels.shape[0], size=max_sample_pixels, replace=False)
        sample = pixels[sample_indices]
    else:
        sample = pixels

    model = KMeans(n_clusters=k, n_init=10, random_state=42)
    model.fit(sample)

    labels = model.predict(pixels)
    centers = np.clip(np.rint(model.cluster_centers_), 0, 255).astype(np.uint8)
    counts = np.bincount(labels, minlength=k)
    percentages = counts / counts.sum()
```

**Mô tả code / Code explanation:**
- **VI:** Ảnh được chuyển từ BGR sang RGB rồi làm phẳng thành danh sách pixel để mô hình K-means có thể xử lý.
- **VI:** Nếu ảnh quá lớn, hệ thống chỉ lấy mẫu một phần pixel để tăng tốc, sau đó vẫn dự đoán trên toàn ảnh để tính đúng tỉ lệ phần trăm của từng màu.
- **EN:** The function clusters image pixels into `k` dominant colors and computes each color's percentage in the image.

### Slide 9. Đổi màu ảnh / Recolor Image
**VI:** Ảnh sau khi phân tích sẽ được ánh xạ từ màu gốc sang màu mới do người dùng chọn. Mỗi pixel được gán về tâm màu gần nhất, rồi thay bằng màu đích tương ứng.

**EN:** After analysis, the image is mapped from the original palette to user-selected target colors. Each pixel is assigned to the nearest cluster center and replaced with the corresponding destination color.

**Core code:**
```python
def recolor_image(image_bgr: np.ndarray, source_hex_colors: List[str], color_mapping: dict[str, str]) -> np.ndarray:
    normalized_mapping = {key.upper(): value.upper() for key, value in color_mapping.items()}
    image_rgb = bgr_to_rgb(image_bgr)
    pixels = image_rgb.reshape(-1, 3)

    source_centers = np.array([hex_to_rgb_array(color) for color in source_hex_colors], dtype=np.uint8)
    replacement_palette = source_centers.copy()

    labels = _assign_pixels_to_centers(pixels, source_centers)
    recolored_pixels = replacement_palette[labels]
    recolored_image = recolored_pixels.reshape(image_rgb.shape).astype(np.uint8)
    return rgb_to_bgr(recolored_image)
```

**Mô tả code / Code explanation:**
- **VI:** Đầu tiên mapping màu được chuẩn hóa để tránh lỗi khác biệt chữ hoa/chữ thường của mã HEX.
- **VI:** Sau đó mỗi pixel được gán vào tâm màu nguồn gần nhất, và pixel đó được thay bằng màu đích tương ứng trong bảng thay thế.
- **EN:** The recolor flow normalizes color mapping, assigns each pixel to the nearest source cluster, and replaces it with the target color.

### Slide 10. Làm nét ảnh / Sharpen Image
**VI:** Chức năng sharpen giúp tăng độ sắc nét của ảnh bằng unsharp mask. Người dùng chọn nguồn ảnh và cường độ, hệ thống sẽ làm mờ nhẹ rồi trộn ngược lại để nhấn biên chi tiết.

**EN:** The sharpen function improves image clarity using unsharp masking. The user selects the source image and intensity, then the system blurs the image slightly and blends it back to emphasize edges.

**Core code:**
```python
def sharpen_image_unsharp_mask(image_bgr: np.ndarray, intensity: float) -> np.ndarray:
    amount = float(intensity)
    sigma = max(0.6, 0.8 + amount * 0.35)
    blurred = cv2.GaussianBlur(image_bgr, (0, 0), sigmaX=sigma, sigmaY=sigma)
    sharpened = cv2.addWeighted(image_bgr, 1.0 + amount, blurred, -amount, 0)
    return np.clip(sharpened, 0, 255).astype(np.uint8)
```

**Mô tả code / Code explanation:**
- **VI:** Đây là kỹ thuật unsharp mask: tạo một phiên bản ảnh bị blur nhẹ, rồi trộn ngược với ảnh gốc để làm nổi bật cạnh và chi tiết.
- **VI:** Tham số `intensity` điều khiển độ mạnh của hiệu ứng; cuối cùng kết quả được chặn về dải 0-255 để đảm bảo hợp lệ.
- **EN:** This unsharp-mask implementation sharpens edges by blending the original image with a softly blurred version.

### Slide 11. Xóa nền / Background Removal
**VI:** Hệ thống hỗ trợ ba method tách nền: `rembg`, `grabcut` và `kmeans`. Nếu method chính không tạo ra mask tốt, hệ thống sẽ tự chuyển sang method khác. Kết quả có thể là nền trong suốt, nền màu đơn hoặc nền blur.

**EN:** The system supports three background removal methods: `rembg`, `grabcut`, and `kmeans`. If the preferred method does not produce a good mask, the system automatically falls back to another method. The output can be transparent, solid-colored, or blurred background.

**Core code 1 - rembg:**
```python
def _rembg_foreground_mask(image_bgr: np.ndarray, model_name: str = DEFAULT_REMBG_MODEL) -> tuple[np.ndarray, str | None]:
    if not is_rembg_available():
        raise RuntimeError("rembg is not installed.")

    session = _get_rembg_session(model_name)
    image_rgb = bgr_to_rgb(image_bgr)
    raw_mask = rembg_remove(image_rgb, session=session, only_mask=True)

    if isinstance(raw_mask, bytes):
        mask_image = _decode_binary_image(raw_mask)
    elif isinstance(raw_mask, np.ndarray):
        mask_image = raw_mask
    else:
        mask_image = np.array(raw_mask)

    alpha_mask = _normalize_mask_image(mask_image, image_bgr.shape[:2])
    return refine_foreground_mask(alpha_mask), model_name
```

**Mô tả code / Code explanation:**
- **VI:** Hàm kiểm tra `rembg` khả dụng, tạo session model, rồi gọi `rembg_remove(..., only_mask=True)` để lấy mask foreground từ AI.
- **VI:** Mask nhận được có thể ở nhiều định dạng, nên hệ thống chuẩn hóa lại về đúng kích thước ảnh gốc và làm mượt để giảm nhiễu biên.
- **EN:** This method uses rembg AI to generate a foreground mask, then normalizes and refines it for stable compositing.

**Core code 2 - grabcut:**
```python
def _grabcut_foreground_mask(image_bgr: np.ndarray) -> np.ndarray:
    coarse_mask = _kmeans_foreground_mask(image_bgr)
    grabcut_mask = np.full(image_bgr.shape[:2], cv2.GC_PR_BGD, dtype=np.uint8)

    border = max(4, min(image_bgr.shape[:2]) // 40)
    grabcut_mask[:border, :] = cv2.GC_BGD
    grabcut_mask[-border:, :] = cv2.GC_BGD
    grabcut_mask[:, :border] = cv2.GC_BGD
    grabcut_mask[:, -border:] = cv2.GC_BGD

    probable_foreground = coarse_mask > 0
    sure_foreground = cv2.erode(coarse_mask, np.ones((7, 7), dtype=np.uint8), iterations=1) > 0
    sure_background = cv2.dilate(255 - coarse_mask, np.ones((9, 9), dtype=np.uint8), iterations=1) > 0

    grabcut_mask[probable_foreground] = cv2.GC_PR_FGD
    grabcut_mask[sure_foreground] = cv2.GC_FGD
    grabcut_mask[sure_background] = cv2.GC_BGD

    bg_model = np.zeros((1, 65), dtype=np.float64)
    fg_model = np.zeros((1, 65), dtype=np.float64)

    cv2.grabCut(image_bgr, grabcut_mask, None, bg_model, fg_model, 5, cv2.GC_INIT_WITH_MASK)
    foreground = np.where(
        (grabcut_mask == cv2.GC_FGD) | (grabcut_mask == cv2.GC_PR_FGD),
        255,
        0,
    ).astype(np.uint8)
    return foreground
```

**Mô tả code / Code explanation:**
- **VI:** GrabCut không chạy từ đầu mà dùng mask thô từ K-means làm prior để xác định vùng foreground/background tốt hơn.
- **VI:** Sau bước tối ưu lặp, kết quả được chuyển thành mask nhị phân 0/255 để dùng trực tiếp cho bước ghép nền (compositing).
- **EN:** GrabCut refines boundaries from a coarse K-means prior and outputs a clean binary foreground mask.

**Core code 3 - kmeans:**
```python
def _kmeans_foreground_mask(image_bgr: np.ndarray, clusters: int = 3) -> np.ndarray:
    resized, scale = _resize_for_processing(image_bgr, max_side=420)
    pixels = resized.reshape(-1, 3).astype(np.float32)

    model = KMeans(n_clusters=clusters, n_init=10, random_state=42)
    labels = model.fit_predict(pixels).reshape(resized.shape[:2])
    background_label = _estimate_background_label(labels)
    foreground_small = np.where(labels != background_label, 255, 0).astype(np.uint8)
    foreground_small = refine_foreground_mask(foreground_small)

    if scale != 1.0:
        foreground = cv2.resize(
            foreground_small,
            (image_bgr.shape[1], image_bgr.shape[0]),
            interpolation=cv2.INTER_LINEAR,
        )
    else:
        foreground = foreground_small

    return np.where(foreground > 127, 255, 0).astype(np.uint8)
```

**Mô tả code / Code explanation:**
- **VI:** Đây là phương án fallback nhanh: giảm kích thước ảnh để tăng tốc, phân cụm màu bằng K-means, rồi lấy cụm nền từ vùng viền ảnh.
- **VI:** Sau đó tạo mask foreground, hậu xử lý để giảm nhiễu, và resize về kích thước gốc để phục vụ các bước tiếp theo.
- **EN:** A fast fallback segmentation path using color clustering, border-based background estimation, and mask refinement.

### Slide 12. Lưu trạng thái xử lý / Persisting Processing State
**VI:** Sau mỗi thao tác, hệ thống thực hiện 2 bước: (1) cập nhật trạng thái trong metadata (danh sách ảnh đã xử lý và ảnh mới nhất), (2) ghi metadata ra file JSON theo `image_id`. Nhờ đó người dùng có thể xem lại lịch sử xử lý và tiếp tục pipeline từ ảnh processed mới nhất.

**EN:** After each operation, the system performs two steps: (1) update in-memory metadata state (processed history and latest output), and (2) persist metadata to a JSON file by `image_id`. This keeps the full processing history and lets users continue the pipeline from the latest processed image.

**Core code:**
```python
def recolor_image(self, image_id: str, color_mapping: Dict[str, str]) -> RecolorResponse:
    metadata = self.storage.load_metadata(image_id)
    ...
    public_url = self._save_processed_variant(image_id=image_id, image=recolored)
    self._track_processed_result(metadata, public_url)
    self.storage.save_metadata(metadata)
    return RecolorResponse(...)

def _track_processed_result(self, metadata: ImageMetadata, public_url: str) -> None:
    metadata.processed_images.append(public_url)
    metadata.latest_processed_image = public_url

def save_metadata(self, metadata: ImageMetadata) -> None:
    metadata_path = settings.metadata_dir / f"{metadata.image_id}.json"
    metadata_path.write_text(metadata.model_dump_json(indent=2), encoding="utf-8")
```

**Mô tả code / Code explanation:**
- **VI:** Sau khi tạo ảnh processed mới, hàm service cập nhật metadata trong bộ nhớ: thêm URL vào `processed_images` và cập nhật `latest_processed_image`.
- **VI:** Bước cuối cùng là gọi `save_metadata` để ghi toàn bộ trạng thái ra file JSON theo `image_id`, giúp dữ liệu không mất khi request kết thúc.
- **EN:** The persistence flow updates processing history in metadata and writes it to per-image JSON for durable state tracking.

---

## 4. Kết luận / Conclusion

**VI:** Image Recolor Tool là một ví dụ đầy đủ của mô hình ứng dụng xử lý ảnh hiện đại: giao diện web đơn giản, backend rõ ràng, pipeline xử lý mạnh và dữ liệu được lưu cục bộ. Hệ thống phù hợp để demo kỹ thuật, học tập và mở rộng thành sản phẩm thực tế.

**EN:** Image Recolor Tool is a complete example of a modern image-processing application: a simple web interface, a clean backend, a strong processing pipeline, and local data persistence. It is suitable for demos, learning, and future product development.