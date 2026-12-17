import asyncio
import datetime

from aiogram import Dispatcher
from aiogram.types import Message

from app.utils.check import check_message_type, extract_links, media_file_id, parse_message


def make_message(**fields) -> Message:
    return Message.model_validate({
        "message_id": 1,
        "date": datetime.datetime.now(),
        "chat": {"id": -1001, "type": "supergroup"},
        "from": {"id": 10, "is_bot": False, "first_name": "User"},
        **fields,
    })


PHOTO = [{"file_id": "small-id", "file_unique_id": "small-uid", "width": 90, "height": 90},
         {"file_id": "big-id", "file_unique_id": "big-uid", "width": 800, "height": 800}]


def test_plain_and_hidden_links_are_extracted():
    text = "Join https://spam.example/x now and see docs"
    message = make_message(
        text=text,
        entities=[
            {"type": "url", "offset": 5, "length": 22},
            {"type": "text_link", "offset": 40, "length": 4, "url": "https://hidden.example/"},
        ],
    )
    assert extract_links(message) == ["https://spam.example/x", "https://hidden.example/"]


def test_caption_links_are_extracted():
    message = make_message(photo=PHOTO, caption="see https://a.example")
    assert extract_links(message) == ["https://a.example"]


def test_media_is_identified_by_file_unique_id():
    message = make_message(photo=PHOTO, caption="hello")
    assert check_message_type(message) == ("photo", "Фото", "big-uid")
    assert media_file_id(message) == "big-id"


def test_text_and_unsupported_messages():
    assert check_message_type(make_message(text="hi")) == ("text", "Текст", None)
    poll = make_message(poll={
        "id": "1", "question": "Q?", "options": [{"text": "a", "voter_count": 0}],
        "total_voter_count": 0, "is_closed": False, "is_anonymous": True, "type": "regular",
        "allows_multiple_answers": False,
    })
    assert check_message_type(poll) == (None, None, None)


def test_parse_message_offers_media_caption_and_links():
    items, links = parse_message(make_message(photo=PHOTO, caption="buy at https://shop.example"))
    assert items[0] == {"type": "photo", "match_type": "file_id", "pattern": "big-id", "file_unique_id": "big-uid"}
    assert items[1] == {"type": "text_caption", "text": "buy at https://shop.example"}
    assert links == ["https://shop.example"]


def test_config_parses_id_lists():
    from app.config import _parse_ids, config

    assert config.OWNER == 1
    assert config.ADMINS == [2, 3]
    assert _parse_ids("1/2, 3") == [1, 2, 3]
    assert _parse_ids("") == []
    assert all("/" not in command.command for command in config.DEFAULT_BOT_COMMANDS)


def test_delete_confirmation_button_matches_its_handler():
    from app.keyboards.admin_ikb import IKB

    markup = asyncio.run(IKB.message_del_wait_menu(5))
    assert markup.inline_keyboard[0][1].callback_data == "message_del-5"


def test_all_routers_connect():
    from app.handlers.connect_routers import connect_routers

    dp = Dispatcher()
    asyncio.run(connect_routers(dp))
    assert len(dp.sub_routers) == 19
