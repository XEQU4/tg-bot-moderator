import re

from aiogram.types import Message


URL_RE = re.compile(r"https?://\S+")


def _media(message: Message):
    """Returns (type, description, media object) for the first supported media in the message."""
    if message.photo:
        return "photo", "Фото", message.photo[-1]
    if message.video:
        return "video", "Видео", message.video
    if message.sticker:
        return "sticker", "Стикер", message.sticker
    # Telegram sends GIFs as an animation together with a document; the animation wins.
    if message.animation:
        return "gif", "Гифка", message.animation
    if message.voice:
        return "voice", "Голосовое сообщение", message.voice
    if message.document:
        return "document", "Документ", message.document
    return None, None, None


def check_message_type(message: Message) -> tuple[str | None, str | None, str | None]:
    """
    Определяет тип сообщения, описание и file_unique_id (если есть).

    file_unique_id одинаков для одного и того же файла в любых сообщениях, в отличие от file_id,
    поэтому сравнение идёт по нему.

    :param message: объект aiogram Message
    :return: (type, description, file_unique_id)
    """
    msg_type, description, media = _media(message)
    if media is not None:
        return msg_type, description, media.file_unique_id
    if message.text:
        return "text", "Текст", None
    return None, None, None


def media_file_id(message: Message) -> str | None:
    """file_id of the message media, or None for text-only messages."""
    _, _, media = _media(message)
    return media.file_id if media is not None else None


def get_russian_msg_type(type_: str) -> str:
    """
    Переводит тип сообщения бана на русский с английского

    :param type_: тип сообщения бана
    :return: строка на русском
    """
    if type_ == "photo":
        return "Фото"
    elif type_ == "video":
        return "Видео"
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


def parse_message(message: Message) -> tuple[list[dict], list[str]]:
    """
    Разбирает сообщение админа на элементы, которые можно добавить в бан.

    :return: (элементы, ссылки). Медиа-элемент содержит file_id (чтобы потом показать файл)
             и file_unique_id (по нему идёт сравнение).
    """
    items = []

    msg_type, _, media = _media(message)
    if media is not None:
        items.append({
            "type": msg_type,
            "match_type": "file_id",
            "pattern": media.file_id,
            "file_unique_id": media.file_unique_id,
        })

    if message.caption:
        items.append({"type": "text_caption", "text": message.caption})
    if message.text:
        items.append({"type": "text_full", "text": message.text})

    return items, extract_links(message)


def get_russian_msg_match_type(type_: str) -> str:
    """
    Переводит тип проверки сообщения бана на русский с английского

    :param type_: тип проверки сообщения бана
    :return: строка на русском
    """
    if type_ == "exact":
        return "Полное совпадение (текст)"
    elif type_ == "substring":
        return "Текст бана как часть сообщения"
    elif type_ == "link":
        return "Ссылка внутри сообщения"
    else:
        return "По файлу (Telegram ID файла)"


def extract_links(message: Message) -> list[str]:
    """
    Достаёт все ссылки из текста и подписи сообщения: и обычные (https://...),
    и скрытые за текстом (text_link).
    """
    links = []
    for text, entities in ((message.text, message.entities), (message.caption, message.caption_entities)):
        for entity in entities or []:
            if entity.type == "text_link" and entity.url:
                links.append(entity.url)
            elif entity.type == "url" and text:
                links.append(entity.extract_from(text))
        if text:
            links += URL_RE.findall(text)
    # Убираем повторы, сохраняя порядок
    return list(dict.fromkeys(links))
