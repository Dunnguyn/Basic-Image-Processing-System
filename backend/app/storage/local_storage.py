from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from ..core.config import settings
from ..models.schemas import ImageMetadata


class LocalImageStorage:
    """Persist images and metadata on the local filesystem."""

    def __init__(self) -> None:
        settings.ensure_directories()

    def save_upload(self, file_bytes: bytes, original_filename: str, mime_type: str | None) -> ImageMetadata:
        image_id = uuid4().hex
        extension = Path(original_filename).suffix.lower() or ".png"
        stored_filename = f"{image_id}{extension}"
        output_path = settings.upload_dir / stored_filename
        output_path.write_bytes(file_bytes)

        metadata = ImageMetadata(
            image_id=image_id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            mime_type=mime_type or "application/octet-stream",
            preview_url=f"/api/images/{image_id}",
            uploaded_at=datetime.utcnow(),
        )
        self.save_metadata(metadata)
        return metadata

    def save_processed_image(self, image_id: str, image_bytes: bytes, extension: str = ".png") -> str:
        filename = f"{image_id}-{uuid4().hex[:8]}{extension}"
        output_path = settings.processed_dir / filename
        output_path.write_bytes(image_bytes)
        return f"/storage/processed/{filename}"

    def save_mask_image(self, image_id: str, mask_bytes: bytes, extension: str = ".png") -> str:
        filename = f"{image_id}-mask-{uuid4().hex[:8]}{extension}"
        output_path = settings.mask_dir / filename
        output_path.write_bytes(mask_bytes)
        return f"/storage/masks/{filename}"

    def save_metadata(self, metadata: ImageMetadata) -> None:
        metadata_path = settings.metadata_dir / f"{metadata.image_id}.json"
        metadata_path.write_text(metadata.model_dump_json(indent=2), encoding="utf-8")

    def load_metadata(self, image_id: str) -> ImageMetadata:
        metadata_path = settings.metadata_dir / f"{image_id}.json"
        if not metadata_path.exists():
            raise FileNotFoundError(f"Image metadata not found for {image_id}")
        content = metadata_path.read_text(encoding="utf-8")
        return ImageMetadata.model_validate(json.loads(content))

    def get_original_image_path(self, image_id: str) -> Path:
        metadata = self.load_metadata(image_id)
        path = settings.upload_dir / metadata.stored_filename
        if not path.exists():
            raise FileNotFoundError(f"Uploaded image file not found for {image_id}")
        return path

    def get_processed_image_path(self, processed_image_url: str) -> Path:
        filename = Path(processed_image_url).name
        path = settings.processed_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Processed image file not found for {processed_image_url}")
        return path
