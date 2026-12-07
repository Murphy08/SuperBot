# QQPyBot-SDK

[![CI](https://github.com/Murphy08/QQPyBot-SDK/actions/workflows/ci.yml/badge.svg)](https://github.com/Murphy08/QQPyBot-SDK/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)

QQ 机器人官方 Webhook SDK。使用 FastAPI 收回调，使用 `aiohttp` 请求 QQ API，并提供 NoneBot 2 适配器。插件可以直接使用 NoneBot 的 `on_command`、`on_startswith`、`on_regex`、`to_me()`、`SUPERUSER`、`CommandArg()`、事件钩子和插件加载机制。

## 快速开始

安装 GitHub 仓库中的 SDK。Python 包名为 `QQPyBot`，导入名为 `qqpybot`。

```bash
python -m pip install "QQPyBot @ https://github.com/Murphy08/QQPyBot-SDK/archive/refs/heads/main.tar.gz"
```

在应用根目录创建 `.env`，填入在 QQ 开放平台取得的凭证。

```dotenv
QQBOT_APP_ID=你的应用ID
QQBOT_APP_SECRET=你的应用密钥
QQBOT_SANDBOX=false
COMMAND_START=["", "/"]
```

创建 `main.py` 注册适配器，再加载插件。

```python
import nonebot
from qqpybot.nonebot import Adapter

nonebot.init(driver="~fastapi")
nonebot.get_driver().register_adapter(Adapter)
nonebot.load_plugins("plugins")
app = nonebot.get_app()
```

创建 `plugins/hello.py`，也可以参考仓库中的[可运行插件示例](examples/hello_plugin.py)。群聊里 @ 机器人后发送命令，或在私聊发送。

```python
from nonebot import on_command
from nonebot.params import CommandArg
from nonebot.rule import to_me
from qqpybot.nonebot import Message

hello = on_command("你好", aliases={"hi"}, rule=to_me(), block=True)


@hello.handle()
async def handle_hello(args: Message = CommandArg()) -> None:
    """读取命令参数并回复问候。"""
    await hello.finish(f"你好，{args.extract_plain_text().strip() or '朋友'}！")
```

运行 `python -m uvicorn main:app --host 0.0.0.0 --port 8080`。在 QQ 开放平台填入对外 HTTPS 地址 `https://你的域名/qq/callback` 并订阅开放平台允许的事件。

- `GROUP_AT_MESSAGE_CREATE` 用于群内 @ 机器人的消息，`C2C_MESSAGE_CREATE` 用于单聊。订阅 `GROUP_MESSAGE_CREATE` 且机器人具备相应权限时，可以在群内直接触发没有 `to_me()` 限制的命令。
- 使用 `permission=SUPERUSER` 时，在 `SUPERUSERS` 中填入调用者的 OpenID，例如 `SUPERUSERS=["qqpybot:用户的OpenID"]`。群与单聊的 OpenID 由 QQ 提供。

参考 [NoneBot 官方开发指南](https://nonebot.dev/docs/)、[QQ 开放平台接入指南](https://bot.q.qq.com/wiki/develop/api-v2/dev-prepare/getting-started.html)和 [QQ 官方 Webhook 文档](https://bot.q.qq.com/wiki/develop/api-v2/dev-prepare/interface-framework/event-emit.html)。

## 两个 Webhook 入口

`POST /qq/callback` 固定供 QQ 开放平台使用。SDK 校验 App ID，处理 `op=13` 地址验证，对事件请求校验 Ed25519 签名和时间戳，并在应答后分发事件。同一进程内会在有限时间和容量内去重。

`POST /webhooks/{name}` 供业务系统使用。配置独立的 `QQBOT_WEBHOOK_TOKEN` 后，在插件中注册处理函数。请求需带 `Authorization: Bearer <token>`，请求体为 JSON 对象，处理函数的返回值作为 HTTP 响应。为外部服务生成独立随机 Token。自定义请求直接交给已注册的处理函数。

```python
from nonebot import get_adapter
from qqpybot.nonebot import Adapter


@get_adapter(Adapter).webhooks.on_webhook("deploy")
async def handle_deploy(payload: dict) -> dict:
    """确认已收到发布系统发来的事件。"""
    return {"received": payload.get("ref")}
```

## OneBot 11 兼容范围

| 能力 | QQPyBot-SDK 行为 |
| --- | --- |
| 群聊和单聊消息 | 提供 `MessageEvent`，使用 `post_type`、`message_type`、`message_id`、`group_id`、`user_id` 等字段。标识为 QQ 官方的字符串 OpenID 或消息 ID。 |
| 消息段 | 读写 `text`，接收 `at`，读写 `image`，发送时使用官方富媒体接口。群 @ 事件保留成员提及并设置 `is_tome()`，单聊同样视为发给机器人。 |
| 发送动作 | `bot.send(event, ...)` 支持被动回复。`bot.call_api()` 提供 `send_msg`、`send_group_msg` 和 `send_private_msg`，并遵循 QQ 官方主动发送和被动回复限制。支持纯文本或单张图片。 |
| 其余 QQ 事件 | 使用 `Event.qq_type` 和 `Event.data` 访问原始事件和官方数据。可通过 `on_type(Event, ...)` 接收。 |

OneBot 11 兼容限于事件及消息段字段和上表的发送动作。账号好友列表、完整历史消息和 OneBot 11 HTTP／反向 WebSocket 服务不在支持范围。涉及 QQ 官方接口新增能力时，通过 `bot.qq.call(...)` 或 `bot.qq.request(...)` 调用，并遵循开放平台授权。参阅 [OneBot 11 规范](https://github.com/botuniverse/onebot-11)。

## 独立 FastAPI 接入

只需要 QQ 回调和 REST 客户端时，可以直接使用 `from qqpybot import Bot, Context, QQClient`。通过 `Bot.create_app()` 创建应用，或使用 `app.include_router(bot.router)` 挂载到现有 FastAPI。使用 `@bot.on_event("事件名")` 接收原始事件，使用 `@bot.command("命令")` 注册轻量命令。单独创建的 `QQClient` 在使用结束后调用 `await client.close()`。

- [QQ REST 接口目录](docs/api.md)
- [QQ 事件目录](docs/events.md)
- [独立 FastAPI 示例](examples/all_events.py)

## 验证

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```
