"""大文档友好解析器：PyMuPDF 基线、全量视觉 OCR、smart_auto 按页路由、Office 直传与跨页表头继承。"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import docx as python_docx
import openpyxl
import pymupdf
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from huida.providers.ocr import PageOCREngine

ParseEngine = Literal["pymupdf", "vision_ocr", "smart_auto"]
ProgressCallback = Callable[[int, int, int], None]  # (processed_pages, total_pages, ocr_pages)


@dataclass
class ParsedPage:
    page_no: int
    markdown: str
    used_ocr: bool = False


# 识别电子 PDF 纯文本中常见的中文章节标题（不含句末标点、长度可控），自动规范化为 Markdown 层级标题
CN_H1_RE = re.compile(r"^(第[一二三四五六七八九十百0-9]+[章节篇部]\s*.{1,36}|[一二三四五六七八九十]+、\s*.{1,36})$")
CN_H2_RE = re.compile(r"^([（(][一二三四五六七八九十0-9]+[)）]\s*.{1,36}|\d+\.\d+\s+(?![\d.\s]+$)\S.{0,36})$")
CN_H3_RE = re.compile(r"^(\d+\.\d+\.\d+\s+(?![\d.\s]+$)\S.{0,36})$")


def normalize_chinese_headings(markdown: str) -> str:
    """将纯文本 PDF 提取出的中文章节编号自动规范为 Markdown #/##/### 标题，释放父子块结构化召回能力。"""
    if not markdown.strip():
        return markdown
    out_lines: list[str] = []
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("|") or line.endswith(("。", "；", "：", "，", ".", ";")):
            out_lines.append(raw_line)
            continue
        # 跳过目录页点线（如 "一、概述 ........ 1"）
        if "...." in line or "……" in line:
            out_lines.append(raw_line)
            continue
        if CN_H1_RE.match(line):
            out_lines.append(f"# {line}")
        elif CN_H3_RE.match(line):
            out_lines.append(f"### {line}")
        elif CN_H2_RE.match(line):
            out_lines.append(f"## {line}")
        else:
            out_lines.append(raw_line)
    return "\n".join(out_lines)


def should_route_page_to_ocr(text: str, image_count: int, drawing_count: int = 0) -> bool:
    """按页智能路由判定：扫描页、极少文字页或含大图/复杂框线低文字页走视觉 OCR，纯文字页免费秒抽。"""
    cleaned_len = len(text.strip())
    if cleaned_len < 40:
        return True
    if image_count > 0 and cleaned_len < 160:
        return True
    # 复杂表格/矢量框线密集但文本碎片化时也路由至 OCR
    if drawing_count > 60 and cleaned_len < 240:
        return True
    return False


def strip_repeated_headers_footers(pages: list[ParsedPage], min_pages: int = 5) -> list[ParsedPage]:
    """跨页高频重复页眉/页脚清洗，减少超大 PDF 目录与页眉噪音干扰检索。"""
    if len(pages) < min_pages:
        return pages

    first_lines: Counter[str] = Counter()
    last_lines: Counter[str] = Counter()
    for p in pages:
        lines = [ln.strip() for ln in p.markdown.splitlines() if ln.strip()]
        if not lines:
            continue
        if len(lines[0]) <= 40:
            first_lines[lines[0]] += 1
        if len(lines[-1]) <= 40:
            last_lines[lines[-1]] += 1

    threshold = max(3, int(len(pages) * 0.4))
    noisy_headers = {line for line, cnt in first_lines.items() if cnt >= threshold}
    noisy_footers = {line for line, cnt in last_lines.items() if cnt >= threshold}
    if not noisy_headers and not noisy_footers:
        return pages

    cleaned_pages: list[ParsedPage] = []
    for p in pages:
        lines = p.markdown.splitlines()
        while lines and lines[0].strip() in noisy_headers:
            lines.pop(0)
        while lines and lines[-1].strip() in noisy_footers:
            lines.pop()
        cleaned_pages.append(ParsedPage(page_no=p.page_no, markdown="\n".join(lines).strip(), used_ocr=p.used_ocr))
    return cleaned_pages


MD_TABLE_SEP_RE = re.compile(r"^\|(?:\s*:?-{2,}:?\s*\|)+\s*$")


def _table_col_count(line: str) -> int:
    s = line.strip()
    if not (s.startswith("|") and s.endswith("|")):
        return 0
    return len(s.strip("|").split("|"))


def inherit_cross_page_table_headers(pages: list[ParsedPage]) -> list[ParsedPage]:
    """跨页表格续表表头继承：若前一页末尾为 Markdown 表格且下一页首行为同列数无表头数据行，自动补齐表头。"""
    if len(pages) < 2:
        return pages

    updated: list[ParsedPage] = [pages[0]]
    last_table_header: tuple[str, str, int] | None = None

    def _extract_trailing_table_header(md: str) -> tuple[str, str, int] | None:
        lines = [ln.strip() for ln in md.splitlines() if ln.strip()]
        if len(lines) < 2:
            return None
        # 只有页尾确实以表格行结束时才视为跨页可能续表
        if not (lines[-1].startswith("|") and lines[-1].endswith("|")):
            return None
        for idx in range(len(lines) - 2, -1, -1):
            if MD_TABLE_SEP_RE.match(lines[idx + 1]) and lines[idx].startswith("|"):
                cols = _table_col_count(lines[idx])
                if cols >= 2:
                    return lines[idx], lines[idx + 1], cols
            elif not lines[idx].startswith("|"):
                break
        return None

    last_table_header = _extract_trailing_table_header(pages[0].markdown)

    for p in pages[1:]:
        md = p.markdown
        lines = [ln.strip() for ln in md.splitlines() if ln.strip()]
        if last_table_header and lines:
            hdr_line, sep_line, expected_cols = last_table_header
            first = lines[0]
            has_sep = len(lines) >= 2 and bool(MD_TABLE_SEP_RE.match(lines[1]))
            if (
                first.startswith("|")
                and first.endswith("|")
                and not has_sep
                and _table_col_count(first) == expected_cols
            ):
                md = f"[续表]\n{hdr_line}\n{sep_line}\n{md}"
        new_page = ParsedPage(page_no=p.page_no, markdown=md, used_ocr=p.used_ocr)
        updated.append(new_page)
        last_table_header = _extract_trailing_table_header(md)

    return updated


def _rows_to_markdown_table(rows: list[list[str]]) -> str:
    cleaned_rows = [[cell.replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip() for cell in r] for r in rows]
    cleaned_rows = [r for r in cleaned_rows if any(c for c in r)]
    if not cleaned_rows:
        return ""
    col_cnt = max(len(r) for r in cleaned_rows)
    padded = [r + [""] * (col_cnt - len(r)) for r in cleaned_rows]
    header = "| " + " | ".join(padded[0]) + " |"
    sep = "| " + " | ".join(["---"] * col_cnt) + " |"
    body = ["| " + " | ".join(r) + " |" for r in padded[1:]]
    return "\n".join([header, sep, *body])


def _parse_docx(file_path: Path, on_progress: ProgressCallback | None = None) -> list[ParsedPage]:
    """解析 Word (.docx)：按文档阅读顺序保留 Heading 1–6 标题与标准 Markdown 表格。"""
    doc = python_docx.Document(str(file_path))
    blocks: list[str] = []
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = para.text.replace("\x00", "").strip()
            if not text:
                continue
            style_name = (para.style.name or "") if para.style else ""
            m_head = re.search(r"(?:Heading|标题)\s*([1-6])", style_name, re.I)
            if m_head:
                level = int(m_head.group(1))
                blocks.append(f"{'#' * level} {text}")
            else:
                blocks.append(text)
        elif isinstance(child, CT_Tbl):
            tbl = Table(child, doc)
            rows = [[cell.text.replace("\x00", "").strip() for cell in row.cells] for row in tbl.rows]
            md_tbl = _rows_to_markdown_table(rows)
            if md_tbl:
                blocks.append(md_tbl)

    # 按约 2200 字符切分为逻辑页，便于页码溯源与长文档分块
    pages: list[ParsedPage] = []
    buf: list[str] = []
    buf_len = 0
    for blk in blocks:
        if buf and buf_len + len(blk) > 2200:
            md_page = normalize_chinese_headings("\n\n".join(buf))
            pages.append(ParsedPage(page_no=len(pages) + 1, markdown=md_page, used_ocr=False))
            buf = []
            buf_len = 0
        buf.append(blk)
        buf_len += len(blk)
    if buf:
        md_page = normalize_chinese_headings("\n\n".join(buf))
        pages.append(ParsedPage(page_no=len(pages) + 1, markdown=md_page, used_ocr=False))
    if not pages:
        pages = [ParsedPage(page_no=1, markdown="", used_ocr=False)]
    if on_progress:
        on_progress(len(pages), len(pages), 0)
    return pages


def _parse_xlsx(file_path: Path, on_progress: ProgressCallback | None = None) -> list[ParsedPage]:
    """解析 Excel (.xlsx)：每个工作表转为独立带标题的 Markdown 表格页。"""
    wb = openpyxl.load_workbook(str(file_path), read_only=True, data_only=True)
    pages: list[ParsedPage] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows: list[list[str]] = []
            for row in ws.iter_rows(values_only=True):
                str_row = ["" if v is None else str(v).replace("\x00", "").strip() for v in row]
                if any(str_row):
                    rows.append(str_row)
            if not rows:
                continue
            md_tbl = _rows_to_markdown_table(rows)
            if md_tbl:
                pages.append(
                    ParsedPage(
                        page_no=len(pages) + 1,
                        markdown=f"# {sheet_name}\n\n{md_tbl}",
                        used_ocr=False,
                    )
                )
    finally:
        wb.close()
    if not pages:
        pages = [ParsedPage(page_no=1, markdown="", used_ocr=False)]
    if on_progress:
        on_progress(len(pages), len(pages), 0)
    return pages


def parse_document(
    file_path: Path,
    parse_engine: ParseEngine = "smart_auto",
    ocr_provider: PageOCREngine | None = None,
    max_pages: int | None = None,
    ocr_workers: int = 4,
    batch_size: int = 8,
    on_progress: ProgressCallback | None = None,
) -> list[ParsedPage]:
    """解析 PDF / DOCX / XLSX / Markdown / 纯文本文件，支持流式分批释放内存与页级进度回调。"""
    suffix = file_path.suffix.lower()
    if suffix in {".md", ".txt"}:
        text = file_path.read_text(encoding="utf-8", errors="ignore").replace("\x00", "").strip()
        if on_progress:
            on_progress(1, 1, 0)
        return [ParsedPage(page_no=1, markdown=text, used_ocr=False)]

    if suffix == ".docx":
        return _parse_docx(file_path, on_progress=on_progress)

    if suffix == ".xlsx":
        return _parse_xlsx(file_path, on_progress=on_progress)

    if suffix != ".pdf":
        raise ValueError(f"Unsupported file format: {suffix}. Only PDF/DOCX/XLSX/MD/TXT are supported.")

    if parse_engine == "pymupdf":
        pages = _parse_pdf_pymupdf(file_path=file_path, max_pages=max_pages, on_progress=on_progress)
        cleaned = inherit_cross_page_table_headers(strip_repeated_headers_footers(pages))
        return [
            ParsedPage(page_no=p.page_no, markdown=normalize_chinese_headings(p.markdown), used_ocr=p.used_ocr)
            for p in cleaned
        ]

    if ocr_provider is None:
        raise ValueError(f"ocr_provider is required when parse_engine='{parse_engine}'.")

    pages = _parse_pdf_streaming_batched(
        file_path=file_path,
        ocr_provider=ocr_provider,
        smart_route=(parse_engine == "smart_auto"),
        max_pages=max_pages,
        ocr_workers=ocr_workers,
        batch_size=batch_size,
        on_progress=on_progress,
    )
    cleaned = inherit_cross_page_table_headers(strip_repeated_headers_footers(pages))
    return [
        ParsedPage(
            page_no=p.page_no,
            markdown=p.markdown if p.used_ocr else normalize_chinese_headings(p.markdown),
            used_ocr=p.used_ocr,
        )
        for p in cleaned
    ]


def _parse_pdf_pymupdf(
    file_path: Path,
    max_pages: int | None = None,
    on_progress: ProgressCallback | None = None,
) -> list[ParsedPage]:
    """E0 基线：PyMuPDF 直接提取 PDF 文本层（对扫描件和复杂表格效果有限，作消融对照组）。"""
    pages: list[ParsedPage] = []
    with pymupdf.open(file_path) as doc:
        total = len(doc) if max_pages is None else min(len(doc), max_pages)
        for idx in range(total):
            text = doc[idx].get_text("text").replace("\x00", "").strip()
            pages.append(ParsedPage(page_no=idx + 1, markdown=text, used_ocr=False))
            if on_progress and ((idx + 1) % 10 == 0 or idx + 1 == total):
                on_progress(idx + 1, total, 0)
    return pages


def _parse_pdf_streaming_batched(
    file_path: Path,
    ocr_provider: PageOCREngine,
    *,
    smart_route: bool,
    max_pages: int | None = None,
    ocr_workers: int = 4,
    batch_size: int = 8,
    on_progress: ProgressCallback | None = None,
) -> list[ParsedPage]:
    """流式分批解析大 PDF：每批仅渲染 batch_size 页并立即释放位图内存，防百页大文档 OOM。"""
    results: list[ParsedPage] = []
    ocr_count = 0

    with pymupdf.open(file_path) as doc:
        total = len(doc) if max_pages is None else min(len(doc), max_pages)
        max_side_px = 2048.0

        for batch_start in range(0, total, max(1, batch_size)):
            batch_end = min(total, batch_start + max(1, batch_size))
            batch_text_pages: list[ParsedPage] = []
            ocr_tasks: list[tuple[int, bytes]] = []

            for idx in range(batch_start, batch_end):
                page = doc[idx]
                page_no = idx + 1
                raw_text = page.get_text("text").replace("\x00", "").strip()
                need_ocr = True
                if smart_route:
                    img_cnt = len(page.get_images(full=False))
                    draw_cnt = len(page.get_drawings())
                    need_ocr = should_route_page_to_ocr(raw_text, img_cnt, draw_cnt)

                if need_ocr:
                    rect = page.rect
                    longest = max(rect.width, rect.height, 1.0)
                    scale = min(2.0, max_side_px / longest)
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
                    ocr_tasks.append((page_no, pix.tobytes("png")))
                    del pix
                else:
                    batch_text_pages.append(ParsedPage(page_no=page_no, markdown=raw_text, used_ocr=False))

            batch_ocr_pages: list[ParsedPage] = []
            if ocr_tasks:
                def _worker(item: tuple[int, bytes]) -> ParsedPage:
                    pno, img_bytes = item
                    md = ocr_provider.parse_page_image(img_bytes, mime_type="image/png").replace("\x00", "")
                    return ParsedPage(page_no=pno, markdown=md, used_ocr=True)

                if ocr_workers <= 1 or len(ocr_tasks) <= 1:
                    batch_ocr_pages = [_worker(item) for item in ocr_tasks]
                else:
                    with ThreadPoolExecutor(max_workers=min(ocr_workers, len(ocr_tasks))) as pool:
                        batch_ocr_pages = list(pool.map(_worker, ocr_tasks))
                ocr_count += len(batch_ocr_pages)
                ocr_tasks.clear()

            batch_merged = sorted(batch_text_pages + batch_ocr_pages, key=lambda p: p.page_no)
            results.extend(batch_merged)

            if on_progress:
                on_progress(batch_end, total, ocr_count)

    results.sort(key=lambda p: p.page_no)
    return results
