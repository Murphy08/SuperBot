"""Demonstrate a QQ command with native NoneBot argument injection."""

from nonebot import on_command
from nonebot.params import CommandArg
from nonebot.rule import to_me

from qqpybot.nonebot import Message

hello = on_command("你好", aliases={"hi"}, rule=to_me(), block=True)


@hello.handle()
async def handle_hello(args: Message = CommandArg()) -> None:
    """Send a greeting using the command argument as the name."""
    await hello.finish(f"你好，{args.extract_plain_text().strip() or '朋友'}！")
