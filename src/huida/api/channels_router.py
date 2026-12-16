"""全渠道外部客服 Webhook 与坐席 Copilot 路由（企微/微信客服 · 小程序/公众号 · 抖音/抖店飞鸽 · 电商 · 飞书 · 钉钉）。"""

from __future__ import annotations

import hmac
import json
import logging
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse, Response

from huida.api.middleware import require_widget_key
from huida.channels.base import ChannelMessage, CustomerServiceOrchestrator, parse_kb_ids_csv
from huida.channels.douyin import (
    DouyinClient,
    parse_doudian_messages,
    parse_douyin_event,
    verify_doudian_signature,
    verify_douyin_signature,
)
from huida.channels.ecommerce import (
    EcommerceCopilotRequest,
    EcommerceWebhookRequest,
    handle_ecommerce_copilot,
    handle_ecommerce_webhook,
    verify_ecommerce_hmac,
)
from huida.channels.im_platforms import (
    FeishuClient,
    parse_dingtalk_message,
    parse_feishu_event,
    verify_dingtalk_signature,
)
from huida.channels.wechat_mp import (
    WechatMpClient,
    build_wechat_text_reply_xml,
    build_wechat_transfer_customer_service_xml,
    parse_wechat_mp_message,
    verify_wechat_mp_signature,
)
from huida.channels.wecom import (
    WeComClient,
    WeComKfCursorStore,
    decrypt_wecom_message,
    extract_encrypt_from_xml,
    extract_kf_text_messages,
    parse_wecom_xml,
    verify_wecom_signature,
)
from huida.config import get_settings

logger = logging.getLogger(__name__)


def _require_setting(value: str, name: str) -> None:
    """Webhook 配置缺失时 Fail-Closed，避免未验签的外部消息直接触发 RAG/LLM。"""
    if not (value or "").strip():
        raise HTTPException(status_code=503, detail=f"未配置 {name}，Webhook 已拒绝请求")


def build_channels_router(
    get_orchestrator: Callable[[], CustomerServiceOrchestrator],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/channels", tags=["全渠道客服对接"])
    kf_cursor_store = WeComKfCursorStore()
    wecom_clients: dict[tuple[str, str, int], WeComClient] = {}
    wechat_mp_clients: dict[tuple[str, str], WechatMpClient] = {}
    feishu_clients: dict[tuple[str, str], FeishuClient] = {}
    douyin_clients: dict[str, DouyinClient] = {}

    def _get_wecom_client(corp_id: str, secret: str, agent_id: int) -> WeComClient:
        key = (corp_id, secret, agent_id)
        if key not in wecom_clients:
            wecom_clients[key] = WeComClient(corp_id, secret, agent_id)
        return wecom_clients[key]

    def _get_wechat_mp_client(app_id: str, app_secret: str) -> WechatMpClient:
        key = (app_id, app_secret)
        if key not in wechat_mp_clients:
            wechat_mp_clients[key] = WechatMpClient(app_id, app_secret)
        return wechat_mp_clients[key]

    def _get_feishu_client(app_id: str, app_secret: str) -> FeishuClient:
        key = (app_id, app_secret)
        if key not in feishu_clients:
            feishu_clients[key] = FeishuClient(app_id, app_secret)
        return feishu_clients[key]

    def _get_douyin_client(access_token: str) -> DouyinClient:
        if access_token not in douyin_clients:
            douyin_clients[access_token] = DouyinClient(access_token)
        return douyin_clients[access_token]

    @router.get("/capabilities")
    def channel_capabilities() -> dict[str, Any]:
        """查询当前系统支持与已配置的全渠道客服对接能力。"""
        s = get_settings()
        return {
            "channels": {
                "web_widget": {
                    "enabled": True,
                    "script_url": "/widget/huida-widget.js",
                    "demo_url": "/widget/demo.html",
                    "modes": ["float", "inline"],
                },
                "uniapp_plugin": {
                    "enabled": True,
                    "package_path": "packages/uni_modules/huida-chat",
                    "platforms": ["mp-weixin", "mp-toutiao", "mp-alipay", "h5", "app"],
                },
                "wecom": {
                    "configured": bool(s.wecom_token and s.wecom_encoding_aes_key),
                    "active_push_configured": bool(s.wecom_corp_id and (s.wecom_secret or s.wecom_kf_secret)),
                    "kf_human_handoff_configured": bool(s.wecom_kf_servicer_userid),
                    "callback_url": "/api/v1/channels/wecom/callback",
                    "default_kb_ids": parse_kb_ids_csv(s.wecom_default_kb_ids),
                },
                "wechat_mp": {
                    "configured": bool(s.wechat_mp_token),
                    "active_push_configured": bool(s.wechat_mp_app_id and s.wechat_mp_app_secret),
                    "callback_url": "/api/v1/channels/wechat-mp/callback",
                    "default_kb_ids": parse_kb_ids_csv(s.wechat_mp_default_kb_ids),
                },
                "douyin": {
                    "configured": bool(s.douyin_client_secret),
                    "active_push_configured": bool(s.douyin_access_token),
                    "webhook_url": "/api/v1/channels/douyin/webhook",
                    "default_kb_ids": parse_kb_ids_csv(s.douyin_default_kb_ids),
                },
                "doudian": {
                    "configured": bool(s.doudian_app_key and s.doudian_app_secret),
                    "webhook_url": "/api/v1/channels/doudian/webhook",
                    "default_kb_ids": parse_kb_ids_csv(s.doudian_default_kb_ids),
                },
                "ecommerce": {
                    "hmac_enabled": bool(s.ecommerce_webhook_secret),
                    "webhook_url": "/api/v1/channels/ecommerce/webhook",
                    "copilot_url": "/api/v1/channels/ecommerce/copilot",
                    "default_kb_ids": parse_kb_ids_csv(s.ecommerce_default_kb_ids),
                },
                "feishu": {
                    "configured": bool(s.feishu_app_id and s.feishu_app_secret),
                    "webhook_url": "/api/v1/channels/feishu/webhook",
                    "default_kb_ids": parse_kb_ids_csv(s.feishu_default_kb_ids),
                },
                "dingtalk": {
                    "configured": bool(s.dingtalk_app_secret),
                    "webhook_url": "/api/v1/channels/dingtalk/webhook",
                    "default_kb_ids": parse_kb_ids_csv(s.dingtalk_default_kb_ids),
                },
            }
        }

    # ---------- 1. 企业微信（自建应用回调 + 外部「微信客服 KF」完整拉取/回复/转人工闭环）----------
    @router.get("/wecom/callback", response_class=PlainTextResponse)
    def wecom_verify_url(
        msg_signature: str = Query(...),
        timestamp: str = Query(...),
        nonce: str = Query(...),
        echostr: str = Query(...),
    ) -> str:
        s = get_settings()
        if not s.wecom_token or not s.wecom_encoding_aes_key:
            raise HTTPException(status_code=503, detail="尚未配置 WECOM_TOKEN 与 WECOM_ENCODING_AES_KEY")
        if not verify_wecom_signature(s.wecom_token, timestamp, nonce, echostr, msg_signature):
            raise HTTPException(status_code=403, detail="企业微信签名校验失败")
        try:
            return decrypt_wecom_message(s.wecom_encoding_aes_key, echostr, s.wecom_corp_id)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"企业微信 echostr 解密失败: {exc}") from exc

    @router.post("/wecom/callback", response_class=PlainTextResponse)
    async def wecom_receive_event(
        request: Request,
        background_tasks: BackgroundTasks,
        msg_signature: str = Query(...),
        timestamp: str = Query(...),
        nonce: str = Query(...),
    ) -> str:
        s = get_settings()
        if not s.wecom_token or not s.wecom_encoding_aes_key:
            raise HTTPException(status_code=503, detail="尚未配置 WECOM_TOKEN 与 WECOM_ENCODING_AES_KEY")

        raw_xml = (await request.body()).decode("utf-8", errors="ignore")
        try:
            msg_encrypt = extract_encrypt_from_xml(raw_xml)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"无效的企业微信 XML: {exc}") from exc

        if not verify_wecom_signature(s.wecom_token, timestamp, nonce, msg_encrypt, msg_signature):
            raise HTTPException(status_code=403, detail="企业微信消息签名校验失败")

        try:
            decrypted_xml = decrypt_wecom_message(s.wecom_encoding_aes_key, msg_encrypt, s.wecom_corp_id)
            incoming = parse_wecom_xml(decrypted_xml)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"企业微信消息解密/解析失败: {exc}") from exc

        default_kbs = parse_kb_ids_csv(s.wecom_default_kb_ids)

        # 分支 A：企业内部自建应用文本消息
        if incoming.msg_type == "text" and incoming.content:

            def _reply_wecom_app_async() -> None:
                try:
                    reply = get_orchestrator().handle_message(
                        ChannelMessage(
                            channel="wecom",
                            external_user_id=incoming.from_user,
                            session_id=incoming.from_user,
                            msg_id=incoming.msg_id,
                            content=incoming.content,
                            kb_ids=default_kbs,
                        ),
                        max_plain_len=800,
                        append_source=True,
                    )
                    if reply.deduplicated:
                        return
                    client = _get_wecom_client(s.wecom_corp_id, s.wecom_secret, s.wecom_agent_id)
                    if client.is_configured:
                        client.send_app_text(incoming.from_user, reply.plain_text)
                except Exception:
                    logger.exception("WeCom app async reply failed for user=%s", incoming.from_user)

            background_tasks.add_task(_reply_wecom_app_async)

        # 分支 B：外部「微信客服」新消息事件（拉取 sync_msg -> RAG 回答 -> send_msg / 拒答自动转人工坐席）
        elif incoming.msg_type == "event" and incoming.event == "kf_msg_or_event":
            kf_secret = s.wecom_kf_secret or s.wecom_secret

            def _handle_wecom_kf_async() -> None:
                client = _get_wecom_client(s.wecom_corp_id, kf_secret, s.wecom_agent_id)
                if not client.is_configured or not incoming.kf_token or not incoming.open_kfid:
                    logger.info("WeCom KF event received (skipped push: missing secret/token/open_kfid)")
                    return
                try:
                    cursor = kf_cursor_store.get(incoming.open_kfid)
                    sync_resp = client.sync_kf_messages(
                        kf_token=incoming.kf_token,
                        open_kfid=incoming.open_kfid,
                        cursor=cursor,
                    )
                    next_cursor = str(sync_resp.get("next_cursor") or "")
                    if next_cursor:
                        kf_cursor_store.set(incoming.open_kfid, next_cursor)

                    customer_msgs = extract_kf_text_messages(sync_resp)
                    for item in customer_msgs:
                        reply = get_orchestrator().handle_message(
                            ChannelMessage(
                                channel="wecom_kf",
                                external_user_id=item.external_userid,
                                session_id=f"{item.open_kfid}:{item.external_userid}",
                                msg_id=item.msgid,
                                content=item.content,
                                kb_ids=default_kbs,
                            ),
                            max_plain_len=600,
                            append_source=False,
                        )
                        if reply.deduplicated:
                            continue
                        client.send_kf_text(item.open_kfid, item.external_userid, reply.plain_text)
                        if reply.need_handoff and s.wecom_kf_servicer_userid:
                            client.transfer_kf_to_servicer(
                                open_kfid=item.open_kfid,
                                external_userid=item.external_userid,
                                servicer_userid=s.wecom_kf_servicer_userid,
                            )
                except Exception:
                    logger.exception("WeCom KF async pipeline failed for open_kfid=%s", incoming.open_kfid)

            background_tasks.add_task(_handle_wecom_kf_async)

        return "success"

    # ---------- 2. 微信公众平台（微信小程序客服 & 微信公众号客服）----------
    @router.get("/wechat-mp/callback", response_class=PlainTextResponse)
    def wechat_mp_verify(
        signature: str = Query(...),
        timestamp: str = Query(...),
        nonce: str = Query(...),
        echostr: str = Query(...),
    ) -> str:
        s = get_settings()
        _require_setting(s.wechat_mp_token, "WECHAT_MP_TOKEN")
        if not verify_wechat_mp_signature(s.wechat_mp_token, timestamp, nonce, signature):
            raise HTTPException(status_code=403, detail="微信公众平台签名校验失败")
        return echostr

    @router.post("/wechat-mp/callback")
    async def wechat_mp_receive(
        request: Request,
        background_tasks: BackgroundTasks,
        signature: str = Query(default=""),
        timestamp: str = Query(default=""),
        nonce: str = Query(default=""),
    ) -> Response:
        s = get_settings()
        _require_setting(s.wechat_mp_token, "WECHAT_MP_TOKEN")
        if not verify_wechat_mp_signature(s.wechat_mp_token, timestamp, nonce, signature):
            raise HTTPException(status_code=403, detail="微信公众平台签名校验失败")

        raw_body = await request.body()
        try:
            msg = parse_wechat_mp_message(raw_body)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"微信消息解析失败: {exc}") from exc

        if msg.msg_type != "text" or not msg.content:
            return PlainTextResponse("success")

        default_kbs = parse_kb_ids_csv(s.wechat_mp_default_kb_ids)
        mp_client = _get_wechat_mp_client(s.wechat_mp_app_id, s.wechat_mp_app_secret)

        # 若已配置 AppID+Secret，优先立刻回执 success 并走异步客服接口推送（避免超过微信 5 秒超时）
        if mp_client.is_configured:

            def _push_wechat_mp_async() -> None:
                try:
                    reply = get_orchestrator().handle_message(
                        ChannelMessage(
                            channel="wechat_mp",
                            external_user_id=msg.from_user,
                            session_id=msg.from_user,
                            msg_id=msg.msg_id,
                            content=msg.content,
                            kb_ids=default_kbs,
                        ),
                        max_plain_len=500,
                        append_source=False,
                    )
                    if reply.deduplicated:
                        return
                    mp_client.send_custom_text(msg.from_user, reply.plain_text)
                except Exception:
                    logger.exception("WeChat MP async push failed for user=%s", msg.from_user)

            background_tasks.add_task(_push_wechat_mp_async)
            return PlainTextResponse("success")

        # 未配置主动推送凭证时：同步生成，拒答/转人工自动返回微信官方 transfer_customer_service XML
        reply = await run_in_threadpool(
            get_orchestrator().handle_message,
            ChannelMessage(
                channel="wechat_mp",
                external_user_id=msg.from_user,
                session_id=msg.from_user,
                msg_id=msg.msg_id,
                content=msg.content,
                kb_ids=default_kbs,
            ),
            max_plain_len=500,
            append_source=False,
        )
        if reply.deduplicated:
            return PlainTextResponse("success")
        if reply.need_handoff:
            xml = build_wechat_transfer_customer_service_xml(msg.from_user, msg.to_user)
            return Response(content=xml, media_type="application/xml")
        xml = build_wechat_text_reply_xml(msg.from_user, msg.to_user, reply.plain_text)
        return Response(content=xml, media_type="application/xml")

    # ---------- 3. 抖音开放平台（企业号私信 / 抖音小程序客服 Webhook）----------
    @router.post("/douyin/webhook")
    async def douyin_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        x_douyin_signature: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        s = get_settings()
        raw_body = await request.body()
        _require_setting(s.douyin_client_secret, "DOUYIN_CLIENT_SECRET")
        if not verify_douyin_signature(
            s.douyin_client_secret, raw_body, x_douyin_signature or ""
        ):
            raise HTTPException(status_code=403, detail="抖音 Webhook 签名校验失败")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"无效的 JSON 请求体: {exc}") from exc

        event = parse_douyin_event(payload)
        if event.event_type == "verify_webhook":
            return {"challenge": event.challenge}
        if not event.text:
            return {"status": "ignored", "event": event.event_type}

        default_kbs = parse_kb_ids_csv(s.douyin_default_kb_ids)
        reply = await run_in_threadpool(
            get_orchestrator().handle_message,
            ChannelMessage(
                channel="douyin",
                external_user_id=event.from_user_id or "douyin_user",
                session_id=event.conversation_id or event.from_user_id,
                msg_id=event.msg_id,
                content=event.text,
                kb_ids=default_kbs,
            ),
            max_plain_len=450,
            append_source=False,
        )
        if reply.deduplicated:
            return {"status": "deduplicated", "event": event.event_type}

        if s.douyin_access_token and event.from_user_id and event.to_user_id:
            dy_client = _get_douyin_client(s.douyin_access_token)

            def _push_douyin() -> None:
                try:
                    dy_client.send_text_reply(event.to_user_id, event.from_user_id, reply.plain_text)
                except Exception:
                    logger.exception("Douyin async push failed for user=%s", event.from_user_id)

            background_tasks.add_task(_push_douyin)

        return {
            "status": "ok",
            "event": event.event_type,
            "action": "handoff_to_human" if reply.need_handoff else "auto_reply",
            "reply_text": reply.plain_text,
            "need_handoff": reply.need_handoff,
            "handoff_reason": reply.handoff_reason,
            "latency_ms": reply.latency_ms,
        }

    # ---------- 4. 抖店飞鸽开放平台（抖店官方消息推送 Webhook）----------
    @router.post("/doudian/webhook")
    async def doudian_webhook(
        request: Request,
        event_sign: Annotated[str | None, Header(alias="event-sign")] = None,
    ) -> dict[str, Any]:
        """抖店开放平台消息推送（支持 MD5 验签、tag='0' 探活与飞鸽买家消息 RAG 问答）。"""
        s = get_settings()
        raw_body = await request.body()
        _require_setting(s.doudian_app_key, "DOUDIAN_APP_KEY")
        _require_setting(s.doudian_app_secret, "DOUDIAN_APP_SECRET")
        if not verify_doudian_signature(
            s.doudian_app_key, s.doudian_app_secret, raw_body, event_sign or ""
        ):
            raise HTTPException(status_code=403, detail="抖店开放平台 event-sign 验签失败")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"无效的抖店 JSON 消息体: {exc}") from exc

        messages = parse_doudian_messages(payload)
        if not messages:
            # 抖店探活 tag="0" 或空推送必须返回 code=0
            return {"code": 0, "msg": "success", "results": []}

        default_kbs = parse_kb_ids_csv(s.doudian_default_kb_ids)
        results: list[dict[str, Any]] = []
        for item in messages:
            ctx_parts = []
            if item.product_title:
                ctx_parts.append(f"商品={item.product_title}")
            if item.order_id:
                ctx_parts.append(f"订单号={item.order_id}")
            reply = await run_in_threadpool(
                get_orchestrator().handle_message,
                ChannelMessage(
                    channel="doudian",
                    external_user_id=f"{item.shop_id}:{item.buyer_id}",
                    session_id=item.conversation_id or item.buyer_id,
                    msg_id=item.msg_id,
                    content=item.text,
                    kb_ids=default_kbs,
                    order_context="；".join(ctx_parts),
                ),
                max_plain_len=420,
                append_source=False,
            )
            results.append(
                {
                    "msg_id": item.msg_id,
                    "buyer_id": item.buyer_id,
                    "deduplicated": reply.deduplicated,
                    "action": "handoff_to_human" if reply.need_handoff else "auto_reply",
                    "reply_text": reply.plain_text,
                    "need_handoff": reply.need_handoff,
                    "handoff_reason": reply.handoff_reason,
                }
            )
        return {"code": 0, "msg": "success", "results": results}

    # ---------- 5. 电商客服通用对接（全自动 Webhook + 坐席 Copilot 推荐回复）----------
    @router.post("/ecommerce/webhook")
    async def ecommerce_webhook(
        request: Request,
        x_webhook_signature: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        s = get_settings()
        raw_body = await request.body()
        _require_setting(s.ecommerce_webhook_secret, "ECOMMERCE_WEBHOOK_SECRET")
        if not verify_ecommerce_hmac(
            s.ecommerce_webhook_secret, raw_body, x_webhook_signature or ""
        ):
            raise HTTPException(status_code=403, detail="电商 Webhook HMAC-SHA256 签名校验失败")

        try:
            body = EcommerceWebhookRequest.model_validate_json(raw_body)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"电商 Webhook 请求参数校验失败: {exc}") from exc

        return await run_in_threadpool(
            handle_ecommerce_webhook,
            get_orchestrator(),
            body,
            default_kb_ids=parse_kb_ids_csv(s.ecommerce_default_kb_ids),
        )

    @router.post("/ecommerce/copilot")
    def ecommerce_copilot(
        body: EcommerceCopilotRequest,
        x_widget_key: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        s = get_settings()
        require_widget_key(x_widget_key=x_widget_key, x_admin_key=None, settings=s)
        return handle_ecommerce_copilot(
            get_orchestrator(),
            body,
            default_kb_ids=parse_kb_ids_csv(s.ecommerce_default_kb_ids),
        )

    # ---------- 6. 飞书企业客服 / 群机器人 ----------
    @router.post("/feishu/webhook")
    async def feishu_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
    ) -> dict[str, Any]:
        s = get_settings()
        _require_setting(s.feishu_verification_token, "FEISHU_VERIFICATION_TOKEN")
        try:
            payload = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"无效的飞书 JSON 请求体: {exc}") from exc
        req_token = str(payload.get("token") or (payload.get("header") or {}).get("token") or "")
        if not hmac.compare_digest(req_token, s.feishu_verification_token):
            raise HTTPException(status_code=403, detail="飞书 Verification Token 校验失败")
        event = parse_feishu_event(payload)
        if event.is_challenge:
            return {"challenge": event.challenge}
        if not event.text:
            return {"code": 0, "msg": "ignored"}

        default_kbs = parse_kb_ids_csv(s.feishu_default_kb_ids)
        feishu_client = _get_feishu_client(s.feishu_app_id, s.feishu_app_secret)

        if feishu_client.is_configured and event.message_id:

            def _reply_feishu_async() -> None:
                try:
                    reply = get_orchestrator().handle_message(
                        ChannelMessage(
                            channel="feishu",
                            external_user_id=event.sender_id or "feishu_user",
                            session_id=event.chat_id or event.sender_id,
                            msg_id=event.message_id,
                            content=event.text,
                            kb_ids=default_kbs,
                        ),
                        max_plain_len=1000,
                        append_source=True,
                    )
                    if not reply.deduplicated:
                        feishu_client.reply_text_message(event.message_id, reply.plain_text)
                except Exception:
                    logger.exception("Feishu async reply failed for message_id=%s", event.message_id)

            background_tasks.add_task(_reply_feishu_async)
            return {"code": 0, "msg": "accepted"}

        reply = await run_in_threadpool(
            get_orchestrator().handle_message,
            ChannelMessage(
                channel="feishu",
                external_user_id=event.sender_id or "feishu_user",
                session_id=event.chat_id or event.sender_id,
                msg_id=event.message_id,
                content=event.text,
                kb_ids=default_kbs,
            ),
            max_plain_len=1000,
            append_source=True,
        )
        return {
            "code": 0,
            "deduplicated": reply.deduplicated,
            "reply_text": reply.plain_text,
            "need_handoff": reply.need_handoff,
        }

    # ---------- 7. 钉钉企业机器人 ----------
    @router.post("/dingtalk/webhook")
    async def dingtalk_webhook(
        request: Request,
        timestamp: Annotated[str | None, Header()] = None,
        sign: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        s = get_settings()
        _require_setting(s.dingtalk_app_secret, "DINGTALK_APP_SECRET")
        if not verify_dingtalk_signature(
            s.dingtalk_app_secret, timestamp or "", sign or ""
        ):
            raise HTTPException(status_code=403, detail="钉钉机器人签名校验失败")

        try:
            payload = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"无效的钉钉 JSON 请求体: {exc}") from exc
        sender_id, msg_id, text = parse_dingtalk_message(payload)
        reply = await run_in_threadpool(
            get_orchestrator().handle_message,
            ChannelMessage(
                channel="dingtalk",
                external_user_id=sender_id,
                session_id=sender_id,
                msg_id=msg_id,
                content=text,
                kb_ids=parse_kb_ids_csv(s.dingtalk_default_kb_ids),
            ),
            max_plain_len=1000,
            append_source=True,
        )
        return {
            "msgtype": "markdown",
            "markdown": {
                "title": "企业知识库问答",
                "text": reply.answer if not reply.need_handoff else reply.plain_text,
            },
            "need_handoff": reply.need_handoff,
        }

    return router
