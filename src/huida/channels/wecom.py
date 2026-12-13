"""企业微信（自建应用回调 + 微信客服 KF 完整拉取/回复/转人工闭环）适配器。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import struct
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any

import httpx
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def verify_wecom_signature(
    token: str,
    timestamp: str,
    nonce: str,
    msg_encrypt: str,
    expected_signature: str,
) -> bool:
    """校验企业微信回调 SHA1 签名。"""
    parts = sorted([token, timestamp, nonce, msg_encrypt])
    digest = hashlib.sha1("".join(parts).encode("utf-8")).hexdigest()
    return hmac.compare_digest(digest, (expected_signature or "").strip())


def _decode_aes_key(encoding_aes_key: str) -> bytes:
    key = base64.b64decode(encoding_aes_key + "=")
    if len(key) != 32:
        raise ValueError("EncodingAESKey 解码长度必须为 32 字节")
    return key


def _pkcs7_pad(data: bytes, block_size: int = 32) -> bytes:
    pad_len = block_size - (len(data) % block_size)
    return data + bytes([pad_len] * pad_len)


def _pkcs7_unpad(data: bytes, block_size: int = 32) -> bytes:
    if not data:
        raise ValueError("解密数据为空")
    pad_len = data[-1]
    if pad_len < 1 or pad_len > block_size or pad_len > len(data):
        raise ValueError("PKCS7 填充字节无效")
    if any(b != pad_len for b in data[-pad_len:]):
        raise ValueError("PKCS7 填充校验失败")
    return data[:-pad_len]


def decrypt_wecom_message(
    encoding_aes_key: str,
    msg_encrypt: str,
    expected_corp_id: str = "",
) -> str:
    """按企业微信官方规范解密 AES-256-CBC 密文并返回明文字符串。"""
    aes_key = _decode_aes_key(encoding_aes_key)
    iv = aes_key[:16]
    ciphertext = base64.b64decode(msg_encrypt)

    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(iv))
    decryptor = cipher.decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    raw = _pkcs7_unpad(padded, block_size=32)

    if len(raw) < 20:
        raise ValueError("企微解密内容格式不完整")
    msg_len = struct.unpack("!I", raw[16:20])[0]
    plaintext = raw[20 : 20 + msg_len].decode("utf-8")
    corp_id = raw[20 + msg_len :].decode("utf-8")
    if expected_corp_id and corp_id != expected_corp_id:
        raise ValueError(f"企微 CorpID 不匹配: got={corp_id}")
    return plaintext


def encrypt_wecom_message(
    encoding_aes_key: str,
    plaintext: str,
    corp_id: str,
) -> str:
    """按企业微信官方规范加密明文（用于被动回复 XML 或单元测试）。"""
    aes_key = _decode_aes_key(encoding_aes_key)
    iv = aes_key[:16]
    msg_bytes = plaintext.encode("utf-8")
    corp_bytes = corp_id.encode("utf-8")
    payload = os.urandom(16) + struct.pack("!I", len(msg_bytes)) + msg_bytes + corp_bytes
    padded = _pkcs7_pad(payload, block_size=32)

    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(iv))
    encryptor = cipher.encryptor()
    encrypted = encryptor.update(padded) + encryptor.finalize()
    return base64.b64encode(encrypted).decode("ascii")


@dataclass
class WeComIncomingMessage:
    msg_type: str
    from_user: str
    to_user: str
    content: str = ""
    event: str = ""
    open_kfid: str = ""
    kf_token: str = ""
    msg_id: str = ""


@dataclass
class WeComKfTextMessage:
    msgid: str
    open_kfid: str
    external_userid: str
    content: str
    send_time: int = 0


def _parse_xml_safe(xml_text: str) -> ET.Element:
    """解析 XML 并拒绝包含 DOCTYPE/ENTITY 的载荷，防范 XXE 与实体膨胀攻击。"""
    upper = xml_text.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise ValueError("拒绝包含 DTD 或实体声明的不安全 XML")
    return ET.fromstring(xml_text)


def extract_encrypt_from_xml(xml_text: str) -> str:
    """从企业微信回调外层 XML 提取 <Encrypt> 节点。"""
    root = _parse_xml_safe(xml_text)
    node = root.find("Encrypt")
    if node is None or not node.text:
        raise ValueError("XML 中缺少 <Encrypt> 字段")
    return node.text.strip()


def parse_wecom_xml(xml_text: str) -> WeComIncomingMessage:
    """解析解密后的企业微信事件/文本消息 XML。"""
    root = _parse_xml_safe(xml_text)

    def _get(tag: str) -> str:
        el = root.find(tag)
        return (el.text or "").strip() if el is not None else ""

    return WeComIncomingMessage(
        msg_type=_get("MsgType"),
        from_user=_get("FromUserName"),
        to_user=_get("ToUserName"),
        content=_get("Content"),
        event=_get("Event"),
        open_kfid=_get("OpenKfId"),
        kf_token=_get("Token"),
        msg_id=_get("MsgId"),
    )


def extract_kf_text_messages(
    sync_payload: dict[str, Any],
    *,
    max_age_seconds: int = 300,
    now_ts: int | None = None,
) -> list[WeComKfTextMessage]:
    """从 /cgi-bin/kf/sync_msg 响应中筛选外部微信客户发来的最新文本消息（origin == 3）。"""
    current_ts = int(now_ts if now_ts is not None else time.time())
    items: list[WeComKfTextMessage] = []
    for raw in sync_payload.get("msg_list") or []:
        # origin: 3=微信客户发送, 4=系统推送事件, 5=接待人员在企微发送
        if raw.get("origin") != 3:
            continue
        if raw.get("msgtype") != "text":
            continue
        send_time = int(raw.get("send_time") or 0)
        if send_time > 0 and max_age_seconds > 0 and (current_ts - send_time) > max_age_seconds:
            continue
        text_body = (raw.get("text") or {}).get("content", "").strip()
        if not text_body:
            continue
        items.append(
            WeComKfTextMessage(
                msgid=str(raw.get("msgid") or ""),
                open_kfid=str(raw.get("open_kfid") or ""),
                external_userid=str(raw.get("external_userid") or ""),
                content=text_body,
                send_time=send_time,
            )
        )
    return items


class WeComKfCursorStore:
    """内存线程安全游标存储，按 open_kfid 记录微信客服 sync_msg 的 next_cursor。"""

    def __init__(self) -> None:
        self._cursors: dict[str, str] = {}
        self._lock = threading.Lock()

    def get(self, open_kfid: str) -> str:
        with self._lock:
            return self._cursors.get(open_kfid, "")

    def set(self, open_kfid: str, cursor: str) -> None:
        if not open_kfid or not cursor:
            return
        with self._lock:
            self._cursors[open_kfid] = cursor


class WeComClient:
    """企业微信 API 轻量客户端（支持应用消息发送、微信客服 sync_msg 拉取、发送与原生转人工）。"""

    BASE_URL = "https://qyapi.weixin.qq.com/cgi-bin"

    def __init__(self, corp_id: str, secret: str, agent_id: int = 0) -> None:
        self.corp_id = corp_id
        self.secret = secret
        self.agent_id = agent_id
        self._access_token: str = ""
        self._expires_at: float = 0.0
        self._token_lock = threading.Lock()
        self._http = httpx.Client(timeout=15.0)

    @property
    def is_configured(self) -> bool:
        return bool(self.corp_id and self.secret)

    def get_access_token(self) -> str:
        now = time.time()
        if self._access_token and now < self._expires_at - 120:
            return self._access_token
        with self._token_lock:
            now = time.time()
            if self._access_token and now < self._expires_at - 120:
                return self._access_token
            if not self.is_configured:
                raise RuntimeError("尚未配置 WECOM_CORP_ID 与 WECOM_SECRET")
            resp = self._http.get(
                f"{self.BASE_URL}/gettoken",
                params={"corpid": self.corp_id, "corpsecret": self.secret},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("errcode", 0) != 0:
                raise RuntimeError(f"获取企微 access_token 失败: {data}")
            self._access_token = str(data["access_token"])
            self._expires_at = now + int(data.get("expires_in", 7200))
            return self._access_token

    def send_app_text(self, to_user: str, content: str) -> dict[str, Any]:
        """通过企业微信自建应用向内部员工发送文本回复。"""
        token = self.get_access_token()
        payload = {
            "touser": to_user,
            "msgtype": "text",
            "agentid": self.agent_id,
            "text": {"content": content},
        }
        resp = self._http.post(
            f"{self.BASE_URL}/message/send",
            params={"access_token": token},
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()

    def sync_kf_messages(
        self,
        kf_token: str,
        open_kfid: str,
        cursor: str = "",
        limit: int = 100,
    ) -> dict[str, Any]:
        """拉取「微信客服」最新客户消息列表（/cgi-bin/kf/sync_msg）。"""
        access_token = self.get_access_token()
        payload: dict[str, Any] = {
            "token": kf_token,
            "open_kfid": open_kfid,
            "limit": limit,
        }
        if cursor:
            payload["cursor"] = cursor
        resp = self._http.post(
            f"{self.BASE_URL}/kf/sync_msg",
            params={"access_token": access_token},
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()

    def send_kf_text(self, open_kfid: str, external_userid: str, content: str) -> dict[str, Any]:
        """通过「微信客服」向外部微信客户发送文本回复（/cgi-bin/kf/send_msg）。"""
        token = self.get_access_token()
        payload = {
            "touser": external_userid,
            "open_kfid": open_kfid,
            "msgtype": "text",
            "text": {"content": content},
        }
        resp = self._http.post(
            f"{self.BASE_URL}/kf/send_msg",
            params={"access_token": token},
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()

    def transfer_kf_to_servicer(
        self,
        open_kfid: str,
        external_userid: str,
        servicer_userid: str,
    ) -> dict[str, Any]:
        """调用微信客服官方会话状态变更接口（service_state=3），将客户转接给指定人工坐席。"""
        token = self.get_access_token()
        payload = {
            "open_kfid": open_kfid,
            "external_userid": external_userid,
            "service_state": 3,
            "servicer_userid": servicer_userid,
        }
        resp = self._http.post(
            f"{self.BASE_URL}/kf/service_state/trans",
            params={"access_token": token},
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()
