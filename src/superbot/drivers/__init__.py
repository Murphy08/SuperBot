"""本模块定义了驱动适配器基类。

各驱动请继承以下基类。

FrontMatter:
    mdx:
        format: md
    sidebar_position: 0
    description: superbot.drivers 模块
"""

from superbot.internal.driver import DEFAULT_TIMEOUT as DEFAULT_TIMEOUT
from superbot.internal.driver import URL as URL
from superbot.internal.driver import ASGIMixin as ASGIMixin
from superbot.internal.driver import Cookies as Cookies
from superbot.internal.driver import Driver as Driver
from superbot.internal.driver import ForwardDriver as ForwardDriver
from superbot.internal.driver import ForwardMixin as ForwardMixin
from superbot.internal.driver import HTTPClientMixin as HTTPClientMixin
from superbot.internal.driver import HTTPClientSession as HTTPClientSession
from superbot.internal.driver import HTTPServerSetup as HTTPServerSetup
from superbot.internal.driver import HTTPVersion as HTTPVersion
from superbot.internal.driver import Mixin as Mixin
from superbot.internal.driver import Request as Request
from superbot.internal.driver import Response as Response
from superbot.internal.driver import ReverseDriver as ReverseDriver
from superbot.internal.driver import ReverseMixin as ReverseMixin
from superbot.internal.driver import Timeout as Timeout
from superbot.internal.driver import WebSocket as WebSocket
from superbot.internal.driver import WebSocketClientMixin as WebSocketClientMixin
from superbot.internal.driver import WebSocketServerSetup as WebSocketServerSetup
from superbot.internal.driver import combine_driver as combine_driver

__autodoc__ = {
    "DEFAULT_TIMEOUT": True,
    "URL": True,
    "Cookies": True,
    "Request": True,
    "Response": True,
    "Timeout": True,
    "WebSocket": True,
    "HTTPVersion": True,
    "Driver": True,
    "Mixin": True,
    "ForwardMixin": True,
    "ForwardDriver": True,
    "HTTPClientMixin": True,
    "WebSocketClientMixin": True,
    "ReverseMixin": True,
    "ReverseDriver": True,
    "ASGIMixin": True,
    "combine_driver": True,
    "HTTPServerSetup": True,
    "WebSocketServerSetup": True,
}
