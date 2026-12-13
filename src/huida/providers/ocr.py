"""视觉文档解析（OCR）客户端：支持阿里云百炼 qwen-vl-ocr 与智谱多模态兜底。"""

from __future__ import annotations

import base64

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


class OCRProvider:
    """将渲染后的单页文档图像转为高保真结构化 Markdown。"""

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
