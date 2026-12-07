"""处理开发者 Webhook 和官方回调共用的 JSON 读取。"""

import json
import re
from collections.abc import Awaitable, Callable
from hmac import compare_digest

from fastapi import APIRouter, HTTPException, Request
from starlette.requests import ClientDisconnect

DEVELOPER_WEBHOOK_PATH = "/webhooks/{name}"
WebhookHandler = Callable[[dict], Awaitable[object]]


async def read_json(request: Request, limit: int) -> tuple[bytes, dict]:
    """读取有大小上限的 JSON 对象，同时保留验签所需的原始字节。"""
    body = bytearray()
    try:
        async for chunk in request.stream():
            if len(body) + len(chunk) > limit:
                raise HTTPException(413, "Webhook body is too large")
            body.extend(chunk)
    except ClientDisconnect as error:
        raise HTTPException(400, "Webhook request disconnected") from error
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError) as error:
        raise HTTPException(400, "Invalid webhook JSON") from error
    if not isinstance(payload, dict):
        raise HTTPException(400, "Webhook payload must be a JSON object")
    return bytes(body), payload


class DeveloperWebhooks:
    """通过独立的 Bearer Token 授权自定义 JSON Webhook。"""

    def __init__(self, token: str | None, max_body_bytes: int):
        self.router = APIRouter()
        self._token = token.encode() if token else None
        self._max_body_bytes = max_body_bytes
        self._handlers: dict[str, WebhookHandler] = {}
        if self._token is not None:
            self.router.add_api_route(DEVELOPER_WEBHOOK_PATH, self._receive, methods=["POST"])

    def on_webhook(self, name: str) -> Callable[[WebhookHandler], WebhookHandler]:
        """注册指定名称的异步处理函数，其返回值作为 HTTP 响应。"""
        if self._token is None:
            raise ValueError("Configure QQBOT_WEBHOOK_TOKEN before registering developer webhooks")
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name):
            raise ValueError("Invalid developer webhook name")

        def register(handler: WebhookHandler) -> WebhookHandler:
            if name in self._handlers:
                raise ValueError(f"Webhook {name!r} is already registered")
            self._handlers[name] = handler
            return handler

        return register

    async def _receive(self, name: str, request: Request):
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not compare_digest(token.encode(), self._token or b""):
            raise HTTPException(401, "Invalid webhook credentials", headers={"WWW-Authenticate": "Bearer"})
        handler = self._handlers.get(name)
        if handler is None:
            raise HTTPException(404, "Webhook not registered")
        _, payload = await read_json(request, self._max_body_bytes)
        return await handler(payload)
