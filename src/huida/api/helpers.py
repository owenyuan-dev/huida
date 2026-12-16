"""路由共享安全与上传工具。"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import HTTPException, UploadFile

from huida.api.middleware import is_trusted_internal_request, require_admin_key, require_widget_key
from huida.config import Settings, get_settings


def verify_admin_key(
    x_admin_key: str | None,
    authorization: str | None = None,
    settings: Settings | None = None,
) -> None:
    require_admin_key(
        x_admin_key=x_admin_key,
        authorization=authorization,
        settings=settings or get_settings(),
    )


def verify_widget_key(
    x_widget_key: str | None,
    x_admin_key: str | None = None,
    settings: Settings | None = None,
) -> None:
    require_widget_key(
        x_widget_key=x_widget_key,
        x_admin_key=x_admin_key,
        settings=settings or get_settings(),
    )


def verify_admin_or_internal(
    x_admin_key: str | None = None,
    authorization: str | None = None,
    x_internal_token: str | None = None,
    settings: Settings | None = None,
) -> None:
    settings = settings or get_settings()
    if is_trusted_internal_request(x_internal_token, settings):
        return
    verify_admin_key(x_admin_key, authorization, settings)


def sanitize_filename(raw_name: str) -> str:
    leaf = raw_name.replace("\\", "/").split("/")[-1]
    cleaned = re.sub(r"[\x00-\x1f<>:\"|?*]", "_", leaf).strip(" .")
    return cleaned or "document"


async def read_upload_bounded(file: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"文件体积超过限制（最大允许 {max_bytes // (1024 * 1024)} MB）",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def safe_unlink_upload(storage_path: str, settings: Settings | None = None) -> None:
    if not storage_path:
        return
    try:
        upload_root = Path((settings or get_settings()).upload_dir).resolve()
        target = Path(storage_path).resolve()
        if target.is_relative_to(upload_root) and target.is_file():
            target.unlink(missing_ok=True)
    except Exception:
        pass
