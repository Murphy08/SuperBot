"""Exercise verified QQ delivery, SuperBot matchers and the independent developer endpoint."""

import json
import os
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest.mock import AsyncMock, patch

import superbot
from superbot.exception import ApiNotAvailable
from superbot.params import CommandArg, RegexGroup
from superbot.permission import SUPERUSER
from superbot.qq import Adapter, Message, MessageEvent, on_webhook
from superbot.rule import to_me


PLUGIN_SOURCE = """
    from argparse import Namespace

    from superbot import CommandGroup, on_command, on_endswith, on_fullmatch, on_keyword, on_shell_command
    from superbot.params import CommandArg, ShellCommandArgs, ShellCommandArgv
    from superbot.qq import Message
    from superbot.rule import ArgumentParser

    seen = []
    shell_parser = ArgumentParser(add_help=False)
    shell_parser.add_argument("--name", required=True)
    shell = on_shell_command("echo", parser=shell_parser, block=True)
    group = CommandGroup("admin", prefix_aliases=True, block=True)
    grouped = group.command("status", aliases={"info"})
    suffix = on_endswith("晚安", block=True)
    full = on_fullmatch("Help", ignorecase=True, block=True)
    keyword = on_keyword({"更新"}, block=True)
    spaced = on_command("查询", aliases={"lookup"}, block=True)
    flexible = on_command("定位", force_whitespace=False, block=True)

    @spaced.handle()
    @flexible.handle()
    async def handle_lookup(args: Message = CommandArg()):
        seen.append(args.extract_plain_text())

    @shell.handle()
    async def handle_shell(args: Namespace = ShellCommandArgs(), argv: list = ShellCommandArgv()):
        seen.append((args.name, argv))

    @grouped.handle()
    async def handle_grouped():
        seen.append("grouped")

    @suffix.handle()
    async def handle_suffix():
        seen.append("suffix")

    @full.handle()
    async def handle_full():
        seen.append("full")

    @keyword.handle()
    async def handle_keyword():
        seen.append("keyword")
"""


async def post(app, path, body, headers=()):
    """Send one ASGI POST request and collect the JSON response."""
    responses = []

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        responses.append(message)

    await app({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "POST", "scheme": "https", "path": path, "root_path": "",
        "query_string": b"", "headers": list(headers),
    }, receive, send)
    return responses[0]["status"], json.loads(responses[1]["body"])


class SuperBotTest(unittest.IsolatedAsyncioTestCase):
    async def test_adapter(self):
        with patch.dict(os.environ, {
            "QQBOT_APP_ID": "app-id", "QQBOT_APP_SECRET": "test-secret", "QQBOT_WEBHOOK_TOKEN": "dev-secret",
        }):
            superbot.init(superusers={"superbot:admin"}, command_start={"/", ""})
            superbot.init()
        adapter = superbot.get_adapter(Adapter)
        api = AsyncMock(side_effect=[{"id": "reply"}, {"id": "reply"}, {"file_info": "file"}, {"id": "image"}])
        adapter.bot.qq.request = api
        app = superbot.get_app()
        seen = []

        with TemporaryDirectory() as directory:
            plugins = Path(directory) / "local_commands"
            plugins.mkdir()
            (plugins / "matches.py").write_text(dedent(PLUGIN_SOURCE), encoding="utf-8")
            (plugins / "_helper.py").touch()
            (plugins / "nested").mkdir()
            (plugins / "nested" / "__init__.py").touch()
            with patch.object(sys, "path", [directory, *sys.path]):
                (loaded,) = superbot.load_plugins(plugins)
            self.assertEqual(loaded.module_name, "local_commands.matches")

        @on_webhook("deploy")
        async def deploy(data):
            return {"received": data}

        hello = superbot.on_command("hello", aliases={"hi"}, rule=to_me(), permission=SUPERUSER, block=True)
        prefix = superbot.on_startswith("status:", block=True)
        regex = superbot.on_regex(r"^count ([0-9]+)$", block=True)

        @hello.handle()
        async def answer(event: MessageEvent, arg: Message = CommandArg()):
            seen.append((event.group_id, event.mentioned_users(arg), arg.extract_plain_text().strip()))
            await hello.finish("ok")

        @prefix.handle()
        async def status(event: MessageEvent):
            seen.append(event.get_plaintext())

        @regex.handle()
        async def count(group: tuple = RegexGroup()):
            seen.append(group)

        async def emit(message_id, content, user="admin", kind="GROUP_AT_MESSAGE_CREATE"):
            data = {"id": message_id, "content": content}
            if kind == "C2C_MESSAGE_CREATE":
                data["author"] = {"user_openid": user}
            else:
                data.update(group_openid="group", author={"member_openid": user})
            body = json.dumps({"op": 0, "t": kind, "d": data}).encode()
            stamp = str(int(time.time())).encode()
            signature = adapter.transport.signer.sign(stamp + body).encode()
            return await post(app, "/qq/callback", body, [
                (b"x-bot-appid", b"app-id"), (b"x-signature-timestamp", stamp),
                (b"x-signature-ed25519", signature),
            ])

        async with app.router.lifespan_context(app):
            self.assertIs(superbot.get_bot("app-id"), adapter.bot)
            challenge = {"plain_token": "token", "event_ts": "123"}
            code, result = await post(app, "/qq/callback", json.dumps({"op": 13, "d": challenge}).encode(),
                                      [(b"x-bot-appid", b"app-id")])
            self.assertEqual(code, 200)
            self.assertTrue(adapter.transport.signer.verify(b"123token", result["signature"]))
            self.assertEqual(await emit("one", "<@app-id> /hi World <@someone>"), (200, {"op": 12}))
            await emit("one", "<@app-id> /hi World <@someone>")
            await emit("two", "<@app-id> /hi World", user="visitor")
            await emit("three", "/hi World", kind="GROUP_MESSAGE_CREATE")
            await emit("four", "hello private", kind="C2C_MESSAGE_CREATE")
            await emit("five", "status:ok", kind="GROUP_MESSAGE_CREATE")
            await emit("six", "count 7", kind="GROUP_MESSAGE_CREATE")
            await emit("seven", "<@someone> /hi skipped")
            self.assertEqual(seen, [("group", ["someone"], "World"), (None, [], "private"), "status:ok", ("7",)])
            await emit("shell", '/echo --name "两 个字"', kind="C2C_MESSAGE_CREATE")
            await emit("grouped", "/admin.info", kind="C2C_MESSAGE_CREATE")
            await emit("suffix", "大家晚安", kind="C2C_MESSAGE_CREATE")
            await emit("full", "help", kind="C2C_MESSAGE_CREATE")
            await emit("full-miss", "some help", kind="C2C_MESSAGE_CREATE")
            await emit("keyword", "有更新吗", kind="C2C_MESSAGE_CREATE")
            await emit("query-miss", "查询2123", kind="C2C_MESSAGE_CREATE")
            await emit("alias-miss", "/lookup2123", kind="C2C_MESSAGE_CREATE")
            await emit("query-space", "查询 2123", kind="C2C_MESSAGE_CREATE")
            await emit("query-no-arg", "/查询", kind="C2C_MESSAGE_CREATE")
            await emit("flexible-compact", "定位11", kind="C2C_MESSAGE_CREATE")
            await emit("flexible-spaced", "定位 22", kind="C2C_MESSAGE_CREATE")
            self.assertEqual(loaded.module.seen, [
                ("两 个字", ["--name", "两 个字"]), "grouped", "suffix", "full", "keyword",
                "2123", "", "11", "22",
            ])
            self.assertEqual(api.await_args_list[0].args, ("POST", "/v2/groups/group/messages"))
            self.assertEqual(api.await_args_list[1].args, ("POST", "/v2/users/admin/messages"))
            self.assertEqual(api.await_args_list[0].kwargs["json_body"],
                             {"msg_type": 0, "msg_id": "one", "msg_seq": 1, "content": "ok"})
            self.assertEqual(await post(app, "/webhooks/deploy", b'{"ref":"main"}'),
                             (401, {"detail": "Invalid webhook credentials"}))
            auth = [(b"authorization", b"Bearer dev-secret")]
            self.assertEqual(await post(app, "/webhooks/deploy", b'{"ref":"main"}', auth),
                             (200, {"received": {"ref": "main"}}))
            self.assertEqual((await post(app, "/qq/callback", b"{}", auth))[0], 401)
            self.assertEqual((await post(app, "/webhooks/unknown", b"{}", auth))[0], 404)
            with self.assertRaises(ApiNotAvailable):
                await adapter.bot.call_api("get_friend_list")
            result = await adapter.bot.call_api("send_group_msg", group_id="group", msg_id="one",
                                                message=[{"type": "image", "data": {"file": "base64://cG5n"}}])
            self.assertEqual(result["message_id"], "image")
            self.assertEqual(api.await_args_list[2].kwargs["json_body"]["file_name"], "image.png")
            self.assertEqual(api.await_args_list[2].args, ("POST", "/v2/groups/group/files"))
            self.assertEqual(api.await_args_list[3].kwargs["json_body"]["media"], {"file_info": "file"})
