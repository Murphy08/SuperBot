"""Verify the asynchronous QQ client's connection lifecycle and REST error format."""

import asyncio
import unittest
from unittest.mock import AsyncMock

from aiohttp import web

from superbot.qq import QQAPIError, QQClient


class ClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_async_requests_and_token_cache(self):
        async def echo(request):
            self.assertEqual(request.headers["Authorization"], "QQBot token")
            self.assertEqual(request.headers["X-Union-Appid"], "demo")
            return web.json_response({"query": request.query["channel"], "body": await request.json()})

        async def rejected(request):
            return web.json_response({"code": 1234}, status=403, headers={"X-Tps-Trace-ID": "trace"})

        async def redirect(request):
            raise web.HTTPFound("/denied")

        app = web.Application()
        app.router.add_post("/echo", echo)
        app.router.add_get("/denied", rejected)
        app.router.add_get("/redirect", redirect)
        runner = web.AppRunner(app)
        await runner.setup()
        client = QQClient("demo", "secret")
        try:
            site = web.TCPSite(runner, "127.0.0.1", 0)
            await site.start()
            client._base = f"http://127.0.0.1:{runner.addresses[0][1]}"
            send = client._send

            async def fake_token(method, url, **kwargs):
                if url == "https://bots.qq.com/app/getAppAccessToken":
                    return {"access_token": "token", "expires_in": 600}
                return await send(method, url, **kwargs)

            client._send = AsyncMock(side_effect=fake_token)
            self.assertEqual(await asyncio.gather(client.access_token(), client.access_token()), ["token", "token"])
            client._send.assert_awaited_once()
            result = await client.request("POST", "/echo", query={"channel": "test"}, json_body={"x": 1})
            self.assertEqual(result, {"query": "test", "body": {"x": 1}})
            with self.assertRaises(QQAPIError) as denied:
                await client.request("GET", "/denied")
            self.assertEqual((denied.exception.status, denied.exception.code, denied.exception.trace_id), (403, 1234, "trace"))
            with self.assertRaises(QQAPIError) as redirected:
                await client.request("GET", "/redirect")
            self.assertEqual(redirected.exception.status, 302)
        finally:
            await client.close()
            await runner.cleanup()
        self.assertTrue(client._session.closed)
