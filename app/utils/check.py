import re

from aiogram.types import Message


def check_message_type(message: Message) -> tuple[str, str, str | None]:
    """
    Определяет тип сообщения, описание и file_unique_id (если есть).

    :param message: объект aiogram Message
    :return: (type, description, file_unique_id)
    """
    if message.photo:
        return "photo", "Фото материал", message.photo[-1].file_id
    elif message.video:
        return "video", "Видео материал", message.video.file_id
    elif message.sticker:
        return "sticker", "Стикер", message.sticker.file_id
    elif message.animation:
        return "gif", "Гифка", message.animation.file_id
    elif message.voice:
        return "voice", "Голосовое сообщение", message.voice.file_id
    elif message.document:
        return "document", "Документ", message.document.file_id
    elif message.text:
        return "text", "Текст", None
    return None, None, None


def get_russian_msg_type(type_: str) -> str:
    """
    Переводит тип сообщения бана на русский с английского

    :param type_: тип сообщения бана
    :return: строка на русском
    """
    if type_ == "photo":
        return "Фото материал"
    elif type_ == "video":
        return "Видео материал"
    elif type_ == "sticker":
        return "Стикер"
    elif type_ == "gif":
        return "Гифка"
    elif type_ == "voice":
        return "Голосовое сообщение"
    elif type_ == "document":
        return "Документ"
    else:
        return "Текст"


def parse_message(message: Message):
    items = []

    # Media
    if message.photo:
        items.append({
            "type": "photo",
            "match_type": "file_id",
            "pattern": message.photo[-1].file_id
        })

    if message.video:
        items.append({
            "type": "video",
            "match_type": "file_id",
            "pattern": message.video.file_id
        })

    if message.document:
        items.append({
            "type": "document",
            "match_type": "file_id",
            "pattern": message.document.file_id
        })

    if message.animation:
        items.append({
            "type": "gif",
            "match_type": "file_id",
            "pattern": message.animation.file_id
        })

    if message.voice:
        items.append({
            "type": "voice",
            "match_type": "file_id",
            "pattern": message.voice.file_id
        })

    if message.sticker:
        items.append({
            "type": "sticker",
            "match_type": "file_id",
            "pattern": message.sticker.file_id
        })

    # Caption as text
    caption_links = []
    if message.caption:
        items.append({
            "type": "text_caption",
            "text": message.caption
        })

        caption_links = re.findall(r"https?://\S+", message.caption)

    # Text
    text_links = []
    if message.text:
        items.append({
            "type": "text_full",
            "text": message.text
        })

        text_links = re.findall(r"https?://\S+", message.text)

    # Links (caption + text)
    all_links = text_links + caption_links

    return items, all_links


def get_russian_msg_match_type(type_: str) -> str:
    """
    Переводит тип проверки сообщения бана на русский с английского

    :param type_: тип проверки сообщения бана
    :return: строка на русском
    """
    if type_ == "exact":
        return "Полное совпадение (текст)"
    elif type_ == "substring":
        return "Сообщение бана как подстрока (текст)"
    elif type_ == "link":
        return "Ссылка должна быть в сообщений"
    else:
        return "По телеграмм ID файла"


def extract_links(message: Message) -> list[str]:
    """
    Достаёт все ссылки из текста и подписи сообщения.
    """
    links = []
    if message.entities:
        links += [e.url for e in message.entities if e.url]
    if message.caption_entities:
        links += [e.url for e in message.caption_entities if e.url]
    return links
