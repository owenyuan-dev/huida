"""抖音生态（抖音企业号私信 / 抖音小程序客服 / 抖店飞鸽开放平台）Webhook 验签、解析与回复适配器。"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any

import httpx


def verify_douyin_signature(client_secret: str, raw_body: bytes, signature: str) -> bool:
    """校验抖音开放平台 X-Douyin-Signature: sha1(client_secret + raw_body)。"""
    if not client_secret:
        return False
    payload = client_secret.encode("utf-8") + raw_body
    expected = hashlib.sha1(payload).hexdigest().lower()
    return hmac.compare_digest(expected, (signature or "").strip().lower())


def verify_doudian_signature(app_key: str, app_secret: str, raw_body: bytes, event_sign: str) -> bool:
    """校验抖店开放平台消息推送 Header `event-sign`: md5(app_key + raw_body + app_secret)。"""
    if not app_key or not app_secret:
        return False
    payload = app_key.encode("utf-8") + raw_body + app_secret.encode("utf-8")
    expected = hashlib.md5(payload).hexdigest().lower()
    return hmac.compare_digest(expected, (event_sign or "").strip().lower())


@dataclass
class DouyinEvent:
    event_type: str
    challenge: int | str | None = None
    from_user_id: str = ""
    to_user_id: str = ""
    conversation_id: str = ""
    text: str = ""
    msg_id: str = ""


@dataclass
class DoudianFeigeMessage:
    tag: str
    shop_id: str
    buyer_id: str
    conversation_id: str
    msg_id: str
    text: str
    product_title: str = ""
    order_id: str = ""


def parse_douyin_event(payload: dict[str, Any]) -> DouyinEvent:
    """兼容解析抖音 Webhook 握手事件与企业号私信 / 小程序客服消息事件。"""
    event_type = str(payload.get("event") or payload.get("event_type") or "").strip()
    content = payload.get("content") or {}
    if isinstance(content, str):
        content = {"text": content}

    if event_type == "verify_webhook":
        return DouyinEvent(
            event_type="verify_webhook",
            challenge=content.get("challenge") if isinstance(content, dict) else payload.get("challenge"),
        )

    text = ""
    if isinstance(content, dict):
        text = str(content.get("text") or content.get("content") or "").strip()

    return DouyinEvent(
        event_type=event_type or "im_receive_msg",
        from_user_id=str(payload.get("from_user_id") or content.get("from_user_id") or ""),
        to_user_id=str(payload.get("to_user_id") or content.get("to_user_id") or ""),
        conversation_id=str(content.get("conversation_short_id") or payload.get("conversation_id") or ""),
        text=text,
        msg_id=str(content.get("server_message_id") or payload.get("log_id") or ""),
    )


def parse_doudian_messages(payload: Any) -> list[DoudianFeigeMessage]:
    """解析抖店飞鸽开放平台批量消息推送数组（支持 tag='0' 探活与飞鸽买家消息）。"""
    items = payload if isinstance(payload, list) else [payload]
    parsed: list[DoudianFeigeMessage] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        tag = str(item.get("tag") or "")
        if tag == "0":
            # 抖店开放平台 URL 探活消息
            continue
        raw_data = item.get("data")
        if isinstance(raw_data, str):
            try:
                data = json.loads(raw_data)
            except Exception:
                data = {}
        elif isinstance(raw_data, dict):
            data = raw_data
        else:
            data = item

        text = str(data.get("content") or data.get("text") or data.get("msg_content") or "").strip()
        if not text:
            continue
        parsed.append(
            DoudianFeigeMessage(
                tag=tag or "doudian_im",
                shop_id=str(data.get("shop_id") or item.get("shop_id") or ""),
                buyer_id=str(data.get("buyer_id") or data.get("user_id") or data.get("pigeon_uid") or ""),
                conversation_id=str(data.get("conversation_id") or data.get("talk_id") or ""),
                msg_id=str(item.get("msgId") or data.get("msg_id") or ""),
                text=text,
                product_title=str(data.get("product_title") or data.get("goods_name") or ""),
                order_id=str(data.get("order_id") or ""),
            )
        )
    return parsed


class DouyinClient:
    """抖音开放平台企业号私信/客服回复轻量客户端。"""

    SEND_MSG_URL = "https://open.douyin.com/im/send/msg/"

    def __init__(self, access_token: str = "") -> None:
        self.access_token = access_token
        self._http = httpx.Client(timeout=15.0)

    @property
    def is_configured(self) -> bool:
        return bool(self.access_token)

    def send_text_reply(self, open_id: str, to_user_id: str, text: str) -> dict[str, Any]:
        """主动回复抖音私信/客服文本消息（需已授权 im.direct_message 权限）。"""
        if not self.is_configured:
            raise RuntimeError("尚未配置 DOUYIN_ACCESS_TOKEN")
        resp = self._http.post(
            self.SEND_MSG_URL,
            params={"open_id": open_id},
            headers={
                "access-token": self.access_token,
                "Content-Type": "application/json",
            },
            json={
                "to_user_id": to_user_id,
                "message_type": "text",
                "content": {"text": text},
            },
        )
        resp.raise_for_status()
        return resp.json()
