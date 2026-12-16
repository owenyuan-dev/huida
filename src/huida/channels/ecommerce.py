"""电商客服对接层（抖店飞鸽 / 淘宝千牛 / 京东咚咚 / 拼多多 / 有赞 / Shopify）。

提供两种行业落地模式：
1. 全自动机器人 Webhook：适合标准售前/售后规则问答，命中高风险词或知识库拒答时自动返回 handoff_to_human；
2. 坐席 Copilot 推荐回复：嵌在客服工作台右侧，根据买家消息 + 商品/订单摘要生成可一键采纳的话术与内部政策依据，
   完全合规且无第三方平台自动化外挂风控风险。
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Any, Literal

from pydantic import BaseModel, Field

from huida.channels.base import ChannelMessage, CustomerServiceOrchestrator

EcommercePlatform = Literal["taobao", "douyin_shop", "jd", "pdd", "youzan", "shopify", "custom"]


def verify_ecommerce_hmac(secret: str, raw_body: bytes, signature: str) -> bool:
    """校验电商 Webhook 请求头 X-Webhook-Signature (HMAC-SHA256 hex)。"""
    if not secret:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = (signature or "").strip().lower()
    if provided.startswith("sha256="):
        provided = provided[7:]
    return hmac.compare_digest(expected, provided)


class OrderContext(BaseModel):
    product_name: str = Field(default="", max_length=200, description="当前咨询的商品名称")
    sku_spec: str = Field(default="", max_length=120, description="SKU 规格")
    order_id: str = Field(default="", max_length=64, description="订单编号")
    order_status: str = Field(default="", max_length=64, description="订单状态，如待发货/已签收/售后中")
    logistics_info: str = Field(default="", max_length=200, description="物流摘要")

    def to_summary(self) -> str:
        parts: list[str] = []
        if self.product_name:
            parts.append(f"商品={self.product_name}")
        if self.sku_spec:
            parts.append(f"规格={self.sku_spec}")
        if self.order_id:
            parts.append(f"订单号={self.order_id}")
        if self.order_status:
            parts.append(f"状态={self.order_status}")
        if self.logistics_info:
            parts.append(f"物流={self.logistics_info}")
        return "；".join(parts)


class EcommerceWebhookRequest(BaseModel):
    platform: EcommercePlatform = "custom"
    shop_id: str = Field(default="default_shop", max_length=64)
    buyer_id: str = Field(..., min_length=1, max_length=128)
    session_id: str = Field(default="", max_length=128)
    message: str = Field(..., min_length=1, max_length=2000)
    kb_ids: list[int] | None = None
    order_context: OrderContext | None = None


class EcommerceCopilotRequest(BaseModel):
    platform: EcommercePlatform = "custom"
    agent_id: str = Field(default="agent_01", max_length=64, description="当前接待的客服坐席 ID")
    buyer_message: str = Field(..., min_length=1, max_length=2000, description="买家刚发来的原话")
    kb_ids: list[int] | None = None
    order_context: OrderContext | None = None


def handle_ecommerce_webhook(
    orchestrator: CustomerServiceOrchestrator,
    req: EcommerceWebhookRequest,
    default_kb_ids: list[int] | None = None,
) -> dict[str, Any]:
    """处理电商全自动客服 Webhook 请求。"""
    order_summary = req.order_context.to_summary() if req.order_context else ""
    reply = orchestrator.handle_message(
        ChannelMessage(
            channel="ecommerce",
            external_user_id=f"{req.platform}:{req.shop_id}:{req.buyer_id}",
            session_id=req.session_id,
            content=req.message,
            kb_ids=req.kb_ids or default_kb_ids,
            order_context=order_summary,
        ),
        max_plain_len=420,
        append_source=False,  # 面向电商买家的自动回复保持口语化，不暴露内部文件名
    )
    return {
        "platform": req.platform,
        "shop_id": req.shop_id,
        "buyer_id": req.buyer_id,
        "action": "handoff_to_human" if reply.need_handoff else "auto_reply",
        "reply_text": reply.plain_text,
        "need_handoff": reply.need_handoff,
        "handoff_reason": reply.handoff_reason,
        "confidence": reply.top_score,
        "citations": reply.citations,
        "latency_ms": reply.latency_ms,
    }


def handle_ecommerce_copilot(
    orchestrator: CustomerServiceOrchestrator,
    req: EcommerceCopilotRequest,
    default_kb_ids: list[int] | None = None,
) -> dict[str, Any]:
    """处理电商客服坐席 Copilot 推荐回复请求。"""
    order_summary = req.order_context.to_summary() if req.order_context else ""
    reply = orchestrator.handle_message(
        ChannelMessage(
            channel="ecommerce",
            external_user_id=f"copilot:{req.platform}:{req.agent_id}",
            content=req.buyer_message,
            kb_ids=req.kb_ids or default_kb_ids,
            order_context=order_summary,
        ),
        max_plain_len=500,
        append_source=False,
    )
    risk_warning = ""
    if reply.need_handoff:
        risk_warning = f"建议人工核实后再回复（触发原因：{reply.handoff_reason or '知识库未命中'}）"

    return {
        "platform": req.platform,
        "agent_id": req.agent_id,
        "suggested_reply": reply.plain_text,
        "raw_markdown_answer": reply.answer,
        "need_manual_review": reply.need_handoff,
        "risk_warning": risk_warning,
        "confidence": reply.top_score,
        "citations": reply.citations,
        "latency_ms": reply.latency_ms,
    }
