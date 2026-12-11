"""Secure image upload handling: size limit, magic-byte sniffing, server-generated file names."""
from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import settings
from app.core.errors import BadRequest

_SIGNATURES: list[tuple[bytes, str]] = [
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
]


def sniff_image_extension(head: bytes) -> str | None:
    for magic, ext in _SIGNATURES:
        if head.startswith(magic):
            return ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    return None


def save_image(tenant_id: uuid.UUID, content: bytes) -> str:
    """Validate and store an uploaded image; returns its public URL path. The original filename is never used."""
    if not content:
        raise BadRequest("Empty file", code="empty_upload")
    if len(content) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise BadRequest(f"File is larger than {settings.MAX_UPLOAD_MB} MB", code="file_too_large")
    ext = sniff_image_extension(content[:16])
    if ext is None:
        raise BadRequest("Only PNG, JPEG, GIF and WebP images are allowed", code="unsupported_file_type")
    folder = Path(settings.UPLOAD_DIR) / str(tenant_id)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    (folder / name).write_bytes(content)
    return f"/uploads/{tenant_id}/{name}"
