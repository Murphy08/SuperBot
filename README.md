# SuperBot

[![CI](https://github.com/Murphy08/SuperBot/actions/workflows/ci.yml/badge.svg)](https://github.com/Murphy08/SuperBot/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)

SuperBot 是面向 QQ 官方开放平台的 Python 机器人框架，使用 FastAPI 接收回调，使用 aiohttp 请求 QQ API。每个插件就是一个 `.py` 文件，通过 `on_command`、`@命令.handle()` 和参数注入编写业务。安装包内置命令运行时和 QQ 适配器。

## 快速开始

正式版本由 GitHub Actions 发布到 PyPI。安装包名为 `SuperBot`，导入名为 `superbot`。

```bash
python -m pip install SuperBot
```

如需试用尚未发布到 PyPI 的代码，可从 GitHub 安装。

```bash
python -m pip install "SuperBot @ https://github.com/Murphy08/SuperBot/archive/refs/heads/main.tar.gz"
```

在应用根目录创建 `.env`，填入在 QQ 开放平台取得的凭证。

```dotenv
QQBOT_APP_ID=你的应用ID
QQBOT_APP_SECRET=你的应用密钥
QQBOT_SANDBOX=false
COMMAND_START=["", "/"]
```

创建 `main.py`。`init()` 会注册 QQ 适配器，`load_plugins()` 加载 `plugins/` 下的公开 Python 源文件。

```python
import superbot

superbot.init()
superbot.load_plugins("plugins")
app = superbot.get_app()
```

将下面的代码保存到 `plugins/hello.py`。同一个文件可以声明多个命令。以后新增插件只需放入新的 `.py` 文件并重启。扫描会跳过 `_` 开头的文件和子目录。群聊里 @ 机器人后发送 `你好`，也可以在私聊发送。参见[可运行示例](examples/hello_plugin.py)。

```python
from superbot import on_command
from superbot.params import CommandArg
from superbot.qq import Message
from superbot.rule import to_me

hello = on_command("你好", aliases={"hi"}, rule=to_me(), block=True)


@hello.handle()
async def handle_hello(args: Message = CommandArg()) -> None:
    """读取命令参数并回复问候。"""
    await hello.finish(f"你好，{args.extract_plain_text().strip() or '朋友'}！")
```

运行 `python -m uvicorn main:app --host 0.0.0.0 --port 8080`。在 QQ 开放平台填入对外 HTTPS 地址 `https://你的域名/qq/callback` 并订阅开放平台允许的事件。

- `GROUP_AT_MESSAGE_CREATE` 用于群内 @ 机器人的消息，`C2C_MESSAGE_CREATE` 用于单聊。订阅 `GROUP_MESSAGE_CREATE` 且机器人具备相应权限时，可以在群内直接触发没有 `to_me()` 限制的命令。
- 使用 `permission=SUPERUSER` 时，在 `SUPERUSERS` 中填入调用者的 OpenID，例如 `SUPERUSERS=["superbot:用户的OpenID"]`。群与单聊的 OpenID 由 QQ 提供。

参考 [QQ 开放平台接入指南](https://bot.q.qq.com/wiki/develop/api-v2/dev-prepare/getting-started.html)和 [QQ 官方 Webhook 文档](https://bot.q.qq.com/wiki/develop/api-v2/dev-prepare/interface-framework/event-emit.html)。

## 命令与消息匹配

以下入口从 `superbot` 导入，每种都使用 `@匹配器.handle()` 声明处理函数。

| 入口 | 匹配方式 | 示例 |
| --- | --- | --- |
| `on_command` | 命令名、别名和参数 | `on_command("绑定", aliases={"bind"})`，用 `CommandArg()` 取参数 |
| `on_shell_command` | Shell 风格参数和引号 | `/echo --name "张 三"`，用 `ShellCommandArgs()` 取解析结果，用 `ShellCommandArgv()` 取参数列表 |
| `CommandGroup` | 共用命令名的前缀和匹配配置 | `CommandGroup("管理").command("状态")`，默认分隔符下输入 `/管理.状态` |
| `on_startswith` | 文本开头 | `on_startswith("查询")` |
| `on_endswith` | 文本结尾 | `on_endswith("晚安")` |
| `on_fullmatch` | 文本整体 | `on_fullmatch("帮助")` |
| `on_keyword` | 文本中的任一关键词 | `on_keyword({"故障", "报错"})` |
| `on_regex` | 正则表达式 | `on_regex(r"^查询\s*(?P<id>[0-9]+)$")`，用 `RegexDict()` 取命名分组 |
| `on_message` | 接收消息事件 | `on_message(rule=to_me())` |
| `on_type` | 按事件类型接收 | `on_type(MessageEvent)` |

`on_command` 默认使用 `force_whitespace=True`。例如 `查询` 和 `查询 2123` 会匹配，`查询2123` 不会匹配。设置 `force_whitespace=False` 后，带空格和连写都可以触发。也可以指定空白字符串，例如 `force_whitespace=" "` 要求恰好一个空格。

参数注入函数从 `superbot.params` 导入。`superbot.qq.Bot` 和 `superbot.qq.MessageEvent` 可通过类型注解直接注入。`superbot.rule.to_me()` 匹配发给机器人的群 @ 或私聊消息。用 `event.group_id` 区分群聊和私聊，用 `event.mentioned_users(args)` 提取参数里的成员 OpenID。`@匹配器.got()`、`@匹配器.receive()` 和 `pause()` 可用于多轮会话。

```python
from argparse import Namespace

from superbot import on_shell_command
from superbot.exception import ParserExit
from superbot.params import ShellCommandArgs
from superbot.rule import ArgumentParser

parser = ArgumentParser()
parser.add_argument("--name", required=True)
echo = on_shell_command("echo", parser=parser, block=True)


@echo.handle()
async def handle_echo(args: Namespace | ParserExit = ShellCommandArgs()) -> None:
    """回复引号内的名字，参数有误时返回用法。"""
    if isinstance(args, ParserExit):
        await echo.finish('用法：/echo --name "张 三"')
    await echo.finish(f"你好，{args.name}！")
```

## 两个 Webhook 入口

`POST /qq/callback` 固定供 QQ 开放平台使用。SDK 校验 App ID，处理 `op=13` 地址验证，对事件请求校验 Ed25519 签名和时间戳，并在应答后分发事件。同一进程内会在有限时间和容量内去重。

`POST /webhooks/{name}` 供业务系统使用。配置独立的 `QQBOT_WEBHOOK_TOKEN` 后，在插件中注册处理函数。请求需带 `Authorization: Bearer <token>`，请求体为 JSON 对象，处理函数的返回值作为 HTTP 响应。为外部服务生成独立随机 Token。自定义请求直接交给已注册的处理函数。

```python
from superbot.qq import on_webhook


@on_webhook("deploy")
async def handle_deploy(payload: dict) -> dict:
    """确认已收到发布系统发来的事件。"""
    return {"received": payload.get("ref")}
```

额外业务 HTTP 路由可以放在 `web/`。例如在 `web/health.py` 中声明 FastAPI 路由：

```python
from fastapi import APIRouter

router = APIRouter()


@router.get("/healthz")
async def health() -> dict[str, str]:
    """返回 HTTP 服务状态。"""
    return {"status": "ok"}
```

在 `main.py` 获取 `app = superbot.get_app()` 后，导入 `from web.health import router` 并调用 `app.include_router(router)`。业务路由沿用 FastAPI 的请求模型和依赖注入。需要 Bearer Token 校验的开发者回调使用 `@on_webhook()`，一般 HTTP 路由可以使用 `Depends()` 声明自己的鉴权依赖。

## OneBot 11 兼容范围

| 能力 | SuperBot 行为 |
| --- | --- |
| 群聊和单聊消息 | 提供 `MessageEvent`，使用 `post_type`、`message_type`、`message_id`、`group_id`、`user_id` 等字段。标识为 QQ 官方的字符串 OpenID 或消息 ID。 |
| 消息段 | 读写 `text`，接收 `at`，读写 `image`，发送时使用官方富媒体接口。群 @ 事件保留成员提及并设置 `is_tome()`，单聊同样视为发给机器人。 |
| 发送动作 | `bot.send(event, ...)` 支持被动回复。`bot.call_api()` 提供 `send_msg`、`send_group_msg` 和 `send_private_msg`，并遵循 QQ 官方主动发送和被动回复限制。支持纯文本或单张图片。 |
| 其余 QQ 事件 | 使用 `Event.qq_type` 和 `Event.data` 访问原始事件和官方数据。可通过 `on_type(Event, ...)` 接收。 |

OneBot 11 兼容限于事件及消息段字段和上表的发送动作。账号好友列表、完整历史消息和 OneBot 11 HTTP／反向 WebSocket 服务不在支持范围。涉及 QQ 官方接口新增能力时，通过 `bot.qq.call(...)` 或 `bot.qq.request(...)` 调用，并遵循开放平台授权。参阅 [OneBot 11 规范](https://github.com/botuniverse/onebot-11)。

## 独立 FastAPI 接入

独立使用 QQ 回调时，从 `superbot.qq` 导入 `WebhookBot` 并创建 `bot = WebhookBot(app_id, app_secret)`。调用 `bot.create_app()` 创建应用，或使用 `app.include_router(bot.router)` 挂载到现有 FastAPI。使用 `@bot.on_event("事件名")` 接收原始事件，使用 `@bot.command("命令")` 注册轻量命令。单独创建的 `QQClient` 在使用结束后调用 `await client.close()`。

- [QQ REST 接口目录](docs/api.md)
- [QQ 事件目录](docs/events.md)
- [独立 FastAPI 示例](examples/all_events.py)

## 验证

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

## 发布到 PyPI

推送与 `pyproject.toml` 中版本号一致的 `v<版本号>` 标签会触发 [Publish to PyPI](.github/workflows/publish.yml)，例如 `v0.4.0`。工作流先运行测试，再构建 wheel 和源码包，通过 PyPI Trusted Publishing 上传。也可以在 Actions 中手动运行工作流并选择对应的标签。

在 PyPI 配置 Trusted Publisher 时，仓库填 `Murphy08/SuperBot`，工作流文件名填 `publish.yml`，环境填 `pypi`。首次发布可在 PyPI 注册待用的 Trusted Publisher。参见 [PyPI 的 Trusted Publishing 配置说明](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)。

## 上游项目

SuperBot 的框架核心派生自 NoneBot 2 v2.5.0，源代码随 SuperBot 分发，安装时无需安装 `nonebot2`。详见[第三方许可和出处](THIRD_PARTY_NOTICES.md)。
