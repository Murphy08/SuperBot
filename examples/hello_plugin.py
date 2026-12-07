"""Demonstrate a QQ command with SuperBot argument injection."""

from superbot import on_command
from superbot.params import CommandArg
from superbot.qq import Message
from superbot.rule import to_me


hello = on_command("你好", aliases={"hi"}, rule=to_me(), block=True)


@hello.handle()
async def handle_hello(args: Message = CommandArg()) -> None:
    """Send a greeting using the command argument as the name."""
    await hello.finish(f"你好，{args.extract_plain_text().strip() or '朋友'}！")
