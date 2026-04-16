from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable, List, Tuple

import cv2
import numpy as np

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

from sklearn.cluster import KMeans

from ..models.schemas import BackgroundMode, BackgroundRemovalMethod, DominantColor, RGBColor

try:
    from rembg import new_session, remove as rembg_remove
except ImportError:  # pragma: no cover - optional dependency
    new_session = None
    rembg_remove = None


DEFAULT_REMBG_MODEL = "isnet-general-use"


@dataclass(frozen=True)
class ForegroundMaskResult:
    mask: np.ndarray
    requested_method: BackgroundRemovalMethod
    method: BackgroundRemovalMethod
    fallback_used: bool
    mask_coverage: float
    model_name: str | None = None


def load_image(image_path: str, preserve_alpha: bool = False) -> np.ndarray:
    """Read an image from disk in BGR or BGRA format."""
    read_mode = cv2.IMREAD_UNCHANGED if preserve_alpha else cv2.IMREAD_COLOR
    image = cv2.imread(image_path, read_mode)
    if image is None:
        raise ValueError("Unable to read the image from disk.")
    return image


def ensure_bgr(image: np.ndarray) -> np.ndarray:
    """Normalize input images so processing always works in BGR."""
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    return image


def bgr_to_rgb(image_bgr: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)


def rgb_to_bgr(image_rgb: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)


def rgb_array_to_hex(color: Iterable[int]) -> str:
    r, g, b = [int(channel) for channel in color]
    return f"#{r:02X}{g:02X}{b:02X}"


def hex_to_rgb_array(hex_color: str) -> np.ndarray:
    color = hex_color.strip().lstrip("#")
    if len(color) != 6:
        raise ValueError(f"Invalid hex color: {hex_color}")
    return np.array([int(color[index:index + 2], 16) for index in (0, 2, 4)], dtype=np.uint8)


def _resize_for_processing(image: np.ndarray, max_side: int = 480) -> tuple[np.ndarray, float]:
    height, width = image.shape[:2]
    longest_side = max(height, width)
    if longest_side <= max_side:
        return image.copy(), 1.0

    scale = max_side / float(longest_side)
    resized = cv2.resize(image, (int(width * scale), int(height * scale)), interpolation=cv2.INTER_AREA)
    return resized, scale


def extract_dominant_colors(
    image_bgr: np.ndarray,
    k: int,
    max_sample_pixels: int = 50_000,
) -> Tuple[List[DominantColor], np.ndarray]:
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

    sort_indices = np.argsort(percentages)[::-1]
    sorted_centers = centers[sort_indices]
    sorted_percentages = percentages[sort_indices]

    remap = np.empty(k, dtype=np.int32)
    remap[sort_indices] = np.arange(k, dtype=np.int32)
    sorted_labels = remap[labels]

    colors = [
        DominantColor(
            rgb=RGBColor(r=int(center[0]), g=int(center[1]), b=int(center[2])),
            hex=rgb_array_to_hex(center),
            percentage=round(float(percentage) * 100, 2),
        )
        for center, percentage in zip(sorted_centers, sorted_percentages)
    ]

    return colors, sorted_labels


def _assign_pixels_to_centers(pixels: np.ndarray, centers: np.ndarray, chunk_size: int = 200_000) -> np.ndarray:
    labels = np.empty(pixels.shape[0], dtype=np.int32)
    centers_f = centers.astype(np.float32)

    for start in range(0, pixels.shape[0], chunk_size):
        end = min(start + chunk_size, pixels.shape[0])
        chunk = pixels[start:end].astype(np.float32)
        distances = np.sum((chunk[:, None, :] - centers_f[None, :, :]) ** 2, axis=2)
        labels[start:end] = np.argmin(distances, axis=1)

    return labels


def recolor_image(image_bgr: np.ndarray, source_hex_colors: List[str], color_mapping: dict[str, str]) -> np.ndarray:
    normalized_mapping = {key.upper(): value.upper() for key, value in color_mapping.items()}
    image_rgb = bgr_to_rgb(image_bgr)
    pixels = image_rgb.reshape(-1, 3)

    source_centers = np.array([hex_to_rgb_array(color) for color in source_hex_colors], dtype=np.uint8)
    replacement_palette = source_centers.copy()

    for index, source_hex in enumerate(source_hex_colors):
        replacement_hex = normalized_mapping.get(source_hex.upper())
        if replacement_hex:
            replacement_palette[index] = hex_to_rgb_array(replacement_hex)

    labels = _assign_pixels_to_centers(pixels, source_centers)
    recolored_pixels = replacement_palette[labels]
    recolored_image = recolored_pixels.reshape(image_rgb.shape).astype(np.uint8)
    return rgb_to_bgr(recolored_image)


def sharpen_image_unsharp_mask(image_bgr: np.ndarray, intensity: float) -> np.ndarray:
    amount = float(intensity)
    sigma = max(0.6, 0.8 + amount * 0.35)
    blurred = cv2.GaussianBlur(image_bgr, (0, 0), sigmaX=sigma, sigmaY=sigma)
    sharpened = cv2.addWeighted(image_bgr, 1.0 + amount, blurred, -amount, 0)
    return np.clip(sharpened, 0, 255).astype(np.uint8)


def _mode(values: np.ndarray) -> int:
    unique_values, counts = np.unique(values, return_counts=True)
    return int(unique_values[np.argmax(counts)])


def _keep_largest_component(mask: np.ndarray) -> np.ndarray:
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if num_labels <= 1:
        return mask

    largest_label = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    kept = np.where(labels == largest_label, 255, 0).astype(np.uint8)
    return kept


def refine_foreground_mask(mask: np.ndarray) -> np.ndarray:
    """Smooth and clean a binary foreground mask for more stable composites."""
    kernel = np.ones((5, 5), dtype=np.uint8)
    refined = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    refined = cv2.morphologyEx(refined, cv2.MORPH_OPEN, kernel, iterations=1)
    refined = _keep_largest_component(refined)
    refined = cv2.GaussianBlur(refined, (0, 0), sigmaX=2.0, sigmaY=2.0)
    return np.clip(refined, 0, 255).astype(np.uint8)


def _estimate_background_label(label_map: np.ndarray) -> int:
    top = label_map[0, :]
    bottom = label_map[-1, :]
    left = label_map[:, 0]
    right = label_map[:, -1]
    border_labels = np.concatenate((top, bottom, left, right))
    return _mode(border_labels)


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


def is_rembg_available() -> bool:
    return rembg_remove is not None and new_session is not None


@lru_cache(maxsize=2)
def _get_rembg_session(model_name: str) -> object:
    if not is_rembg_available():
        raise RuntimeError("rembg is not installed.")

    try:
        return new_session(model_name)
    except Exception:
        return new_session()


def _decode_binary_image(image_bytes: bytes) -> np.ndarray:
    buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    decoded = cv2.imdecode(buffer, cv2.IMREAD_UNCHANGED)
    if decoded is None:
        raise ValueError("Unable to decode the generated rembg mask.")
    return decoded


def _normalize_mask_image(mask_image: np.ndarray, target_shape: tuple[int, int]) -> np.ndarray:
    if mask_image.ndim == 2:
        alpha = mask_image
    elif mask_image.ndim == 3 and mask_image.shape[2] == 4:
        alpha = mask_image[:, :, 3]
    else:
        alpha = cv2.cvtColor(mask_image, cv2.COLOR_BGR2GRAY)

    if alpha.shape[:2] != target_shape:
        alpha = cv2.resize(alpha, (target_shape[1], target_shape[0]), interpolation=cv2.INTER_LINEAR)

    return np.clip(alpha, 0, 255).astype(np.uint8)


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


def _mask_coverage(mask: np.ndarray) -> float:
    return float(np.count_nonzero(mask)) / float(mask.size)


def _is_mask_acceptable(mask: np.ndarray) -> bool:
    coverage = _mask_coverage(mask)
    return 0.02 <= coverage <= 0.98


def _method_candidates(requested_method: BackgroundRemovalMethod) -> list[BackgroundRemovalMethod]:
    if requested_method == "rembg":
        return ["rembg", "grabcut", "kmeans"]
    if requested_method == "grabcut":
        return ["grabcut", "rembg", "kmeans"]
    return ["kmeans", "grabcut", "rembg"]


def _run_candidate_method(
    image_bgr: np.ndarray,
    candidate_method: BackgroundRemovalMethod,
) -> tuple[np.ndarray, BackgroundRemovalMethod, str | None]:
    if candidate_method == "rembg":
        mask, model_name = _rembg_foreground_mask(image_bgr)
        return mask, "rembg", model_name
    if candidate_method == "grabcut":
        return refine_foreground_mask(_grabcut_foreground_mask(image_bgr)), "grabcut", None
    if candidate_method == "kmeans":
        return refine_foreground_mask(_kmeans_foreground_mask(image_bgr)), "kmeans", None
    raise ValueError(f"Unsupported background removal method: {candidate_method}")


def generate_foreground_mask(
    image_bgr: np.ndarray,
    method: BackgroundRemovalMethod,
) -> ForegroundMaskResult:
    """Generate a foreground mask using AI-first removal with practical fallbacks."""
    last_error: Exception | None = None
    candidate_methods = _method_candidates(method)
    preferred_method = candidate_methods[0]

    for candidate_method in candidate_methods:
        if candidate_method == "rembg" and not is_rembg_available():
            continue

        try:
            mask, actual_method, model_name = _run_candidate_method(image_bgr, candidate_method)
        except (cv2.error, RuntimeError, ValueError) as exc:
            last_error = exc
            continue

        coverage = _mask_coverage(mask)
        if _is_mask_acceptable(mask):
            return ForegroundMaskResult(
                mask=mask,
                requested_method=method,
                method=actual_method,
                fallback_used=actual_method != preferred_method,
                mask_coverage=coverage,
                model_name=model_name,
            )

        last_error = ValueError(f"Generated mask coverage {coverage:.4f} is outside the expected range.")

    if last_error is not None:
        raise ValueError(f"Unable to generate a reliable foreground mask. {last_error}") from last_error
    raise ValueError("Unable to generate a foreground mask with the available methods.")


def normalize_blur_strength(blur_strength: int) -> int:
    strength = max(1, int(blur_strength))
    if strength % 2 == 0:
        strength += 1
    return strength


def create_transparent_foreground(image_bgr: np.ndarray, alpha_mask: np.ndarray) -> np.ndarray:
    """Return a BGRA image with a soft alpha edge for transparent export."""
    alpha = np.clip(alpha_mask, 0, 255).astype(np.uint8)
    return np.dstack((image_bgr, alpha))


def composite_foreground(
    image_bgr: np.ndarray,
    alpha_mask: np.ndarray,
    background_mode: BackgroundMode,
    background_color: str = "#FFFFFF",
    blur_strength: int = 9,
) -> np.ndarray:
    """Composite the extracted foreground over a selected background treatment."""
    alpha = (alpha_mask.astype(np.float32) / 255.0)[..., None]

    if background_mode == "transparent":
        return create_transparent_foreground(image_bgr, alpha_mask)

    if background_mode == "solid":
        background_rgb = hex_to_rgb_array(background_color)
        background_bgr = background_rgb[::-1]
        background = np.full_like(image_bgr, background_bgr, dtype=np.uint8)
    elif background_mode == "blur":
        kernel_size = normalize_blur_strength(blur_strength)
        background = cv2.GaussianBlur(image_bgr, (kernel_size, kernel_size), sigmaX=0, sigmaY=0)
    else:
        raise ValueError(f"Unsupported background mode: {background_mode}")

    composite = image_bgr.astype(np.float32) * alpha + background.astype(np.float32) * (1.0 - alpha)
    return np.clip(composite, 0, 255).astype(np.uint8)


