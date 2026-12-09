"""Crop a screenshot to the region a vision finding named."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from ai_self_healing.vlm.parse import Region


def crop_bounds(
    width: int,
    height: int,
    region: Region,
    padding: int = 24,
) -> tuple[int, int, int, int]:
    """Return a clamped (left, top, right, bottom) box. Right and bottom are exclusive."""
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive")
    left = max(0, region.x - padding)
    top = max(0, region.y - padding)
    right = min(width, region.x + region.width + padding)
    bottom = min(height, region.y + region.height + padding)
    if right <= left or bottom <= top:
        raise ValueError("Crop region is outside the image")
    return left, top, right, bottom


def crop_image(
    source: Path,
    dest: Path,
    region: Region,
    padding: int = 24,
) -> tuple[int, int, int, int]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        bounds = crop_bounds(image.width, image.height, region, padding)
        cropped = image.crop(bounds)
        cropped.save(dest)
    return bounds
