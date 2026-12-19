"""HU-44：离线 OCR 扩展契约与 Docling 可选适配器。"""

from __future__ import annotations

import pytest

from huida.config import Settings
from huida.providers.ocr import DoclingPageOCR, OCRProvider, PageOCREngine, build_ocr_provider


def test_cloud_factory_implements_page_ocr_protocol() -> None:
    provider = build_ocr_provider(Settings(ocr_engine="cloud"))
    assert isinstance(provider, PageOCREngine)
    assert isinstance(provider, OCRProvider)
    assert provider.name == "cloud_multimodal"


def test_docling_factory_is_explicit_and_fails_closed_when_missing() -> None:
    provider = build_ocr_provider(Settings(ocr_engine="docling"))
    assert isinstance(provider, DoclingPageOCR)
    assert isinstance(provider, PageOCREngine)
    assert provider.name == "docling"
    if not provider.available:
        with pytest.raises(RuntimeError, match="Docling 未安装"):
            provider.parse_page_image(b"not-an-image", mime_type="image/png")
