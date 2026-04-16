from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

ImageSourceVersion = Literal["original", "processed"]
BackgroundRemovalMethod = Literal["rembg", "grabcut", "kmeans"]
BackgroundMode = Literal["transparent", "solid", "blur"]


class RGBColor(BaseModel):
    r: int = Field(ge=0, le=255)
    g: int = Field(ge=0, le=255)
    b: int = Field(ge=0, le=255)


class DominantColor(BaseModel):
    rgb: RGBColor
    hex: str
    percentage: float


class AnalyzeRequest(BaseModel):
    image_id: str
    k: int = Field(ge=2, le=10)


class AnalyzeResponse(BaseModel):
    image_id: str
    k: int
    dominant_colors: List[DominantColor]


class RecolorRequest(BaseModel):
    image_id: str
    color_mapping: Dict[str, str]


class RecolorResponse(BaseModel):
    image_id: str
    processed_image_url: str
    applied_mapping: Dict[str, str]


class SharpenRequest(BaseModel):
    image_id: str
    source_version: ImageSourceVersion
    intensity: float = Field(gt=0, le=5)


class SharpenResponse(BaseModel):
    image_id: str
    processed_image_url: str
    source_version: ImageSourceVersion
    intensity: float


class RemoveBackgroundRequest(BaseModel):
    image_id: str
    source_version: ImageSourceVersion = "original"
    method: BackgroundRemovalMethod = "rembg"
    background_mode: BackgroundMode = "transparent"
    background_color: str = "#FFFFFF"
    blur_strength: int = Field(default=9, ge=1, le=51)


class RemoveBackgroundResponse(BaseModel):
    image_id: str
    processed_url: str
    background_removed: bool
    background_mode: BackgroundMode
    method: BackgroundRemovalMethod
    requested_method: BackgroundRemovalMethod
    fallback_used: bool = False
    model_name: Optional[str] = None
    mask_coverage: float
    mask_url: Optional[str] = None


class UploadResponse(BaseModel):
    image_id: str
    preview_url: str
    original_filename: str


class StoredAnalysis(BaseModel):
    k: int
    colors: List[DominantColor]


class StoredSharpenSettings(BaseModel):
    source_version: ImageSourceVersion
    intensity: float
    processed_image_url: str
    applied_at: datetime


class StoredBackgroundRemovalSettings(BaseModel):
    background_removed: bool
    source_version: ImageSourceVersion
    requested_method: BackgroundRemovalMethod
    method: BackgroundRemovalMethod
    fallback_used: bool = False
    model_name: Optional[str] = None
    mask_coverage: Optional[float] = None
    background_mode: BackgroundMode
    background_color: Optional[str] = None
    blur_strength: Optional[int] = None
    mask_url: Optional[str] = None
    processed_image_url: str
    applied_at: datetime


class ImageMetadata(BaseModel):
    image_id: str
    original_filename: str
    stored_filename: str
    mime_type: str
    preview_url: str
    uploaded_at: datetime
    analysis: Optional[StoredAnalysis] = None
    processed_images: List[str] = Field(default_factory=list)
    latest_processed_image: Optional[str] = None
    background_removed: bool = False
    last_sharpen: Optional[StoredSharpenSettings] = None
    last_background_removal: Optional[StoredBackgroundRemovalSettings] = None


class ImageInfoResponse(BaseModel):
    image_id: str
    original_filename: str
    preview_url: str
    processed_images: List[str]
    latest_processed_image: Optional[str] = None
    background_removed: bool = False
    analysis: Optional[StoredAnalysis] = None
    last_sharpen: Optional[StoredSharpenSettings] = None
    last_background_removal: Optional[StoredBackgroundRemovalSettings] = None
