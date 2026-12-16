"""飞书（Feishu / Lark）与钉钉（DingTalk）企业客服/机器人回调验签、解析与回复适配器。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass
class FeishuEvent:
    is_challenge: bool = False
    challenge: str = ""
    event_type: str = ""
    message_id: str = ""
    chat_id: str = ""
    sender_id: str = ""
    text: str = ""


def parse_feishu_event(payload: dict[str, Any]) -> FeishuEvent:
    """解析飞书事件订阅 2.0 回调（url_verification 与 im.message.receive_v1）。"""
    if payload.get("type") == "url_verification" or "challenge" in payload:
        return FeishuEvent(is_challenge=True, challenge=str(payload.get("challenge") or ""))

    header = payload.get("header") or {}
    event = payload.get("event") or {}
    message = event.get("message") or {}
    sender = (event.get("sender") or {}).get("sender_id") or {}

    raw_content = message.get("content") or ""
    text = ""
    if isinstance(raw_content, str) and raw_content.strip().startswith("{"):
        try:
            text = str(json.loads(raw_content).get("text") or "").strip()
        except Exception:
            text = raw_content.strip()
    elif isinstance(raw_content, dict):
        text = str(raw_content.get("text") or "").strip()
    else:
        text = str(raw_content).strip()

    # 去除飞书群聊 @机器人 占位符（如 @_user_1）
    text = re.sub(r"@_user_\d+\s*", "", text).strip()

    return FeishuEvent(
        is_challenge=False,
        event_type=str(header.get("event_type") or ""),
        message_id=str(message.get("message_id") or header.get("event_id") or ""),
        chat_id=str(message.get("chat_id") or ""),
        sender_id=str(sender.get("open_id") or sender.get("user_id") or ""),
        text=text,
    )


class FeishuClient:
    """飞书自建应用机器人回复客户端。"""

    BASE_URL = "https://open.feishu.cn/open-apis"

    def __init__(self, app_id: str, app_secret: str) -> None:
        self.app_id = app_id
        self.app_secret = app_secret
        self._tenant_token = ""
        self._expires_at = 0.0
        self._token_lock = threading.Lock()
        self._http = httpx.Client(timeout=15.0)

    @property
    def is_configured(self) -> bool:
        return bool(self.app_id and self.app_secret)

    def _get_tenant_token(self) -> str:
        now = time.time()
        if self._tenant_token and now < self._expires_at - 120:
            return self._tenant_token
        with self._token_lock:
            now = time.time()
            if self._tenant_token and now < self._expires_at - 120:
                return self._tenant_token
            resp = self._http.post(
                f"{self.BASE_URL}/auth/v3/tenant_access_token/internal",
                json={"app_id": self.app_id, "app_secret": self.app_secret},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("code", 0) != 0:
                raise RuntimeError(f"获取飞书 tenant_access_token 失败: {data}")
            self._tenant_token = str(data["tenant_access_token"])
            self._expires_at = now + int(data.get("expire", 7200))
            return self._tenant_token

    def reply_text_message(self, message_id: str, text: str) -> dict[str, Any]:
        token = self._get_tenant_token()
        resp = self._http.post(
            f"{self.BASE_URL}/im/v1/messages/{message_id}/reply",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "msg_type": "text",
                "content": json.dumps({"text": text}, ensure_ascii=False),
            },
        )
        resp.raise_for_status()
        return resp.json()


def verify_dingtalk_signature(app_secret: str, timestamp: str, sign: str) -> bool:
    """校验钉钉企业机器人 Outgoing Webhook 签名：Base64(HMAC-SHA256(secret, timestamp + '\\n' + secret))。"""
    if not app_secret:
        return False
    string_to_sign = f"{timestamp}\n{app_secret}".encode()
    digest = hmac.new(app_secret.encode("utf-8"), string_to_sign, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("utf-8")
    return hmac.compare_digest(expected, (sign or "").strip())


def parse_dingtalk_message(payload: dict[str, Any]) -> tuple[str, str, str]:
    """解析钉钉机器人回调消息，返回 (sender_id, msg_id, text)。"""
    sender_id = str(payload.get("senderStaffId") or payload.get("senderId") or "dingtalk_user")
    msg_id = str(payload.get("msgId") or "")
    text = str((payload.get("text") or {}).get("content") or "").strip()
    return sender_id, msg_id, text
