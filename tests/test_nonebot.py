"""Exercise verified QQ delivery, native matchers and the independent developer endpoint."""

import json
import os
import time
import unittest
from unittest.mock import AsyncMock, patch

import nonebot
from nonebot.exception import ApiNotAvailable
from nonebot.params import CommandArg, RegexGroup
from nonebot.permission import SUPERUSER
from nonebot.rule import to_me

from qqpybot.nonebot import Adapter, Message, MessageEvent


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


class NoneBotTest(unittest.IsolatedAsyncioTestCase):
    async def test_adapter(self):
        with patch.dict(os.environ, {
            "QQBOT_APP_ID": "app-id", "QQBOT_APP_SECRET": "test-secret", "QQBOT_WEBHOOK_TOKEN": "dev-secret",
        }):
            nonebot.init(driver="~fastapi", superusers={"qqpybot:admin"}, command_start={"/", ""})
            nonebot.get_driver().register_adapter(Adapter)
        adapter = nonebot.get_adapter(Adapter)
        api = AsyncMock(side_effect=[{"id": "reply"}, {"id": "reply"}, {"file_info": "file"}, {"id": "image"}])
        adapter.bot.qq.request = api
        app = nonebot.get_app()
        seen = []

        @adapter.webhooks.on_webhook("deploy")
        async def deploy(data):
            return {"received": data}

        hello = nonebot.on_command("hello", aliases={"hi"}, rule=to_me(), permission=SUPERUSER, block=True)
        prefix = nonebot.on_startswith("status:", block=True)
        regex = nonebot.on_regex(r"^count ([0-9]+)$", block=True)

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
            self.assertIs(nonebot.get_bot("app-id"), adapter.bot)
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
