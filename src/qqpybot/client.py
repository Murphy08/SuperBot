"""QQ REST API 客户端，缓存访问凭证，并对请求错误暴露业务码。"""

import asyncio
import json
import string
import time
from importlib.resources import files
from urllib.parse import quote, urlsplit

import aiohttp

CATALOG = json.loads(files(__package__).joinpath("catalog.json").read_text(encoding="utf-8"))


class QQAPIError(RuntimeError):
    """QQ REST 接口拒绝请求时返回的状态码、业务码与 Trace ID。"""

    def __init__(self, status: int, code, trace_id: str | None):
        self.status, self.code, self.trace_id = status, code, trace_id
        super().__init__(f"QQ API returned HTTP {status}, code={code}, trace_id={trace_id}")


class QQClient:
    """使用 QQBot Access Token 调用官方群、私聊和频道接口。"""

    def __init__(self, app_id: str, app_secret: str, *, sandbox=False, timeout=10):
        if not app_id or not app_secret:
            raise ValueError("QQ App ID and App Secret are required")
        self.app_id = app_id
        self._secret = app_secret
        self._timeout = timeout
        self._base = "https://sandbox.api.sgroup.qq.com" if sandbox else "https://api.sgroup.qq.com"
        self._token = ""
        self._expires = 0.0
        self._token_lock = asyncio.Lock()
        self._session: aiohttp.ClientSession | None = None

    async def close(self) -> None:
        """关闭共享 HTTP 会话。"""
        if self._session is not None:
            await self._session.close()

    async def _send(self, method, url, *, query=None, json_body=None, headers=None):
        """复用 aiohttp 连接池，并保留 QQ 错误的诊断信息。"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self._timeout))
        async with self._session.request(
            method, url, params=query, json=json_body, headers=headers, allow_redirects=False,
        ) as response:
            data = await response.read()
            try:
                result = json.loads(data) if data else None
            except (ValueError, UnicodeError):
                if 200 <= response.status < 300:
                    raise QQAPIError(response.status, None, response.headers.get("X-Tps-Trace-ID")) from None
                result = None
            if not 200 <= response.status < 300:
                code = result.get("code") if isinstance(result, dict) else None
                raise QQAPIError(response.status, code, response.headers.get("X-Tps-Trace-ID"))
            return result

    async def access_token(self) -> str:
        """获取或复用访问凭证，并在接近过期时自动刷新。"""
        async with self._token_lock:
            if time.monotonic() < self._expires:
                return self._token
            result = await self._send(
                "POST", "https://bots.qq.com/app/getAppAccessToken",
                json_body={"appId": self.app_id, "clientSecret": self._secret},
            )
            try:
                token = result["access_token"]
                expires_in = int(result["expires_in"])
                if not isinstance(token, str) or not token or expires_in <= 0:
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                raise QQAPIError(200, result.get("code") if isinstance(result, dict) else None, None) from None
            self._token = token
            self._expires = time.monotonic() + max(0, expires_in - 30)
            return token

    async def request(self, method: str, path: str, *, query=None, json_body=None):
        """调用相对路径的 QQ API，可用于上线后新增的接口。"""
        parts = urlsplit(path)
        if not path.startswith("/") or path.startswith("//") or parts.netloc or parts.fragment or parts.query:
            raise ValueError("Expected an API path without origin, query or fragment")
        token = await self.access_token()
        headers = {"Authorization": f"QQBot {token}", "X-Union-Appid": self.app_id}
        return await self._send(method.upper(), self._base + path, query=query, json_body=json_body, headers=headers)

    async def call(self, name: str, *, query=None, json_body=None, **path_parameters):
        """通过官方接口目录名称调用 REST API，并编码每个路径参数。"""
        api = CATALOG["apis"][name]
        expected = {field for _, field, _, _ in string.Formatter().parse(api["path"]) if field}
        if expected != path_parameters.keys():
            raise ValueError(f"{name} requires path parameters {', '.join(sorted(expected))}")
        path = api["path"].format_map({key: quote(str(value), safe="") for key, value in path_parameters.items()})
        return await self.request(api["method"], path, query=query, json_body=json_body)

    async def send_group_message(self, group_openid: str, **payload):
        """向 QQ 群主动发送或被动回复一条消息。"""
        return await self.request("POST", f"/v2/groups/{quote(group_openid, safe='')}/messages", json_body=payload)

    async def upload_group_file(self, group_openid: str, **payload):
        """上传 QQ 群富媒体，返回供发送接口使用的 file_info。"""
        return await self.request("POST", f"/v2/groups/{quote(group_openid, safe='')}/files", json_body=payload)
