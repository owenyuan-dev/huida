"""闭环持续学习与知识优化引擎：高频问题聚类、知识缺口识别、数据结构诊断与一键 FAQ 回流入库。"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from huida.config import Settings
from huida.db.repository import DatabaseRepository
from huida.providers.embedding import EmbeddingProvider
from huida.providers.llm import LLMProvider
from huida.retrieval.engine import RetrievalEngine

FAQ_DOC_FILENAME = "《智能问答纠偏与高频FAQ库》"
CONTEXT_PREFIX_RE = re.compile(r"^\[[^\]]+\]\s*(?:当前问题:)?\s*")
PUNCT_RE = re.compile(r"[\s？?。！!，,；;：:、\"'“”‘’（）()]+")


def normalize_question(question: str) -> str:
    """剥离全渠道上下文前缀与标点空格，实现高频问题规范化归并。"""
    cleaned = CONTEXT_PREFIX_RE.sub("", (question or "").strip())
    cleaned = PUNCT_RE.sub("", cleaned).lower()
    return cleaned


def analyze_logs_and_corpus(
    logs: list[dict[str, Any]],
    corpus_diag: dict[str, Any],
    *,
    low_score_threshold: float = 0.65,
    top_n: int = 15,
) -> dict[str, Any]:
    """纯函数聚合分析问答审计日志与语料健康度，输出高频统计、知识缺口与优化建议。"""
    total_queries = len(logs)
    up_count = sum(1 for r in logs if int(r.get("feedback") or 0) == 1)
    down_count = sum(1 for r in logs if int(r.get("feedback") or 0) == -1)
    refusal_count = sum(1 for r in logs if bool(r.get("is_refused")))
    rated_total = up_count + down_count
    satisfaction_rate = round(up_count / rated_total, 4) if rated_total > 0 else None
    refusal_rate = round(refusal_count / total_queries, 4) if total_queries > 0 else 0.0

    groups: dict[str, dict[str, Any]] = {}
    for row in logs:
        raw_q = str(row.get("question") or "").strip()
        display_q = CONTEXT_PREFIX_RE.sub("", raw_q).strip() or raw_q
        norm = normalize_question(raw_q)
        if not norm:
            continue
        g = groups.setdefault(
            norm,
            {
                "normalized": norm,
                "question": display_q,
                "ask_count": 0,
                "up_count": 0,
                "down_count": 0,
                "refusal_count": 0,
                "scores": [],
                "latencies": [],
                "log_ids": [],
                "kb_ids": set(),
                "sample_answer": "",
                "feedback_notes": [],
                "open_gap_log_ids": [],
                "resolved_count": 0,
                "last_asked_at": "",
            },
        )
        g["ask_count"] += 1
        g["log_ids"].append(int(row["id"]))
        for kb_id in row.get("kb_ids") or []:
            g["kb_ids"].add(int(kb_id))
        fb = int(row.get("feedback") or 0)
        if fb == 1:
            g["up_count"] += 1
        elif fb == -1:
            g["down_count"] += 1
        if row.get("is_refused"):
            g["refusal_count"] += 1
        score = row.get("top_score")
        if score is not None:
            g["scores"].append(float(score))
        if row.get("latency_ms") is not None:
            g["latencies"].append(int(row["latency_ms"]))
        if not g["sample_answer"] and row.get("answer"):
            g["sample_answer"] = str(row["answer"])[:260]
        note = str(row.get("feedback_note") or "").strip()
        if note and note not in g["feedback_notes"]:
            g["feedback_notes"].append(note)

        status = str(row.get("resolved_status") or "open")
        is_gap_row = bool(row.get("is_refused")) or fb == -1 or (score is not None and float(score) < low_score_threshold)
        if status == "open" and is_gap_row:
            g["open_gap_log_ids"].append(int(row["id"]))
        elif status == "faq_added":
            g["resolved_count"] += 1

        created = str(row.get("created_at") or "")
        if created > g["last_asked_at"]:
            g["last_asked_at"] = created

    hot_questions: list[dict[str, Any]] = []
    knowledge_gaps: list[dict[str, Any]] = []
    resolved_gaps = 0

    for g in groups.values():
        avg_score = round(sum(g["scores"]) / len(g["scores"]), 4) if g["scores"] else None
        avg_latency = round(sum(g["latencies"]) / len(g["latencies"])) if g["latencies"] else 0
        hot_questions.append(
            {
                "question": g["question"],
                "ask_count": g["ask_count"],
                "up_count": g["up_count"],
                "down_count": g["down_count"],
                "refusal_count": g["refusal_count"],
                "avg_top_score": avg_score,
                "avg_latency_ms": avg_latency,
                "last_asked_at": g["last_asked_at"],
                "sample_log_id": g["log_ids"][0],
            }
        )
        if g["resolved_count"] > 0 and not g["open_gap_log_ids"]:
            resolved_gaps += 1
        if g["open_gap_log_ids"]:
            reasons: list[str] = []
            if g["down_count"] > 0:
                reasons.append(f"用户点踩 {g['down_count']} 次")
            if g["refusal_count"] > 0:
                reasons.append(f"触发拒答 {g['refusal_count']} 次")
            if avg_score is not None and avg_score < low_score_threshold:
                reasons.append(f"检索均值偏低 ({avg_score:.3f})")
            priority = g["ask_count"] + g["down_count"] * 3 + g["refusal_count"] * 2
            knowledge_gaps.append(
                {
                    "question": g["question"],
                    "ask_count": g["ask_count"],
                    "down_count": g["down_count"],
                    "refusal_count": g["refusal_count"],
                    "avg_top_score": avg_score,
                    "priority": priority,
                    "gap_reason": "；".join(reasons) or "待核查",
                    "sample_answer": g["sample_answer"],
                    "feedback_note": "；".join(g["feedback_notes"]),
                    "log_ids": g["open_gap_log_ids"],
                    "kb_ids": sorted(g["kb_ids"]) or [1],
                }
            )

    hot_questions.sort(key=lambda x: (x["ask_count"], x["down_count"] + x["refusal_count"]), reverse=True)
    knowledge_gaps.sort(key=lambda x: (x["priority"], x["ask_count"]), reverse=True)

    # 语料健康度诊断
    docs = corpus_diag.get("documents") or []
    zero_chunk_docs = [d for d in docs if d.get("status") == "completed" and int(d.get("chunk_count") or 0) == 0]
    no_heading_docs = [
        d for d in docs if int(d.get("chunk_count") or 0) >= 10 and int(d.get("no_heading_chunks") or 0) == int(d.get("chunk_count") or 0)
    ]
    hash_buckets: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
    for d in docs:
        fh = str(d.get("file_hash") or "")
        if fh and fh != "faq_curated":
            hash_buckets[(int(d["kb_id"]), fh)].append(d)
    duplicate_groups = [v for v in hash_buckets.values() if len(v) > 1]
    duplicate_docs = sum(len(v) - 1 for v in duplicate_groups)

    suggestions: list[dict[str, str]] = []
    if knowledge_gaps:
        top_q = knowledge_gaps[0]["question"]
        suggestions.append(
            {
                "severity": "high",
                "category": "知识盲区补全",
                "title": f"发现 {len(knowledge_gaps)} 个待补全高频拒答/差评问题",
                "detail": f"优先度最高的问题为「{top_q[:42]}」（{knowledge_gaps[0]['gap_reason']}）。建议点击右侧「一键补充学习」生成或录入标准 FAQ，直接注入向量与 BM25 索引以消除同类盲区。",
            }
        )
    if zero_chunk_docs:
        names = "、".join(d["filename"] for d in zero_chunk_docs[:3])
        suggestions.append(
            {
                "severity": "high",
                "category": "文档解析修复",
                "title": f"{len(zero_chunk_docs)} 份已入库文档切片数为 0（疑似纯扫描件）",
                "detail": f"涉及文档：{names}。建议使用 `smart_auto` 或 `vision_ocr` 解析引擎重新上传，避免扫描件无法被检索命中。",
            }
        )
    if no_heading_docs:
        names = "、".join(d["filename"] for d in no_heading_docs[:3])
        suggestions.append(
            {
                "severity": "medium",
                "category": "分块结构优化",
                "title": f"{len(no_heading_docs)} 份文档缺少 Markdown 章节层级",
                "detail": f"涉及文档：{names}。建议切换为 `parent_child` 父子块策略并开启中文标题规范化，提升跨章节综合题的 Context Recall。",
            }
        )
    if duplicate_docs > 0:
        suggestions.append(
            {
                "severity": "medium",
                "category": "语料冗余清理",
                "title": f"检测到 {duplicate_docs} 份同库重复文件（SHA-256 相同）",
                "detail": "重复文档会稀释 Top-K 召回槽位并浪费向量计算资源，建议在知识库管理中清理历史重复版本（新上传已默认自动去重）。",
            }
        )

    borderline = [
        r for r in logs if r.get("top_score") is not None and 0.52 <= float(r["top_score"]) <= 0.66 and int(r.get("feedback") or 0) == -1
    ]
    if borderline:
        suggestions.append(
            {
                "severity": "medium",
                "category": "拒答阈值校准",
                "title": f"边缘区间（0.52–0.66）出现 {len(borderline)} 次差评反馈",
                "detail": "建议在检索调试台复核相关样本得分分布，适当微调 `refusal_threshold`（当前默认 0.58）或补充精准术语切分。",
            }
        )
    if not suggestions:
        suggestions.append(
            {
                "severity": "info",
                "category": "运行健康",
                "title": "当前知识库语料结构与问答质量表现良好",
                "detail": "暂未发现零切片扫描件、重复冗余文件或高优先级未解决知识缺口，可持续收集用户 👍/👎 反馈用于增量优化。",
            }
        )

    return {
        "summary": {
            "total_queries": total_queries,
            "up_count": up_count,
            "down_count": down_count,
            "refusal_count": refusal_count,
            "satisfaction_rate": satisfaction_rate,
            "refusal_rate": refusal_rate,
            "open_gaps": len(knowledge_gaps),
            "resolved_gaps": resolved_gaps,
            "duplicate_docs": duplicate_docs,
        },
        "hot_questions": hot_questions[:top_n],
        "knowledge_gaps": knowledge_gaps[:top_n],
        "suggestions": suggestions,
    }


class KnowledgeOptimizer:
    """串联日志分析、AI 辅助起草纠偏答案、一键入库学习与闭环状态更新。"""

    def __init__(
        self,
        settings: Settings,
        repo: DatabaseRepository,
        retrieval_engine: RetrievalEngine,
        embedding_provider: EmbeddingProvider | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.retrieval_engine = retrieval_engine
        self.embedding_provider = embedding_provider or retrieval_engine.embedding_provider
        self.llm_provider = llm_provider or LLMProvider(settings)

    def get_overview(self, limit: int = 500) -> dict[str, Any]:
        logs = self.repo.list_qa_logs(limit=limit)
        diag = self.repo.get_corpus_diagnostics()
        overview = analyze_logs_and_corpus(logs, diag, low_score_threshold=max(0.62, self.settings.refusal_threshold + 0.05))
        try:
            overview["cache_stats"] = self.repo.get_semantic_cache_stats()
        except Exception:
            overview["cache_stats"] = {"entries": 0, "total_hits": 0}
        return overview

    def draft_faq_answer(
        self,
        *,
        question: str,
        kb_ids: list[int] | None = None,
        feedback_note: str = "",
    ) -> dict[str, Any]:
        """基于现有知识库上下文与管理员补充提示，生成一条标准 FAQ 纠偏草稿供人工核验。"""
        trace = self.retrieval_engine.retrieve(
            query=question,
            kb_ids=kb_ids,
            retrieval_mode="hybrid",
            use_rerank=True,
            refusal_threshold=0.0,
        )
        ctx_lines = [
            f"[{idx}] {c.filename} P{c.page_no}: {c.parent_content[:400]}"
            for idx, c in enumerate(trace.final_candidates[:3], start=1)
        ]
        ctx_text = "\n".join(ctx_lines) if ctx_lines else "（当前知识库中暂无直接命中段落）"
        prompt = (
            "你是企业知识库管理员的智能编审助手。请根据用户高频提问、检索参考以及人工纠偏提示，"
            "起草一段简洁、准确、可直接写入《高频FAQ知识库》的标准回答（不超过 250 字）。\n"
            f"【用户问题】：{question}\n"
            f"【管理员/用户反馈备注】：{feedback_note or '无'}\n"
            f"【现有参考片段】：\n{ctx_text}\n\n"
            "若现有片段无法确认关键数值，请保留 `[请管理员核实并补充具体条款/数值]` 占位提示，严禁编造。"
        )
        draft = self.llm_provider.chat(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=800,
        )
        return {"question": question, "draft_answer": draft}

    def learn_faq(
        self,
        *,
        kb_id: int,
        question: str,
        standard_answer: str,
        log_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        """将确认后的标准问答写入目标知识库（1024维向量 + ParadeDB BM25），并闭环标记相关审计日志。"""
        clean_q = question.strip()
        clean_a = standard_answer.strip()
        heading_path = f"闭环学习 FAQ > {clean_q[:40]}"
        content = f"问：{clean_q}\n答：{clean_a}"
        search_text = f"{heading_path}\n{content}"
        embedding = self.embedding_provider.embed_query(search_text)

        inserted = self.repo.append_faq_chunk(
            kb_id=kb_id,
            doc_filename=FAQ_DOC_FILENAME,
            heading_path=heading_path,
            parent_content=content,
            child_content=content,
            search_text=search_text,
            embedding=embedding,
        )
        resolved_count = self.repo.mark_qa_resolved(log_ids or [], status="faq_added")
        return {
            "learned": True,
            "kb_id": kb_id,
            "filename": FAQ_DOC_FILENAME,
            "resolved_logs": resolved_count,
            **inserted,
        }
