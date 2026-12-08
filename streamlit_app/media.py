"""Image upload and thumbnail helpers for the Streamlit dashboard."""

from __future__ import annotations

import base64
import io
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = Path(os.environ.get("JEWELLERY_UPLOAD_DIR", BASE_DIR / "uploads"))
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024


def save_upload(uploaded: Any) -> str:
    """Validate an uploaded image and save it under a unique filename."""
    suffix = Path(uploaded.name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported image format. Please use PNG, JPG or WEBP.")

    data = uploaded.getvalue()
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("That image is larger than 8 MB. Please choose a smaller file.")

    try:
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
    except Exception as exc:
        raise ValueError("That file doesn't look like a valid image.") from exc

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}{suffix}"
    (UPLOAD_DIR / filename).write_bytes(data)
    return filename


def thumbnail_uri(
    filename: str | None,
    size: tuple[int, int] = (760, 560),
) -> str | None:
    """Return a resized JPEG data URI for a stored image, if it exists."""
    if not filename:
        return None

    path = UPLOAD_DIR / filename
    if not path.is_file():
        return None

    try:
        with Image.open(path) as image:
            image = image.convert("RGB")
            image.thumbnail(size)
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=82)
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{encoded}"
    except Exception:
        return None
