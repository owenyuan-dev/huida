"""微信公众平台（微信小程序客服 & 微信公众号客服）消息推送验签、解析、主动回复与无缝转人工适配器。"""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any

import httpx


def verify_wechat_mp_signature(token: str, timestamp: str, nonce: str, signature: str) -> bool:
    """校验微信小程序/公众号消息推送 SHA1 签名。"""
    if not token:
        return False
    raw = "".join(sorted([token, timestamp, nonce]))
    expected = hashlib.sha1(raw.encode("utf-8")).hexdigest()
    return hmac.compare_digest(expected, (signature or "").strip())


@dataclass
class WechatMpMessage:
    msg_type: str
    from_user: str
    to_user: str
    content: str = ""
    msg_id: str = ""
    raw_format: str = "xml"


def parse_wechat_mp_message(raw_body: bytes) -> WechatMpMessage:
    """兼容微信小程序 JSON 格式与公众号/小程序 XML 格式的消息推送。"""
    text = raw_body.decode("utf-8", errors="ignore").strip()
    if text.startswith("{"):
        data = json.loads(text)
        return WechatMpMessage(
            msg_type=str(data.get("MsgType") or "").strip(),
            from_user=str(data.get("FromUserName") or "").strip(),
            to_user=str(data.get("ToUserName") or "").strip(),
            content=str(data.get("Content") or "").strip(),
            msg_id=str(data.get("MsgId") or "").strip(),
            raw_format="json",
        )

    upper = text.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise ValueError("拒绝包含 DTD 或实体声明的不安全 XML")
    root = ET.fromstring(text)

    def _get(tag: str) -> str:
        el = root.find(tag)
        return (el.text or "").strip() if el is not None else ""

    return WechatMpMessage(
        msg_type=_get("MsgType"),
        from_user=_get("FromUserName"),
        to_user=_get("ToUserName"),
        content=_get("Content"),
        msg_id=_get("MsgId"),
        raw_format="xml",
    )


def _escape_cdata(val: str) -> str:
    return (val or "").replace("]]>", "]]]]><![CDATA[>")


def build_wechat_transfer_customer_service_xml(to_user: str, from_user: str) -> str:
    """构造微信官方无缝转接网页版/移动端人工客服的被动回复 XML。"""
    ts = int(time.time())
    return (
        "<xml>"
        f"<ToUserName><![CDATA[{_escape_cdata(to_user)}]]></ToUserName>"
        f"<FromUserName><![CDATA[{_escape_cdata(from_user)}]]></FromUserName>"
        f"<CreateTime>{ts}</CreateTime>"
        "<MsgType><![CDATA[transfer_customer_service]]></MsgType>"
        "</xml>"
    )


def build_wechat_text_reply_xml(to_user: str, from_user: str, content: str) -> str:
    """构造微信公众号/小程序被动文本回复 XML。"""
    ts = int(time.time())
    return (
        "<xml>"
        f"<ToUserName><![CDATA[{_escape_cdata(to_user)}]]></ToUserName>"
        f"<FromUserName><![CDATA[{_escape_cdata(from_user)}]]></FromUserName>"
        f"<CreateTime>{ts}</CreateTime>"
        "<MsgType><![CDATA[text]]></MsgType>"
        f"<Content><![CDATA[{_escape_cdata(content)}]]></Content>"
        "</xml>"
    )


class WechatMpClient:
    """微信小程序 / 公众号客服消息发送客户端（/cgi-bin/message/custom/send）。"""

    BASE_URL = "https://api.weixin.qq.com/cgi-bin"

    def __init__(self, app_id: str, app_secret: str) -> None:
        self.app_id = app_id
        self.app_secret = app_secret
        self._access_token = ""
        self._expires_at = 0.0
        self._token_lock = threading.Lock()
        self._http = httpx.Client(timeout=15.0)

    @property
    def is_configured(self) -> bool:
        return bool(self.app_id and self.app_secret)

    def get_access_token(self) -> str:
        now = time.time()
        if self._access_token and now < self._expires_at - 120:
            return self._access_token
        with self._token_lock:
            now = time.time()
            if self._access_token and now < self._expires_at - 120:
                return self._access_token
            if not self.is_configured:
                raise RuntimeError("尚未配置 WECHAT_MP_APP_ID 与 WECHAT_MP_APP_SECRET")
            resp = self._http.get(
                f"{self.BASE_URL}/token",
                params={
                    "grant_type": "client_credential",
                    "appid": self.app_id,
                    "secret": self.app_secret,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            if "access_token" not in data:
                raise RuntimeError(f"获取微信 access_token 失败: {data}")
            self._access_token = str(data["access_token"])
            self._expires_at = now + int(data.get("expires_in", 7200))
            return self._access_token

    def send_custom_text(self, to_user: str, content: str) -> dict[str, Any]:
        """主动向微信小程序/公众号用户发送客服文本消息。"""
        token = self.get_access_token()
        resp = self._http.post(
            f"{self.BASE_URL}/message/custom/send",
            params={"access_token": token},
            json={
                "touser": to_user,
                "msgtype": "text",
                "text": {"content": content},
            },
        )
        resp.raise_for_status()
        return resp.json()
