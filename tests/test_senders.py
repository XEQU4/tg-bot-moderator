"""Who gets moderated: regular members and anyone writing "as a channel", but not the group itself or its channel."""
import asyncio
import datetime

from aiogram.types import Message

from app.handlers import delete_messages
from app.utils import user as user_utils

GROUP = -1001


class FakeBot:
    def __init__(self):
        self.calls = []

    async def restrict_chat_member(self, chat_id, user_id, permissions):
        self.calls.append(("restrict", chat_id, user_id, permissions.can_send_messages))

    async def ban_chat_sender_chat(self, chat_id, sender_chat_id):
        self.calls.append(("ban_channel", chat_id, sender_chat_id))

    async def unban_chat_sender_chat(self, chat_id, sender_chat_id):
        self.calls.append(("unban_channel", chat_id, sender_chat_id))


def message(**fields) -> Message:
    return Message.model_validate({
        "message_id": 5,
        "date": datetime.datetime.now(),
        "chat": {"id": GROUP, "type": "supergroup"},
        "from": {"id": 10, "is_bot": False, "first_name": "User"},
        "text": "hello",
        **fields,
    })


CHANNEL_BOT = {"id": 136817688, "is_bot": True, "first_name": "Channel"}


def checked_senders(monkeypatch, msg: Message) -> list[int]:
    checked = []

    async def remember(user_id, chat_id, message_id):
        pass

    async def check(user_id, bot, message):
        checked.append(user_id)

    monkeypatch.setattr(delete_messages, "remember_message", remember)
    monkeypatch.setattr(delete_messages, "check_message_and_doit", check)
    asyncio.run(delete_messages.group_message_handler(msg))
    return checked


def test_regular_member_is_checked(monkeypatch):
    assert checked_senders(monkeypatch, message()) == [10]


def test_writing_as_a_channel_does_not_skip_moderation(monkeypatch):
    msg = message(**{"from": CHANNEL_BOT, "sender_chat": {"id": -100777, "type": "channel", "title": "Spam"}})
    assert checked_senders(monkeypatch, msg) == [-100777]


def test_anonymous_admin_linked_channel_and_bots_are_skipped(monkeypatch):
    anonymous = message(sender_chat={"id": GROUP, "type": "supergroup", "title": "Group"})
    linked = message(**{"from": CHANNEL_BOT, "is_automatic_forward": True,
                        "sender_chat": {"id": -100555, "type": "channel", "title": "Our channel"}})
    other_bot = message(**{"from": {"id": 99, "is_bot": True, "first_name": "Bot"}})
    for msg in (anonymous, linked, other_bot):
        assert checked_senders(monkeypatch, msg) == []


def test_channels_are_banned_as_senders_and_users_are_muted():
    bot = FakeBot()
    asyncio.run(user_utils.mute(bot, GROUP, 10))
    asyncio.run(user_utils.mute(bot, GROUP, -100777))
    asyncio.run(user_utils.unmute(bot, GROUP, -100777))
    asyncio.run(user_utils.unmute(bot, GROUP, 10))
    assert bot.calls == [
        ("restrict", GROUP, 10, False),
        ("ban_channel", GROUP, -100777),
        ("unban_channel", GROUP, -100777),
        ("restrict", GROUP, 10, True),
    ]
