#!/usr/bin/env python3
"""将 ai-template 文档同步到 Huida 公网知识库（中英文分库、按哈希幂等、引用回链 GitHub）。

用法：
  uv run python scripts/sync_docs.py \
    --source ../ai-template \
    --api-base https://kb.owenyuan.dev/rag-api \
    --admin-key "$HUIDA_ADMIN_KEY"

可选：
  --dry-run            只打印计划，不写接口
  --repo-base URL      引用链接前缀（默认 GitHub main 分支）
  --max-bytes N        单文件大小上限（默认 200KB）
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx

ROOT_FILES = {
    "README.md",
    "README.zh-CN.md",
    "QUICKSTART.md",
    "QUICKSTART.zh-CN.md",
    "AI-SETUP.md",
    "AI-SETUP.zh-CN.md",
    "TEAM_USAGE.md",
}
EXCLUDED_DOCS = {
    "PAGES-SETUP.md",
    "MIGRATION-2026.md",
    "ROADMAP-2027Q1.md",
    "GOOD-FIRST-ISSUES.md",
}
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


@dataclass
class DocFile:
    path: Path
    relative: str
    language: str
    content: bytes
    file_hash: str
    source_url: str


def detect_language(name: str, text: str) -> str:
    if name.endswith(".zh-CN.md"):
        return "zh"
    if name.endswith(".en.md"):
        return "en"
    sample = text[:4000]
    if not sample:
        return "en"
    return "zh" if len(CJK_RE.findall(sample)) / max(1, len(sample)) > 0.02 else "en"


def collect_files(source: Path, repo_base: str, max_bytes: int) -> list[DocFile]:
    candidates: list[Path] = []
    for name in ROOT_FILES:
        path = source / name
        if path.is_file():
            candidates.append(path)
    docs_dir = source / "docs"
    if docs_dir.is_dir():
        for path in sorted(docs_dir.glob("*.md")):
            if path.name not in EXCLUDED_DOCS:
                candidates.append(path)

    files: list[DocFile] = []
    for path in candidates:
        if path.stat().st_size > max_bytes:
            print(f"[skip] 超过大小上限: {path}", file=sys.stderr)
            continue
        content = path.read_bytes()
        text = content.decode("utf-8", errors="ignore")
        relative = path.relative_to(source).as_posix()
        files.append(
            DocFile(
                path=path,
                relative=relative,
                language=detect_language(path.name, text),
                content=content,
                file_hash=hashlib.sha256(content).hexdigest(),
                source_url=repo_base.rstrip("/") + "/" + relative,
            )
        )
    return files


class HuidaClient:
    def __init__(self, api_base: str, admin_key: str, dry_run: bool) -> None:
        self.api_base = api_base.rstrip("/")
        self.admin_key = admin_key
        self.dry_run = dry_run
        self.client = httpx.Client(timeout=180.0)

    def close(self) -> None:
        self.client.close()

    @property
    def headers(self) -> dict[str, str]:
        return {"X-Admin-Key": self.admin_key}

    def ensure_kb(self, name: str, description: str) -> int:
        if self.dry_run:
            print(f"[dry-run] 将创建或复用知识库 {name}")
            return -1
        response = self.client.get(f"{self.api_base}/api/v1/kbs")
        response.raise_for_status()
        for item in response.json().get("items", []):
            if item.get("name") == name:
                if item.get("department_code") != "public":
                    raise RuntimeError(
                        f"知识库 {name} 的 department_code 不是 public（当前为 {item.get('department_code')}），"
                        "请删除后重建，否则公网检索会被权限过滤。"
                    )
                return int(item["id"])
        created = self.client.post(
            f"{self.api_base}/api/v1/kbs",
            headers=self.headers,
            json={"name": name, "description": description, "department_code": "public"},
        )
        created.raise_for_status()
        return int(created.json()["item"]["id"])

    def list_documents(self, kb_id: int) -> list[dict]:
        response = self.client.get(
            f"{self.api_base}/api/v1/documents",
            headers=self.headers,
            params={"kb_id": kb_id},
        )
        response.raise_for_status()
        return response.json().get("items", [])

    def delete_document(self, doc_id: int) -> None:
        if self.dry_run:
            print(f"[dry-run] 将删除旧文档 #{doc_id}")
            return
        response = self.client.delete(
            f"{self.api_base}/api/v1/documents/{doc_id}",
            headers=self.headers,
        )
        response.raise_for_status()

    def upload(self, kb_id: int, doc: DocFile) -> None:
        if self.dry_run:
            print(f"[dry-run] 将上传 {doc.relative} -> KB #{kb_id} ({doc.language})")
            return
        response = self.client.post(
            f"{self.api_base}/api/v1/documents/upload",
            headers=self.headers,
            data={
                "kb_id": str(kb_id),
                "parse_engine": "smart_auto",
                "chunk_strategy": "parent_child",
                "security_level": "1",
                "dedup_strategy": "allow",
                "source_url": doc.source_url,
            },
            files={"file": (Path(doc.relative).name, doc.content, "text/markdown")},
        )
        if response.status_code >= 400:
            raise RuntimeError(f"上传失败 {doc.relative}: {response.status_code} {response.text[:300]}")


def sync_language(client: HuidaClient, kb_id: int, docs: list[DocFile]) -> tuple[int, int]:
    existing = {str(item.get("filename")): item for item in client.list_documents(kb_id)}
    uploaded = 0
    skipped = 0
    for doc in docs:
        filename = Path(doc.relative).name
        current = existing.get(filename)
        if (
            current
            and current.get("file_hash") == doc.file_hash
            and (current.get("source_url") or "") == doc.source_url
            and current.get("status") == "completed"
        ):
            skipped += 1
            continue
        if current:
            client.delete_document(int(current["id"]))
        client.upload(kb_id, doc)
        uploaded += 1
    return uploaded, skipped


def main() -> int:
    parser = argparse.ArgumentParser(description="同步 ai-template 文档到 Huida")
    parser.add_argument("--source", default="../ai-template", help="ai-template 仓库路径")
    parser.add_argument("--api-base", default="https://kb.owenyuan.dev/rag-api")
    parser.add_argument("--admin-key", default="")
    parser.add_argument("--repo-base", default="https://github.com/owenyuan-dev/agent-harness/blob/main")
    parser.add_argument("--max-bytes", type=int, default=200_000)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    source = Path(args.source).resolve()
    if not (source / "README.md").is_file():
        print(f"找不到 {source}/README.md", file=sys.stderr)
        return 1
    if not args.dry_run and not args.admin_key:
        print("缺少 --admin-key 或 HUIDA_ADMIN_KEY", file=sys.stderr)
        return 1

    files = collect_files(source, args.repo_base, args.max_bytes)
    zh_docs = [f for f in files if f.language == "zh"]
    en_docs = [f for f in files if f.language == "en"]
    print(f"发现 {len(files)} 个文档：中文 {len(zh_docs)}，英文 {len(en_docs)}")

    if args.dry_run:
        for name, docs in (("docs-zh", zh_docs), ("docs-en", en_docs)):
            print(f"[dry-run] KB {name} 将同步 {len(docs)} 个文档：")
            for doc in docs:
                print(f"  - {doc.relative} -> {doc.source_url}")
        return 0

    client = HuidaClient(args.api_base, args.admin_key, args.dry_run)
    try:
        for name, docs in (("docs-zh", zh_docs), ("docs-en", en_docs)):
            if not docs:
                continue
            kb_id = client.ensure_kb(name, f"官网文档站 {name} 公开知识库")
            uploaded, skipped = sync_language(client, kb_id, docs)
            print(f"KB {name} (#{kb_id}): 上传 {uploaded}，跳过 {skipped}")
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
