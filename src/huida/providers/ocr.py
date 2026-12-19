"""视觉文档解析（OCR）扩展点：云端多模态默认实现 + 可选离线 Docling 适配器。"""

from __future__ import annotations

import base64
import importlib.util
import tempfile
from pathlib import Path
from typing import Protocol, runtime_checkable

from openai import OpenAI

from huida.config import ProviderName, Settings
from huida.providers.retry import retry_on_transient

OCR_PROMPT = (
    "请将这张文档页面完整、忠实地解析为结构化 Markdown："
    "1) 保持标题层级（# / ## / ###）与阅读顺序；"
    "2) 表格必须转换为标准 Markdown 表格，保留合并单元格语义与全部数值；"
    "3) 忽略无意义的页眉、页脚与页码；"
    "4) 仅输出解析后的 Markdown 正文，不要附加解释性前后缀。"
)


@runtime_checkable
class PageOCREngine(Protocol):
    """离线/在线 OCR 统一扩展契约：输入单页图片，输出结构化 Markdown。"""

    name: str

    def parse_page_image(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        """解析单页文档图片；实现必须同步返回 Markdown 文本。"""
        ...


class OCRProvider:
    """默认云端多模态实现（百炼 qwen-vl-ocr / 火山 / 智谱 / 本地 OpenAI 兼容视觉模型）。"""

    name = "cloud_multimodal"

    def __init__(self, settings: Settings, provider: ProviderName | None = None) -> None:
        self.settings = settings
        api_key, base_url, model = settings.get_ocr_config(provider)
        self.model = model
        self._client = OpenAI(api_key=api_key or "missing-key", base_url=base_url, timeout=120.0)

    def parse_page_image(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        data_uri = f"data:{mime_type};base64,{b64}"

        resp = retry_on_transient(
            lambda: self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": data_uri}},
                            {"type": "text", "text": OCR_PROMPT},
                        ],
                    }
                ],
                temperature=0.0,
            ),
            op_name="ocr_parse",
        )
        return (resp.choices[0].message.content or "").strip()


class DoclingPageOCR:
    """离线 Docling 适配器（契约占位 + 真实调用）。

    采用图片 -> 临时 PDF -> Docling DocumentConverter -> Markdown 的路径。
    Docling 未安装时立即给出明确错误，避免静默降级。
    """

    name = "docling"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.available = importlib.util.find_spec("docling") is not None

    def parse_page_image(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        if not self.available:
            raise RuntimeError(
                "Docling 未安装：离线 OCR 需在独立 Sidecar 中安装 docling 并预下载布局模型"
            )
        if mime_type.split("/")[-1].lower() not in {"png", "jpeg", "jpg"}:
            raise ValueError(f"DoclingPageOCR 仅支持 PNG/JPEG 页面图片，收到 {mime_type}")

        import fitz  # PyMuPDF 已在主依赖中
        from docling.document_converter import DocumentConverter

        with tempfile.TemporaryDirectory(prefix="huida-docling-") as tmpdir:
            pdf_path = Path(tmpdir) / "page.pdf"
            image_doc = fitz.open(stream=image_bytes, filetype=mime_type.split("/")[-1].lower())
            pdf_bytes = image_doc.convert_to_pdf()
            image_doc.close()
            pdf_path.write_bytes(pdf_bytes)
            result = DocumentConverter().convert(str(pdf_path))
            return result.document.export_to_markdown().strip()


def build_ocr_provider(settings: Settings) -> PageOCREngine:
    """按配置构建 OCR 引擎；cloud 为默认，docling 显式开启离线适配器。"""
    if settings.ocr_engine == "docling":
        return DoclingPageOCR(settings)
    return OCRProvider(settings)
