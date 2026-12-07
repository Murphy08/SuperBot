"""本模块定义了协议适配基类，各协议请继承以下基类。

使用 {ref}`superbot.drivers.Driver.register_adapter` 注册适配器。

FrontMatter:
    mdx:
        format: md
    sidebar_position: 0
    description: superbot.adapters 模块
"""

from superbot.internal.adapter import Adapter as Adapter
from superbot.internal.adapter import Bot as Bot
from superbot.internal.adapter import Event as Event
from superbot.internal.adapter import Message as Message
from superbot.internal.adapter import MessageSegment as MessageSegment
from superbot.internal.adapter import MessageTemplate as MessageTemplate

__autodoc__ = {
    "Bot": True,
    "Event": True,
    "Adapter": True,
    "Message": True,
    "Message.__getitem__": True,
    "Message.__contains__": True,
    "Message._construct": True,
    "MessageSegment": True,
    "MessageSegment.__str__": True,
    "MessageSegment.__add__": True,
    "MessageTemplate": True,
}
