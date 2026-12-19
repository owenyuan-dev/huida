"""系统全局配置与多云模型 Provider 路由管理（支持火山方舟 / 阿里云百炼 / 智谱 / DeepSeek 官方）。"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

ProviderName = Literal["volcengine", "dashscope", "zhipu", "deepseek", "local_openai", "stub"]


class Settings(BaseSettings):
    """基于环境变量的配置中心，支持火山方舟 + 阿里云百炼 + 智谱多云协同与无缝切换。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 运行环境：production 下管理端/内部接口未配置密钥时 Fail-Closed，避免公开部署裸奔
    app_env: Literal["development", "production"] = "development"

    # 数据库配置（AI 引擎主写 AI 域表；业务分析表仅通过 readonly_database_url 只读访问）
    database_url: str = "postgresql://huida:huida_dev_only@127.0.0.1:5433/huida"
    readonly_database_url: str = "postgresql://readonly_analyst:readonly_dev_only@127.0.0.1:5433/huida"
    embedding_dimensions: int = 1024
    sql_statement_timeout_ms: int = 5000
    # 数据库连接池与召回线程池（高并发 retrieval/SSE 的核心吞吐参数）
    db_pool_min_size: int = 2
    db_pool_max_size: int = 20
    retrieval_recall_workers: int = 32

    # 双后端协作配置（Java 业务治理核心 + FastMCP 桥接）
    java_biz_base_url: str = "http://127.0.0.1:8090"
    mcp_server_url: str = "http://127.0.0.1:8020/mcp"
    internal_api_token: str = ""
    refund_hitl_threshold_yuan: float = 200.0

    # 显式 LLM 覆盖：用于 LLM 与 Embedding/Rerank 使用不同厂商或不同 Key 的场景
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""

    # 多云最优默认路由：
    # - 生成层走火山方舟 Agent Plan（deepseek-v4.1-flash，订阅套餐零额外按量费）
    # - 检索三大件（Embedding / Rerank / OCR）走阿里云百炼（免费 100 万额度 + SOTA 精度）
    # - 异源裁判默认走百炼 qwen-plus（与 DeepSeek 跨厂商异源防偏见，速度快；也可切火山 kimi-k3.1-pro）
    llm_provider: ProviderName = "volcengine"
    embedding_provider: ProviderName = "dashscope"
    rerank_provider: ProviderName = "dashscope"
    ocr_provider: ProviderName = "dashscope"
    # 离线 OCR 扩展点：cloud = 云端多模态；docling = 本地 Docling 适配器（需单独安装）
    ocr_engine: Literal["cloud", "docling"] = "cloud"
    judge_provider: ProviderName = "dashscope"

    # 火山方舟 Agent Plan（订阅包月：LLM / 异源裁判 / 多模态 Embedding / 视觉 OCR 均已实测 200 OK）
    ark_api_key: str = ""
    ark_base_url: str = "https://ark.cn-beijing.volces.com/api/plan/v3"
    ark_llm_model: str = "deepseek-v4.1-flash"
    ark_judge_model: str = "kimi-k3.1-pro"
    ark_embedding_model: str = "doubao-embedding-vision-250615"
    ark_ocr_model: str = "doubao-seed-2.1-pro"

    # 阿里云百炼（DashScope · 华北2北京）
    dashscope_api_key: str = ""
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_rerank_url: str = "https://dashscope.aliyuncs.com/compatible-api/v1/reranks"
    dashscope_llm_model: str = "qwen-plus"
    dashscope_embedding_model: str = "text-embedding-v4"
    dashscope_rerank_model: str = "qwen3-rerank"
    dashscope_ocr_model: str = "qwen-vl-ocr"
    dashscope_judge_model: str = "qwen-plus"

    # 智谱 BigModel
    zhipu_api_key: str = ""
    glm_base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    glm_rerank_url: str = "https://open.bigmodel.cn/api/paas/v4/rerank"
    glm_model: str = "glm-5.3-flash"
    glm_vision_model: str = "glm-5.3-flash"
    glm_embedding_model: str = "embedding-3"
    glm_rerank_model: str = "rerank"

    # DeepSeek 官方 API（可选）
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    # 企业内网私有化 OpenAI 兼容推理底座（vLLM / Ollama / LocalAI — 零外网依赖一键切换）
    local_openai_base_url: str = ""
    local_openai_api_key: str = "local-no-key"
    local_openai_llm_model: str = "qwen2.5:14b"
    local_openai_judge_model: str = "qwen2.5:14b"
    local_openai_embedding_model: str = "bge-m3"
    local_openai_rerank_url: str = ""
    local_openai_rerank_model: str = "bge-reranker-v2-m3"
    local_openai_ocr_model: str = "qwen2.5vl:7b"

    # 检索与拒答默认参数（经 qwen3-rerank 在 40 题评测集校准：可答下界 0.652 vs 不可答中位数 0.435）
    retrieval_top_k: int = 20
    rerank_top_n: int = 5
    rrf_k: int = 60
    refusal_threshold: float = 0.58
    max_chunks_per_doc: int = 3

    # 嵌入式客服 / 知识库插件配置（官网 / 管理后台 / App / 小程序）
    widget_title: str = "企业知识库智能客服"
    widget_welcome: str = "您好！我是企业知识库智能助手，可为您精准解答制度、产品手册与技术问题（附原文页码溯源）。"
    widget_api_key: str = ""
    admin_api_key: str = ""
    # 挂件推荐问题：支持 JSON 数组或 `|` 分隔字符串，留空则不展示推荐问题
    widget_suggested_questions: str = ""

    # 公网嵌入式客服：服务端固定公开知识库，忽略前端传入的 kb_ids
    public_widget_kb_ids: str = ""
    public_widget_kb_ids_zh: str = ""
    public_widget_kb_ids_en: str = ""
    trust_proxy_headers: bool = True
    redis_url: str = "redis://127.0.0.1:6379/0"
    public_daily_quota_per_ip: int = 60
    public_daily_quota_global: int = 3000
    contact_hourly_quota_per_ip: int = 5

    # 联系表单 AI 分诊与 Telegram 通知
    contact_notify_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # 安全、上传与语义缓存治理参数
    max_upload_size_mb: int = 100
    semantic_cache_max_entries: int = 2000
    semantic_cache_ttl_days: int = 30
    max_context_chars: int = 12000

    # 全渠道外部客服对接配置（企微/微信客服 · 微信小程序/公众号 · 抖音/抖店飞鸽 · 电商 · 飞书 · 钉钉）
    wecom_corp_id: str = ""
    wecom_agent_id: int = 0
    wecom_secret: str = ""
    wecom_kf_secret: str = ""
    wecom_kf_servicer_userid: str = ""
    wecom_token: str = ""
    wecom_encoding_aes_key: str = ""
    wecom_default_kb_ids: str = "1"

    wechat_mp_app_id: str = ""
    wechat_mp_app_secret: str = ""
    wechat_mp_token: str = ""
    wechat_mp_default_kb_ids: str = "1"

    douyin_client_key: str = ""
    douyin_client_secret: str = ""
    douyin_access_token: str = ""
    douyin_default_kb_ids: str = "1"

    doudian_app_key: str = ""
    doudian_app_secret: str = ""
    doudian_default_kb_ids: str = "1"

    ecommerce_webhook_secret: str = ""
    ecommerce_default_kb_ids: str = "1"

    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_verification_token: str = ""
    feishu_default_kb_ids: str = "1"

    dingtalk_app_secret: str = ""
    dingtalk_default_kb_ids: str = "1"

    # 分块默认参数
    recursive_chunk_size: int = 600
    recursive_chunk_overlap: int = 100
    parent_chunk_size: int = 1200
    child_chunk_size: int = 350
    child_chunk_overlap: int = 60

    # 服务与上传目录
    upload_dir: str = "data/uploads"
    cors_origins: str = "*"

    # Langfuse 可观测（可选；默认指向内网自托管地址，严禁默认外泄到公有云）
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "http://127.0.0.1:3000"

    def _parse_kb_ids(self, raw: str) -> list[int]:
        ids: list[int] = []
        for item in raw.split(","):
            item = item.strip()
            if item.isdigit():
                ids.append(int(item))
        return ids

    def suggested_questions(self) -> list[str]:
        """解析配置驱动的挂件推荐问题，移除任何硬编码演示语料。"""
        raw = (self.widget_suggested_questions or "").strip()
        if not raw:
            return []
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        return [item.strip() for item in raw.replace("\n", "|").split("|") if item.strip()]

    def public_kb_ids(self, language: str | None = None) -> list[int]:
        """按语言优先返回公开知识库；未配置语言分库时回退到合并列表。"""
        if language == "zh":
            zh = self._parse_kb_ids(self.public_widget_kb_ids_zh)
            if zh:
                return zh
        if language == "en":
            en = self._parse_kb_ids(self.public_widget_kb_ids_en)
            if en:
                return en
        return self._parse_kb_ids(self.public_widget_kb_ids)

    def validate_production(self) -> None:
        """生产环境启动门禁：关键密钥缺失或 CORS 过宽时直接拒绝启动。"""
        if self.app_env != "production":
            return
        errors: list[str] = []
        if len(self.admin_api_key.strip()) < 16:
            errors.append("ADMIN_API_KEY 必须至少 16 字符")
        if len(self.widget_api_key.strip()) < 16:
            errors.append("WIDGET_API_KEY 必须至少 16 字符")
        if len(self.internal_api_token.strip()) < 16:
            errors.append("INTERNAL_API_TOKEN 必须至少 16 字符")
        if not self.cors_origins.strip() or "*" in self.cors_origins:
            errors.append("CORS_ORIGINS 必须是明确白名单，禁止使用 *")
        if "huida_dev_only" in self.database_url or "readonly_dev_only" in self.readonly_database_url:
            errors.append("数据库连接仍在使用开发默认密码")
        if self.contact_notify_enabled and not (self.telegram_bot_token and self.telegram_chat_id):
            errors.append("启用联系表单通知时必须配置 TELEGRAM_BOT_TOKEN 与 TELEGRAM_CHAT_ID")
        if errors:
            raise RuntimeError("生产配置校验失败: " + "；".join(errors))

    def resolve_provider(self, preferred: ProviderName, capability: str) -> ProviderName:
        """按已配置的 API Key / 内网地址解析实际可用 Provider，支持云端与内网 vLLM/Ollama 平滑切换。"""
        if preferred == "stub":
            if self.app_env == "production":
                raise RuntimeError("stub provider 禁止在生产环境启用")
            return "stub"
        if preferred == "local_openai" and self.local_openai_base_url.strip():
            if capability == "rerank" and not self.local_openai_rerank_url.strip():
                # 内网未单独部署 Rerank 端点时自动回退可用云端或继续使用 local_openai_base_url
                pass
            return "local_openai"

        key_map: dict[ProviderName, str] = {
            "volcengine": self.ark_api_key,
            "dashscope": self.dashscope_api_key,
            "zhipu": self.zhipu_api_key,
            "deepseek": self.deepseek_api_key,
            "local_openai": self.local_openai_base_url.strip(),
        }
        # 能力约束：火山 Agent Plan 无 Rerank 端点；DeepSeek 官方仅支持文本生成/裁判
        if capability == "rerank" and preferred in {"volcengine", "deepseek"}:
            preferred = "dashscope"
        if capability in {"embedding", "ocr"} and preferred == "deepseek":
            preferred = "dashscope"

        if key_map.get(preferred):
            return preferred

        if capability in {"llm", "judge"}:
            fallback_order: list[ProviderName] = ["local_openai", "volcengine", "dashscope", "deepseek", "zhipu"]
        elif capability == "rerank":
            fallback_order = ["dashscope", "zhipu", "local_openai"]
        else:
            fallback_order = ["local_openai", "dashscope", "volcengine", "zhipu"]
        for candidate in fallback_order:
            if key_map.get(candidate):
                logger.warning(
                    "Capability '%s' configured as '%s' without API key; falling back to '%s'.",
                    capability,
                    preferred,
                    candidate,
                )
                return candidate
        return preferred

    def get_llm_config(self, provider: ProviderName | None = None, *, for_judge: bool = False) -> tuple[str, str, str]:
        """返回 (api_key, base_url, model_name)。"""
        target = provider or (self.judge_provider if for_judge else self.llm_provider)
        p = self.resolve_provider(target, "judge" if for_judge else "llm")
        if p != "stub" and self.llm_api_key.strip() and self.llm_base_url.strip() and self.llm_model.strip():
            return self.llm_api_key.strip(), self.llm_base_url.strip(), self.llm_model.strip()
        if p == "stub":
            return "", "", "stub-llm"
        if p == "local_openai":
            model = self.local_openai_judge_model if for_judge else self.local_openai_llm_model
            return self.local_openai_api_key or "local-no-key", self.local_openai_base_url.rstrip("/"), model
        if p == "volcengine":
            model = self.ark_judge_model if for_judge else self.ark_llm_model
            return self.ark_api_key, self.ark_base_url, model
        if p == "dashscope":
            model = self.dashscope_judge_model if for_judge else self.dashscope_llm_model
            return self.dashscope_api_key, self.dashscope_base_url, model
        if p == "deepseek":
            return self.deepseek_api_key, self.deepseek_base_url, self.deepseek_model
        return self.zhipu_api_key, self.glm_base_url, self.glm_model

    def get_embedding_config(self, provider: ProviderName | None = None) -> tuple[str, str, str]:
        """返回 (api_key, base_url, model_name)。"""
        p = self.resolve_provider(provider or self.embedding_provider, "embedding")
        if p == "stub":
            return "", "", "stub-hash-embedding"
        if p == "local_openai":
            return (
                self.local_openai_api_key or "local-no-key",
                self.local_openai_base_url.rstrip("/"),
                self.local_openai_embedding_model,
            )
        if p == "volcengine":
            return self.ark_api_key, self.ark_base_url, self.ark_embedding_model
        if p == "dashscope":
            return self.dashscope_api_key, self.dashscope_base_url, self.dashscope_embedding_model
        return self.zhipu_api_key, self.glm_base_url, self.glm_embedding_model

    def get_rerank_config(self, provider: ProviderName | None = None) -> tuple[str, str, str, ProviderName]:
        """返回 (api_key, rerank_url, model_name, resolved_provider)。"""
        p = self.resolve_provider(provider or self.rerank_provider, "rerank")
        if p == "stub":
            return "", "", "stub-lexical-rerank", p
        if p == "local_openai":
            url = self.local_openai_rerank_url.strip() or f"{self.local_openai_base_url.rstrip('/')}/rerank"
            return self.local_openai_api_key or "local-no-key", url, self.local_openai_rerank_model, p
        if p == "dashscope":
            return self.dashscope_api_key, self.dashscope_rerank_url, self.dashscope_rerank_model, p
        return self.zhipu_api_key, self.glm_rerank_url, self.glm_rerank_model, p

    def get_ocr_config(self, provider: ProviderName | None = None) -> tuple[str, str, str]:
        """返回 (api_key, base_url, model_name)。"""
        p = self.resolve_provider(provider or self.ocr_provider, "ocr")
        if p == "stub":
            return "", "", "stub-no-ocr"
        if p == "local_openai":
            return (
                self.local_openai_api_key or "local-no-key",
                self.local_openai_base_url.rstrip("/"),
                self.local_openai_ocr_model,
            )
        if p == "volcengine":
            return self.ark_api_key, self.ark_base_url, self.ark_ocr_model
        if p == "dashscope":
            return self.dashscope_api_key, self.dashscope_base_url, self.dashscope_ocr_model
        return self.zhipu_api_key, self.glm_base_url, self.glm_vision_model


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
