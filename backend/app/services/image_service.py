from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict

import cv2
import numpy as np

from ..models.schemas import (
    AnalyzeResponse,
    BackgroundMode,
    BackgroundRemovalMethod,
    ImageInfoResponse,
    ImageMetadata,
    ImageSourceVersion,
    RecolorResponse,
    RemoveBackgroundResponse,
    SharpenResponse,
    StoredAnalysis,
    StoredBackgroundRemovalSettings,
    StoredSharpenSettings,
    UploadResponse,
)
from ..processing.color_processor import (
    composite_foreground,
    ensure_bgr,
    extract_dominant_colors,
    generate_foreground_mask,
    load_image,
    normalize_blur_strength,
    recolor_image,
    sharpen_image_unsharp_mask,
)
from ..storage.local_storage import LocalImageStorage


class ImageService:
    """Coordinate storage and processing for the API layer."""

    def __init__(self, storage: LocalImageStorage | None = None) -> None:
        self.storage = storage or LocalImageStorage()

    async def upload_image(self, file_bytes: bytes, filename: str, mime_type: str | None) -> UploadResponse:
        metadata = self.storage.save_upload(file_bytes=file_bytes, original_filename=filename, mime_type=mime_type)
        return UploadResponse(
            image_id=metadata.image_id,
            preview_url=metadata.preview_url,
            original_filename=metadata.original_filename,
        )

    def analyze_colors(self, image_id: str, k: int) -> AnalyzeResponse:
        metadata = self.storage.load_metadata(image_id)
        image = load_image(str(self.storage.get_original_image_path(image_id)))
        colors, _ = extract_dominant_colors(image, k=k)

        metadata.analysis = StoredAnalysis(k=k, colors=colors)
        self.storage.save_metadata(metadata)

        return AnalyzeResponse(image_id=image_id, k=k, dominant_colors=colors)

    def recolor_image(self, image_id: str, color_mapping: Dict[str, str]) -> RecolorResponse:
        metadata = self.storage.load_metadata(image_id)
        if metadata.analysis is None:
            raise ValueError("Analyze the image before applying recolor.")

        image = load_image(str(self.storage.get_original_image_path(image_id)))
        source_hex_colors = [color.hex for color in metadata.analysis.colors]
        recolored = recolor_image(image, source_hex_colors=source_hex_colors, color_mapping=color_mapping)

        public_url = self._save_processed_variant(image_id=image_id, image=recolored)
        self._track_processed_result(metadata, public_url)
        self.storage.save_metadata(metadata)

        normalized_mapping = {key.upper(): value.upper() for key, value in color_mapping.items()}
        return RecolorResponse(
            image_id=image_id,
            processed_image_url=public_url,
            applied_mapping=normalized_mapping,
        )

    def sharpen_image(self, image_id: str, source_version: ImageSourceVersion, intensity: float) -> SharpenResponse:
        metadata = self.storage.load_metadata(image_id)
        source_image = load_image(str(self._resolve_source_path(metadata, source_version)))
        sharpened = sharpen_image_unsharp_mask(source_image, intensity=intensity)

        public_url = self._save_processed_variant(image_id=image_id, image=sharpened)
        self._track_processed_result(metadata, public_url)
        metadata.last_sharpen = StoredSharpenSettings(
            source_version=source_version,
            intensity=round(float(intensity), 2),
            processed_image_url=public_url,
            applied_at=datetime.utcnow(),
        )
        self.storage.save_metadata(metadata)

        return SharpenResponse(
            image_id=image_id,
            processed_image_url=public_url,
            source_version=source_version,
            intensity=round(float(intensity), 2),
        )

    def remove_background(
        self,
        image_id: str,
        source_version: ImageSourceVersion,
        method: BackgroundRemovalMethod,
        background_mode: BackgroundMode,
        background_color: str,
        blur_strength: int,
    ) -> RemoveBackgroundResponse:
        metadata = self.storage.load_metadata(image_id)
        source_path = self._resolve_source_path(metadata, source_version)
        source_image = ensure_bgr(load_image(str(source_path), preserve_alpha=True))

        mask_result = generate_foreground_mask(source_image, method=method)
        normalized_blur_strength = normalize_blur_strength(blur_strength)
        output_image = composite_foreground(
            source_image,
            mask_result.mask,
            background_mode=background_mode,
            background_color=background_color,
            blur_strength=normalized_blur_strength,
        )

        processed_url = self._save_processed_variant(image_id=image_id, image=output_image)
        mask_url = self._save_mask_variant(image_id=image_id, mask=mask_result.mask)

        self._track_processed_result(metadata, processed_url)
        metadata.background_removed = True
        metadata.last_background_removal = StoredBackgroundRemovalSettings(
            background_removed=True,
            source_version=source_version,
            requested_method=mask_result.requested_method,
            method=mask_result.method,
            fallback_used=mask_result.fallback_used,
            model_name=mask_result.model_name,
            mask_coverage=round(mask_result.mask_coverage, 4),
            background_mode=background_mode,
            background_color=background_color if background_mode == "solid" else None,
            blur_strength=normalized_blur_strength if background_mode == "blur" else None,
            mask_url=mask_url,
            processed_image_url=processed_url,
            applied_at=datetime.utcnow(),
        )
        self.storage.save_metadata(metadata)

        return RemoveBackgroundResponse(
            image_id=image_id,
            processed_url=processed_url,
            background_removed=True,
            background_mode=background_mode,
            method=mask_result.method,
            requested_method=mask_result.requested_method,
            fallback_used=mask_result.fallback_used,
            model_name=mask_result.model_name,
            mask_coverage=round(mask_result.mask_coverage, 4),
            mask_url=mask_url,
        )

    def get_image_info(self, image_id: str) -> ImageInfoResponse:
        metadata = self.storage.load_metadata(image_id)
        return ImageInfoResponse(
            image_id=metadata.image_id,
            original_filename=metadata.original_filename,
            preview_url=metadata.preview_url,
            processed_images=metadata.processed_images,
            latest_processed_image=metadata.latest_processed_image,
            background_removed=metadata.background_removed,
            analysis=metadata.analysis,
            last_sharpen=metadata.last_sharpen,
            last_background_removal=metadata.last_background_removal,
        )

    def _save_processed_variant(self, image_id: str, image: np.ndarray) -> str:
        success, encoded = cv2.imencode(".png", image)
        if not success:
            raise ValueError("Failed to encode the processed image.")
        return self.storage.save_processed_image(image_id=image_id, image_bytes=encoded.tobytes())

    def _save_mask_variant(self, image_id: str, mask: np.ndarray) -> str:
        success, encoded = cv2.imencode(".png", mask)
        if not success:
            raise ValueError("Failed to encode the segmentation mask.")
        return self.storage.save_mask_image(image_id=image_id, mask_bytes=encoded.tobytes())

    def _track_processed_result(self, metadata: ImageMetadata, public_url: str) -> None:
        metadata.processed_images.append(public_url)
        metadata.latest_processed_image = public_url

    def _resolve_source_path(self, metadata: ImageMetadata, source_version: ImageSourceVersion) -> Path:
        if source_version == "original":
            return self.storage.get_original_image_path(metadata.image_id)
        if source_version == "processed":
            if not metadata.latest_processed_image:
                raise ValueError("No processed image is available yet. Recolor, sharpen, or remove the background first.")
            return self.storage.get_processed_image_path(metadata.latest_processed_image)
        raise ValueError(f"Unsupported source version: {source_version}")
