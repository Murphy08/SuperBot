"""Public API for writing SuperBot plugins with QQPyBot-SDK."""

from nonebot import (
    CommandGroup as CommandGroup,
    MatcherGroup as MatcherGroup,
    get_adapter as get_adapter,
    get_adapters as get_adapters,
    get_app as get_app,
    get_bot as get_bot,
    get_bots as get_bots,
    get_driver as get_driver,
    get_plugin_config as get_plugin_config,
    init as _init,
    load_plugin as load_plugin,
    load_plugins as load_plugins,
    logger as logger,
    on as on,
    on_command as on_command,
    on_endswith as on_endswith,
    on_fullmatch as on_fullmatch,
    on_keyword as on_keyword,
    on_message as on_message,
    on_metaevent as on_metaevent,
    on_notice as on_notice,
    on_regex as on_regex,
    on_request as on_request,
    on_shell_command as on_shell_command,
    on_startswith as on_startswith,
    on_type as on_type,
    params as params,
    permission as permission,
    require as require,
    rule as rule,
    run as run,
)
from nonebot.exception import ApiNotAvailable as ApiNotAvailable
from nonebot.matcher import Matcher as Matcher
from nonebot.message import (
    event_postprocessor as event_postprocessor,
    event_preprocessor as event_preprocessor,
    run_postprocessor as run_postprocessor,
    run_preprocessor as run_preprocessor,
)
from nonebot.params import (
    CommandArg as CommandArg,
    Depends as Depends,
    RegexDict as RegexDict,
    RegexGroup as RegexGroup,
)
from nonebot.permission import SUPERUSER as SUPERUSER
from nonebot.plugin import PluginMetadata as PluginMetadata
from nonebot.rule import to_me as to_me

from ..client import QQAPIError as QQAPIError
from .adapter import Adapter as Adapter
from .adapter import Bot as Bot
from .event import Event as Event
from .event import MessageEvent as MessageEvent
from .message import Message as Message
from .message import MessageSegment as MessageSegment


def init(*, driver: str = "~fastapi", **settings) -> None:
    """Initialize the runtime and register the official QQ adapter before loading plugins."""
    _init(driver=driver, **settings)
    if Adapter.get_name() not in get_adapters():
        get_driver().register_adapter(Adapter)
