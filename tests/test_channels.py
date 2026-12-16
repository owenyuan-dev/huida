"""全渠道外部客服对接单元测试（企微/微信客服 KF、微信小程序/公众号、抖音/抖店飞鸽、电商、飞书、钉钉、幂等去重与多轮记忆）。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from typing import Any

from huida.channels.base import (
    ChannelMessage,
    CustomerServiceOrchestrator,
    strip_markdown_for_im,
)
from huida.channels.douyin import (
    parse_doudian_messages,
    parse_douyin_event,
    verify_doudian_signature,
    verify_douyin_signature,
)
from huida.channels.ecommerce import (
    EcommerceCopilotRequest,
    EcommerceWebhookRequest,
    OrderContext,
    handle_ecommerce_copilot,
    handle_ecommerce_webhook,
    verify_ecommerce_hmac,
)
from huida.channels.im_platforms import (
    parse_dingtalk_message,
    parse_feishu_event,
    verify_dingtalk_signature,
)
from huida.channels.wechat_mp import (
    build_wechat_text_reply_xml,
    build_wechat_transfer_customer_service_xml,
    parse_wechat_mp_message,
    verify_wechat_mp_signature,
)
from huida.channels.wecom import (
    decrypt_wecom_message,
    encrypt_wecom_message,
    extract_encrypt_from_xml,
    extract_kf_text_messages,
    parse_wecom_xml,
    verify_wecom_signature,
)


class _FakeChatService:
    """可编程桩服务：模拟 RAG 正常命中与触发拒答两种分支。"""

    def __init__(self, *, refused: bool = False) -> None:
        self.refused = refused
        self.last_question = ""
        self.call_count = 0

    def answer(self, *, question: str, **_kwargs: Any) -> dict[str, Any]:
        self.last_question = question
        self.call_count += 1
        if self.refused:
            return {
                "answer": "根据当前知识库检索到的资料，暂无法确认该问题的准确答案。",
                "is_refused": True,
                "refusal_reason": "最高重排相关度 0.31 < 阈值 0.58",
                "top_score": 0.31,
                "citations": [],
                "timings_ms": {"total_ms": 120},
            }
        return {
            "answer": "**七天无理由退货规则**：签收后 `7天内` 保持包装完好可申请退货 [1]。",
            "is_refused": False,
            "refusal_reason": "",
            "top_score": 0.89,
            "citations": [{"ref_index": 1, "filename": "售后政策.pdf", "page_no": 4}],
            "timings_ms": {"total_ms": 230},
        }


def test_wecom_crypto_roundtrip_and_kf_extraction() -> None:
    aes_key = base64.b64encode(b"0123456789abcdef0123456789abcdef").decode("ascii").rstrip("=")
    corp_id = "ww_test_corp_001"
    token = "huida_wecom_token"
    plain_xml = (
        "<xml>"
        "<ToUserName><![CDATA[ww_test_corp_001]]></ToUserName>"
        "<FromUserName><![CDATA[zhangsan]]></FromUserName>"
        "<MsgType><![CDATA[text]]></MsgType>"
        "<Content><![CDATA[差旅报销标准是多少？]]></Content>"
        "<MsgId>99887766</MsgId>"
        "</xml>"
    )

    encrypted = encrypt_wecom_message(aes_key, plain_xml, corp_id)
    timestamp = "1733150000"
    nonce = "abc123"
    sig = hashlib.sha1("".join(sorted([token, timestamp, nonce, encrypted])).encode("utf-8")).hexdigest()

    assert verify_wecom_signature(token, timestamp, nonce, encrypted, sig)
    assert not verify_wecom_signature(token, timestamp, nonce, encrypted, "wrong_sig")

    outer_xml = f"<xml><Encrypt><![CDATA[{encrypted}]]></Encrypt></xml>"
    extracted = extract_encrypt_from_xml(outer_xml)
    decrypted = decrypt_wecom_message(aes_key, extracted, expected_corp_id=corp_id)
    parsed = parse_wecom_xml(decrypted)
    assert parsed.msg_type == "text"
    assert parsed.from_user == "zhangsan"
    assert parsed.content == "差旅报销标准是多少？"

    # 微信客服 sync_msg 过滤：只保留外部客户(origin==3)的新鲜文本消息
    now = int(time.time())
    sync_payload = {
        "next_cursor": "cursor_2",
        "msg_list": [
            {"msgid": "m1", "origin": 5, "msgtype": "text", "send_time": now, "text": {"content": "客服回复"}},
            {"msgid": "m2", "origin": 3, "msgtype": "text", "send_time": now - 900, "text": {"content": "太旧历史消息"}},
            {
                "msgid": "m3",
                "origin": 3,
                "msgtype": "text",
                "open_kfid": "wk_001",
                "external_userid": "wm_cust_1",
                "send_time": now - 10,
                "text": {"content": "这款支持开发票吗？"},
            },
        ],
    }
    kf_msgs = extract_kf_text_messages(sync_payload, max_age_seconds=300, now_ts=now)
    assert len(kf_msgs) == 1
    assert kf_msgs[0].msgid == "m3"
    assert kf_msgs[0].external_userid == "wm_cust_1"


def test_wechat_mp_signature_parsing_and_transfer_xml() -> None:
    token = "wx_mp_token"
    ts, nonce = "1733150001", "n99"
    sig = hashlib.sha1("".join(sorted([token, ts, nonce])).encode("utf-8")).hexdigest()
    assert verify_wechat_mp_signature(token, ts, nonce, sig)
    assert not verify_wechat_mp_signature(token, ts, nonce, "bad")

    json_msg = parse_wechat_mp_message(
        b'{"ToUserName":"gh_1","FromUserName":"openid_1","MsgType":"text","Content":"\xe6\x80\x8e\xe4\xb9\x88\xe9\x80\x80\xe6\xac\xbe","MsgId":"101"}'
    )
    assert json_msg.msg_type == "text"
    assert json_msg.content == "怎么退款"

    transfer_xml = build_wechat_transfer_customer_service_xml("openid_1", "gh_1")
    assert "transfer_customer_service" in transfer_xml
    text_xml = build_wechat_text_reply_xml("openid_1", "gh_1", "支持7天无理由")
    assert "支持7天无理由" in text_xml


def test_douyin_and_doudian_signature_and_parsing() -> None:
    secret = "dy_secret_xyz"
    raw = b'{"event":"verify_webhook","content":{"challenge":123456}}'
    sig = hashlib.sha1(secret.encode("utf-8") + raw).hexdigest()
    assert verify_douyin_signature(secret, raw, sig)
    assert not verify_douyin_signature(secret, raw, "bad_sig")

    challenge_ev = parse_douyin_event({"event": "verify_webhook", "content": {"challenge": 123456}})
    assert challenge_ev.event_type == "verify_webhook"
    assert challenge_ev.challenge == 123456

    # 抖店飞鸽 MD5 验签 + 批量推送解析（自动忽略 tag="0" 探活）
    dd_body = (
        b'[{"tag":"0","data":"{}"},'
        b'{"tag":"100","msgId":"dd_m1","data":"{\\"shop_id\\":\\"s1\\",\\"buyer_id\\":\\"b1\\",\\"content\\":\\"\\u4ec0\\u4e48\\u65f6\\u5019\\u53d1\\u8d27\\uff1f\\",\\"product_title\\":\\"\\u667a\\u80fd\\u624b\\u8868\\"}"}]'
    )
    dd_sign = hashlib.md5(b"appkey1" + dd_body + b"appsec1").hexdigest()
    assert verify_doudian_signature("appkey1", "appsec1", dd_body, dd_sign)
    assert not verify_doudian_signature("appkey1", "appsec1", dd_body, "invalid")

    dd_msgs = parse_doudian_messages(
        [
            {"tag": "0", "data": "{}"},
            {
                "tag": "100",
                "msgId": "dd_m1",
                "data": '{"shop_id":"s1","buyer_id":"b1","content":"什么时候发货？","product_title":"智能手表"}',
            },
        ]
    )
    assert len(dd_msgs) == 1
    assert dd_msgs[0].product_title == "智能手表"


def test_feishu_and_dingtalk_adapters() -> None:
    fs_challenge = parse_feishu_event({"type": "url_verification", "challenge": "fs_ok_123"})
    assert fs_challenge.is_challenge and fs_challenge.challenge == "fs_ok_123"

    fs_msg = parse_feishu_event(
        {
            "header": {"event_type": "im.message.receive_v1"},
            "event": {
                "sender": {"sender_id": {"open_id": "ou_1"}},
                "message": {"message_id": "om_1", "chat_id": "oc_1", "content": '{"text":"@_user_1 报销流程是什么？"}'},
            },
        }
    )
    assert fs_msg.text == "报销流程是什么？"
    assert fs_msg.message_id == "om_1"

    ts = "1733150005000"
    dt_secret = "ding_secret"
    digest = hmac.new(dt_secret.encode("utf-8"), f"{ts}\n{dt_secret}".encode(), hashlib.sha256).digest()
    dt_sign = base64.b64encode(digest).decode("utf-8")
    assert verify_dingtalk_signature(dt_secret, ts, dt_sign)
    assert not verify_dingtalk_signature(dt_secret, ts, "bad_sign")
    sender, mid, content = parse_dingtalk_message({"senderStaffId": "stf_1", "msgId": "dm_1", "text": {"content": "年假几天"}})
    assert (sender, mid, content) == ("stf_1", "dm_1", "年假几天")


def test_ecommerce_dedup_and_multiturn_memory() -> None:
    secret = "ecom_hmac_secret"
    body = b'{"buyer_id":"u1","message":"hello"}'
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    assert verify_ecommerce_hmac(secret, body, f"sha256={sig}")

    hit_chat = _FakeChatService(refused=False)
    orch = CustomerServiceOrchestrator(chat_service=hit_chat)  # type: ignore[arg-type]

    # 1. 第一轮提问 + 幂等去重验证
    r1 = orch.handle_message(
        ChannelMessage(channel="wecom_kf", external_user_id="u1", session_id="s1", msg_id="dup_1", content="耳机能退货吗？")
    )
    r1_dup = orch.handle_message(
        ChannelMessage(channel="wecom_kf", external_user_id="u1", session_id="s1", msg_id="dup_1", content="耳机能退货吗？")
    )
    assert not r1.deduplicated
    assert r1_dup.deduplicated
    assert hit_chat.call_count == 1

    # 2. 第二轮追问自动注入第一轮多轮记忆
    orch.handle_message(
        ChannelMessage(channel="wecom_kf", external_user_id="u1", session_id="s1", msg_id="dup_2", content="那运费谁出？")
    )
    assert "近期对话" in hit_chat.last_question
    assert "耳机能退货吗" in hit_chat.last_question

    # 3. 电商 Webhook 与 Copilot
    res = handle_ecommerce_webhook(
        orch,
        EcommerceWebhookRequest(
            platform="douyin_shop",
            buyer_id="buyer_007",
            message="我刚收货能退吗？",
            order_context=OrderContext(product_name="旗舰耳机", order_status="已签收"),
        ),
    )
    assert res["action"] == "auto_reply"

    refused_orch = CustomerServiceOrchestrator(chat_service=_FakeChatService(refused=True))  # type: ignore[arg-type]
    copilot = handle_ecommerce_copilot(
        refused_orch,
        EcommerceCopilotRequest(platform="taobao", agent_id="kf_09", buyer_message="发票抬头怎么改？"),
    )
    assert copilot["need_manual_review"] is True
    assert "建议人工核实" in copilot["risk_warning"]

    cleaned = strip_markdown_for_im(
        "### 退款说明\n支持 **7天无理由**。",
        citations=[{"filename": "售后政策.pdf", "page_no": 4}],
    )
    assert "《售后政策.pdf》P4" in cleaned


def test_webhook_verifiers_fail_closed_without_secret() -> None:
    """未配置签名密钥时必须拒绝，而不是默认放行（防公网裸奔触发 RAG/LLM）。"""
    assert verify_wechat_mp_signature("", "1", "2", "sig") is False
    assert verify_douyin_signature("", b"{}", "sig") is False
    assert verify_doudian_signature("", "", b"{}", "sig") is False
    assert verify_ecommerce_hmac("", b"{}", "sig") is False
    assert verify_dingtalk_signature("", "1", "sig") is False
