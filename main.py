"""Run the SDK's SuperBot example with credentials from .env."""

from qqpybot import superbot

superbot.init()
superbot.load_plugin("examples.hello_plugin")
app = superbot.get_app()

if __name__ == "__main__":
    superbot.run()
