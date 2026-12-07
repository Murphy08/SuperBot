"""本模块实现事件响应器的创建与运行，并提供一些快捷方法来帮助用户更好的与机器人进行对话。

FrontMatter:
    mdx:
        format: md
    sidebar_position: 3
    description: superbot.matcher 模块
"""

from superbot.internal.matcher import DEFAULT_PROVIDER_CLASS as DEFAULT_PROVIDER_CLASS
from superbot.internal.matcher import Matcher as Matcher
from superbot.internal.matcher import MatcherManager as MatcherManager
from superbot.internal.matcher import MatcherProvider as MatcherProvider
from superbot.internal.matcher import MatcherSource as MatcherSource
from superbot.internal.matcher import current_bot as current_bot
from superbot.internal.matcher import current_event as current_event
from superbot.internal.matcher import current_handler as current_handler
from superbot.internal.matcher import current_matcher as current_matcher
from superbot.internal.matcher import matchers as matchers

__autodoc__ = {
    "Matcher": True,
    "matchers": True,
    "MatcherManager": True,
    "MatcherProvider": True,
    "DEFAULT_PROVIDER_CLASS": True,
}
