# 离线 OCR 可行性与 Docling 接入结论

> 决策日期：2026-12-19
> 关联任务：HU-44
> 结论：**保留 Sidecar 接入方案，不将 Docling 打进主镜像**

## 1. 扩展点契约

`src/huida/providers/ocr.py` 定义统一 `PageOCREngine` 协议：

```python
class PageOCREngine(Protocol):
    name: str
    def parse_page_image(self, image_bytes: bytes, mime_type: str = "image/png") -> str: ...
```

- 默认 `OCRProvider`：云端多模态（百炼 qwen-vl-ocr / 火山 / 智谱 / 本地 OpenAI 兼容视觉模型）。
- 离线 `DoclingPageOCR`：图片 → 临时 PDF → Docling `DocumentConverter` → Markdown。
- 通过 `OCR_ENGINE=cloud|docling` 切换，未安装 Docling 时立即报错，不静默降级。

## 2. Docling 评估

| 维度 | 结论 |
| :--- | :--- |
| 许可证 | MIT，可商用，可离线 |
| 中文能力 | 依赖布局/表格模型；中文扫描件需预下载模型并验证表格结构 |
| 资源占用 | CPU 推理可用但慢；推荐独立 Sidecar，避免主 API 镜像膨胀与 GIL 争用 |
| 安装方式 | `pip install docling` + 预下载模型；模型文件需随内网离线包分发 |
| 输入形态 | 原生支持 PDF；当前适配器用 PyMuPDF 将单页图片封装为 PDF 后调用 |
| 输出 | `document.export_to_markdown()`，可复用现有解析/分块流水线 |

## 3. 建议

1. v2.1 保持 `OCR_ENGINE=cloud` 默认，离线客户通过独立 `docling-serve` / Sidecar 接入。
2. Sidecar 暴露 HTTP `POST /ocr`（图片 → Markdown），主服务只依赖现有 `PageOCREngine` 协议。
3. 上线前用 20–50 页中文扫描件做表格保真度与耗时基线；若表格结构不达标，继续保留视觉大模型为主、Docling 为辅。
4. 不把 Docling 直接加入主依赖：其模型与依赖体积会显著拉高 RAG-Only/Lite 镜像。
