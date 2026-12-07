"""Provide OneBot-style text, mention and image segments for SuperBot."""

import re
from base64 import b64encode
from collections.abc import Iterable

from superbot.adapters import Message as BaseMessage
from superbot.adapters import MessageSegment as BaseMessageSegment

MENTION = re.compile(r"<@!?([A-Za-z0-9_-]+)>")


class MessageSegment(BaseMessageSegment["Message"]):
    """A text, at or image segment with OneBot 11 field names."""

    @classmethod
    def get_message_class(cls) -> type["Message"]:
        return Message

    def __str__(self) -> str:
        if self.is_text():
            return self.data["text"]
        if self.type == "at":
            return f'<@{self.data["qq"]}>'
        return f"[{self.type}]"

    def is_text(self) -> bool:
        return self.type == "text"

    @classmethod
    def text(cls, text: str) -> "MessageSegment":
        """Build a plain text segment."""
        return cls("text", {"text": text})

    @classmethod
    def at(cls, user_id: str) -> "MessageSegment":
        """Build a mention segment from a QQ OpenID."""
        return cls("at", {"qq": str(user_id)})

    @classmethod
    def image(cls, file: str | bytes, *, file_name: str = "image.png") -> "MessageSegment":
        """Build an image segment from a public URL, base64 URI or raw bytes."""
        if isinstance(file, bytes):
            file = "base64://" + b64encode(file).decode("ascii")
        return cls("image", {"file": file, "file_name": file_name})


class Message(BaseMessage[MessageSegment]):
    """A SuperBot message using typed segments."""

    @classmethod
    def get_segment_class(cls) -> type[MessageSegment]:
        return MessageSegment

    @classmethod
    def _construct(cls, value: str) -> Iterable[MessageSegment]:
        yield MessageSegment.text(value)

    @classmethod
    def from_qq(cls, text: str) -> "Message":
        """Translate QQ mention markup while preserving adjacent text."""
        message = cls()
        offset = 0
        for match in MENTION.finditer(text):
            if match.start() > offset:
                message.append(MessageSegment.text(text[offset:match.start()]))
            message.append(MessageSegment.at(match[1]))
            offset = match.end()
        if offset < len(text) or not message:
            message.append(MessageSegment.text(text[offset:]))
        return message
