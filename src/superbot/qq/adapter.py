"""Connect official QQ HTTP callbacks to the SuperBot plugin runtime."""

from collections.abc import Callable
from urllib.parse import quote, urlsplit

from superbot import get_adapter, get_plugin_config
from superbot.adapters import Adapter as BaseAdapter
from superbot.adapters import Bot as BaseBot
from superbot.drivers import Driver
from superbot.drivers.fastapi import Driver as FastAPIDriver
from superbot.exception import ApiNotAvailable
from superbot.message import handle_event
from pydantic import BaseModel, SecretStr

from .bot import Bot as WebhookBot
from .bot import Context
from .client import QQClient
from .event import Event, MessageEvent, from_qq
from .message import Message, MessageSegment
from .webhook import WebhookHandler


def on_webhook(name: str) -> Callable[[WebhookHandler], WebhookHandler]:
    """注册 `POST /webhooks/{name}` 的异步 JSON 处理函数。

    Args:
        name: Webhook 名称。调用前须初始化 QQ 适配器并配置 Bearer Token。

    Returns:
        注册处理函数的装饰器。处理函数的返回值作为 HTTP 响应。
    """
    return get_adapter(Adapter).webhooks.on_webhook(name)


class Config(BaseModel):
    """Read the QQ account and optional developer endpoint credentials from SuperBot config."""

    qqbot_app_id: str
    qqbot_app_secret: SecretStr
    qqbot_sandbox: bool = False
    qqbot_webhook_token: SecretStr | None = None


class Bot(BaseBot):
    """A SuperBot bot that sends supported messages through the QQ REST API."""

    def __init__(self, adapter: "Adapter", client: QQClient):
        super().__init__(adapter, client.app_id)
        self.qq = client

    async def send(self, event: Event, message: str | Message | MessageSegment, **kwargs):
        """Reply to an incoming group or private message using its QQ message ID."""
        if not isinstance(event, MessageEvent):
            raise ValueError("Only QQ group and private messages can receive a passive reply")
        if kwargs:
            raise TypeError(f"Unsupported QQ reply options: {', '.join(kwargs)}")
        return await _send_message(
            self.qq, message, user_id=None if event.group_id else event.user_id,
            group_id=event.group_id, msg_id=event.message_id, msg_seq=event.next_reply_sequence(),
        )


class Adapter(BaseAdapter):
    """Mount the verified callback and dispatch QQ events through native SuperBot matchers."""

    def __init__(self, driver: Driver, **kwargs):
        super().__init__(driver, **kwargs)
        if not isinstance(driver, FastAPIDriver):
            raise TypeError("The QQ adapter requires the SuperBot FastAPI driver")
        config = get_plugin_config(Config)
        self.transport = WebhookBot(
            config.qqbot_app_id, config.qqbot_app_secret.get_secret_value(), sandbox=config.qqbot_sandbox,
            webhook_token=config.qqbot_webhook_token.get_secret_value() if config.qqbot_webhook_token else None,
        )
        self.bot = Bot(self, self.transport.api)
        self.webhooks = self.transport.webhooks
        self.transport.on_event("*")(self._handle_event)
        driver.server_app.include_router(self.transport.router)
        self.on_ready(self._connect)
        driver.on_shutdown(self._disconnect)

    @classmethod
    def get_name(cls) -> str:
        """Return the adapter name used in permission rules and logs."""
        return "SuperBot"

    async def _connect(self) -> None:
        self.bot_connect(self.bot)

    async def _disconnect(self) -> None:
        if self.bot.self_id in self.bots:
            self.bot_disconnect(self.bot)

    async def _handle_event(self, ctx: Context) -> None:
        await handle_event(self.bot, from_qq(ctx.event, self.bot.self_id))

    async def _call_api(self, bot: Bot, api: str, **data):
        """Implement only OneBot-style send actions backed by official QQ endpoints."""
        actions = {"send_group_msg": "group", "send_private_msg": "private", "send_msg": None}
        if api not in actions:
            raise ApiNotAvailable(self.get_name())
        message_type = data.pop("message_type", actions[api])
        if api != "send_msg" and message_type != actions[api]:
            raise ValueError(f"Invalid message_type for {api}")
        if message_type not in (None, "group", "private"):
            raise ValueError("message_type must be group or private")
        if message_type == "group" and not data.get("group_id"):
            raise ValueError("group_id is required for a group message")
        if message_type == "private" and not data.get("user_id"):
            raise ValueError("user_id is required for a private message")
        return await _send_message(bot.qq, **data)


async def _send_message(
    client: QQClient,
    message: str | Message | MessageSegment | list[dict],
    *,
    user_id: str | None = None,
    group_id: str | None = None,
    msg_id: str | None = None,
    msg_seq: int = 1,
    auto_escape: bool = False,
):
    """Send plain text or a single image to an official group or private endpoint."""
    if bool(user_id) == bool(group_id):
        raise ValueError("Exactly one destination OpenID is required")
    destination = group_id or user_id
    if not isinstance(destination, str):
        raise TypeError("QQ requires a destination OpenID string")
    path = f"/v2/{'groups' if group_id else 'users'}/{quote(destination, safe='')}"
    payload = {"msg_id": msg_id, "msg_seq": msg_seq} if msg_id else {}
    if isinstance(message, list) and not isinstance(message, Message):
        message = Message(MessageSegment(**segment) for segment in message)
    else:
        message = Message(message)
    if message and all(segment.is_text() for segment in message):
        if not message.extract_plain_text():
            raise ValueError("Cannot send an empty text message")
        payload.update(msg_type=0, content=message.extract_plain_text())
    elif len(message) == 1 and message[0].type == "image":
        if auto_escape:
            raise ValueError("auto_escape requires a text message")
        file = message[0].data["file"]
        media = {"file_type": 1, "srv_send_msg": False}
        if file.startswith("base64://"):
            media["file_data"] = file.removeprefix("base64://")
            media["file_name"] = message[0].data.get("file_name", "image.png")
        elif urlsplit(file).scheme in {"http", "https"} and urlsplit(file).hostname:
            media["url"] = file
        else:
            raise ValueError("Image must be bytes, base64:// data or a public HTTP(S) URL")
        uploaded = await client.request("POST", f"{path}/files", json_body=media)
        if not isinstance(uploaded, dict) or not uploaded.get("file_info"):
            raise ValueError("QQ media endpoint did not return file_info")
        payload.update(msg_type=7, media={"file_info": uploaded["file_info"]})
    else:
        raise ValueError("SuperBot supports plain text or a single image per message")
    result = await client.request("POST", f"{path}/messages", json_body=payload)
    if isinstance(result, dict) and isinstance(result.get("id"), str):
        return {**result, "message_id": result["id"]}
    return result
