"""HU-41 回归：解析中断/超时后一键重试与原始文件缺失保护。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from huida.api.main import create_app
from huida.api.state import state
from huida.config import get_settings


class _FakeRepo:
    def __init__(self, row: dict[str, Any] | None) -> None:
        self.row = row
        self.updated: dict[str, Any] | None = None

    def fail_stale_documents(self, *, stale_minutes: int = 60) -> int:
        _ = stale_minutes
        return 0

    def get_document_for_retry(self, doc_id: int) -> dict[str, Any] | None:
        _ = doc_id
        return self.row

    def update_document_status(self, **kwargs: Any) -> None:
        self.updated = kwargs


class _FakeIngestion:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def process_document(self, **kwargs: Any) -> None:
        self.calls.append(kwargs)


@pytest.fixture()
def admin_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADMIN_API_KEY", "retry-admin-key")
    monkeypatch.setenv("WIDGET_API_KEY", "retry-widget-key")
    get_settings.cache_clear()
    try:
        yield TestClient(create_app())
    finally:
        get_settings.cache_clear()


def test_retry_failed_document_dispatches_background_reindex(
    admin_client: TestClient, tmp_path: Path
) -> None:
    source = tmp_path / "policy.md"
    source.write_text("# 制度\n内容", encoding="utf-8")
    repo = _FakeRepo(
        {
            "id": 9,
            "kb_id": 2,
            "filename": "policy.md",
            "storage_path": str(source),
            "parse_engine": "smart_auto",
            "chunk_strategy": "parent_child",
            "status": "failed",
        }
    )
    ingestion = _FakeIngestion()
    state.repo = repo  # type: ignore[assignment]
    state.ingestion = ingestion  # type: ignore[assignment]

    resp = admin_client.post("/api/v1/documents/9/retry", headers={"X-Admin-Key": "retry-admin-key"})

    assert resp.status_code == 200
    assert resp.json()["retried"] is True
    assert repo.updated == {"doc_id": 9, "status": "processing", "error_message": ""}
    assert ingestion.calls and ingestion.calls[0]["doc_id"] == 9


def test_retry_rejects_completed_document(admin_client: TestClient, tmp_path: Path) -> None:
    source = tmp_path / "done.md"
    source.write_text("done", encoding="utf-8")
    state.repo = _FakeRepo(  # type: ignore[assignment]
        {
            "id": 10,
            "kb_id": 1,
            "filename": "done.md",
            "storage_path": str(source),
            "parse_engine": "smart_auto",
            "chunk_strategy": "parent_child",
            "status": "completed",
        }
    )

    resp = admin_client.post("/api/v1/documents/10/retry", headers={"X-Admin-Key": "retry-admin-key"})

    assert resp.status_code == 409


def test_retry_rejects_missing_original_file(admin_client: TestClient) -> None:
    state.repo = _FakeRepo(  # type: ignore[assignment]
        {
            "id": 11,
            "kb_id": 1,
            "filename": "gone.md",
            "storage_path": "/tmp/definitely-not-exists-huida.md",
            "parse_engine": "smart_auto",
            "chunk_strategy": "parent_child",
            "status": "failed",
        }
    )

    resp = admin_client.post("/api/v1/documents/11/retry", headers={"X-Admin-Key": "retry-admin-key"})

    assert resp.status_code == 400
