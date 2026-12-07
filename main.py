"""Run the SDK's NoneBot example with credentials from .env."""

import nonebot

from qqpybot.nonebot import Adapter

nonebot.init(driver="~fastapi")
nonebot.get_driver().register_adapter(Adapter)
nonebot.load_plugin("examples.hello_plugin")
app = nonebot.get_app()

if __name__ == "__main__":
    nonebot.run()
