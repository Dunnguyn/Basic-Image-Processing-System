from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ...models.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ImageInfoResponse,
    RecolorRequest,
    RecolorResponse,
    RemoveBackgroundRequest,
    RemoveBackgroundResponse,
    SharpenRequest,
    SharpenResponse,
    UploadResponse,
)
from ...services.image_service import ImageService
from ...storage.local_storage import LocalImageStorage

router = APIRouter(prefix="/api/images", tags=["images"])
service = ImageService(LocalImageStorage())


@router.post("/upload", response_model=UploadResponse)
async def upload_image(file: UploadFile = File(...)) -> UploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="A file name is required.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    try:
        return await service.upload_image(content, file.filename, file.content_type)
    except Exception as exc:  # pragma: no cover - defensive API boundary
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_image(payload: AnalyzeRequest) -> AnalyzeResponse:
    try:
        return service.analyze_colors(image_id=payload.image_id, k=payload.k)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/recolor", response_model=RecolorResponse)
def recolor_uploaded_image(payload: RecolorRequest) -> RecolorResponse:
    try:
        return service.recolor_image(image_id=payload.image_id, color_mapping=payload.color_mapping)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/sharpen", response_model=SharpenResponse)
def sharpen_uploaded_image(payload: SharpenRequest) -> SharpenResponse:
    try:
        return service.sharpen_image(
            image_id=payload.image_id,
            source_version=payload.source_version,
            intensity=payload.intensity,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/remove-background", response_model=RemoveBackgroundResponse)
def remove_background(payload: RemoveBackgroundRequest) -> RemoveBackgroundResponse:
    try:
        return service.remove_background(
            image_id=payload.image_id,
            source_version=payload.source_version,
            method=payload.method,
            background_mode=payload.background_mode,
            background_color=payload.background_color,
            blur_strength=payload.blur_strength,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{image_id}")
def get_image(image_id: str) -> FileResponse:
    try:
        record = service.storage.load_metadata(image_id)
        path = service.storage.get_original_image_path(image_id)
        return FileResponse(path=path, media_type=record.mime_type, filename=record.original_filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{image_id}/info", response_model=ImageInfoResponse)
def get_image_info(image_id: str) -> ImageInfoResponse:
    try:
        return service.get_image_info(image_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
