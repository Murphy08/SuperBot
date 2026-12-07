"""Expose structured QQ events to SuperBot matchers."""

from datetime import datetime
from typing import Literal

from superbot.adapters import Event as BaseEvent
from pydantic import PrivateAttr

from .bot import Event as QQEvent
from .message import MENTION, Message, MessageSegment

GROUP_MESSAGES = {"GROUP_MESSAGE_CREATE", "GROUP_AT_MESSAGE_CREATE"}


class Event(BaseEvent):
    """A QQ event with its official name and original data."""

    self_id: str
    qq_type: str
    data: dict
    event_id: str | None = None

    def get_type(self) -> str:
        return "qq"

    def get_event_name(self) -> str:
        return self.qq_type

    def get_event_description(self) -> str:
        return self.event_id or self.qq_type

    def get_message(self) -> Message:
        raise ValueError("This QQ event has no message")

    def get_user_id(self) -> str:
        raise ValueError("This QQ event has no normalized user ID")

    def get_session_id(self) -> str:
        raise ValueError("This QQ event has no message session")

    def is_tome(self) -> bool:
        return False


class MessageEvent(Event):
    """A group or private message with OneBot-style fields and QQ OpenIDs."""

    post_type: Literal["message"] = "message"
    message_type: Literal["group", "private"]
    sub_type: Literal["normal", "other"]
    message_id: str
    user_id: str
    group_id: str | None = None
    raw_message: str
    time: int | None = None
    message: Message
    to_me: bool
    _bot_mention: str | None = PrivateAttr(default=None)
    _reply_seq: int = PrivateAttr(default=0)

    def get_type(self) -> str:
        return self.post_type

    def get_event_name(self) -> str:
        return f"message.{self.message_type}.{self.sub_type}"

    def get_message(self) -> Message:
        return self.message

    def get_user_id(self) -> str:
        return self.user_id

    def get_session_id(self) -> str:
        if self.group_id:
            return f"group_{self.group_id}_{self.user_id}"
        return self.user_id

    def is_tome(self) -> bool:
        return self.to_me

    def next_reply_sequence(self) -> int:
        """Allocate a sequence for multiple passive replies to this message."""
        self._reply_seq += 1
        return self._reply_seq

    def mentioned_users(self, message: Message | None = None) -> list[str]:
        """Return mentioned users, including QQ payloads with separate mention metadata."""
        message = self.message if message is None else message
        users = [str(segment.data["qq"]) for segment in message if segment.type == "at"]
        if not users and message.extract_plain_text().lstrip().startswith("@"):
            for mention in self.data.get("mentions") or []:
                if isinstance(mention, dict) and not mention.get("bot"):
                    user = mention.get("member_openid") or mention.get("id")
                    if user and user != self._bot_mention:
                        users.append(str(user))
        return users


def from_qq(event: QQEvent, self_id: str) -> Event:
    """Normalize supported message events and preserve other official payloads."""
    common = dict(self_id=self_id, qq_type=event.type, data=event.data, event_id=event.event_id)
    group = event.type in GROUP_MESSAGES
    if not group and event.type != "C2C_MESSAGE_CREATE":
        return Event(**common)
    author = event.data.get("author")
    author = author if isinstance(author, dict) else {}
    user = (author.get("member_openid") or author.get("id")) if group else author.get("user_openid")
    if not isinstance(user, str) or not user or not isinstance(event.message_id, str) or not event.message_id:
        return Event(**common)
    if group and (not isinstance(event.group_openid, str) or not event.group_openid):
        return Event(**common)

    content = event.content.strip()
    at_bot = event.type == "GROUP_AT_MESSAGE_CREATE"
    leading_mention = MENTION.match(content) if at_bot else None
    if leading_mention and leading_mention[1] != self_id:
        leading_mention = None
    if leading_mention:
        content = content[leading_mention.end():].lstrip()
    message = Message.from_qq(content)
    if not message[0].is_text():
        message.insert(0, MessageSegment.text(""))
    for attachment in event.data.get("attachments") or []:
        if not isinstance(attachment, dict):
            continue
        mime_type, url = attachment.get("content_type"), attachment.get("url")
        if isinstance(mime_type, str) and mime_type.startswith("image/") and isinstance(url, str) and url:
            message.append(MessageSegment("image", {"file": url, "url": url}))

    time = None
    timestamp = event.data.get("timestamp")
    if isinstance(timestamp, str):
        try:
            parsed = datetime.fromisoformat(timestamp)
            if parsed.tzinfo is not None:
                time = int(parsed.timestamp())
        except (ValueError, OverflowError, OSError):
            pass
    normalized = MessageEvent(
        **common,
        message_type="group" if group else "private",
        sub_type="normal" if group else "other",
        message_id=event.message_id,
        user_id=user,
        group_id=event.group_openid if group else None,
        raw_message=event.content,
        time=time,
        message=message,
        to_me=at_bot or not group,
    )
    if leading_mention:
        normalized._bot_mention = leading_mention[1]
    return normalized
