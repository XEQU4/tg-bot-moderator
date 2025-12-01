from aiogram.types import Message


def check_message_type(message: Message) -> tuple[str, str, str | None]:
    """
    Определяет тип сообщения, описание и file_unique_id (если есть).

    :param message: объект aiogram Message
    :return: (type, description, file_unique_id)
    """
    if message.photo:
        return "photo", "Фото материал", message.photo[-1].file_unique_id
    elif message.video:
        return "video", "Видео материал", message.video.file_unique_id
    elif message.sticker:
        return "sticker", "Стикер", message.sticker.file_unique_id
    elif message.animation:
        return "gif", "Гифка", message.animation.file_unique_id
    elif message.voice:
        return "voice", "Голосовое сообщение", message.voice.file_unique_id
    elif message.document:
        return "document", "Документ", message.document.file_unique_id
    else:
        return "text", "Текст", None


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
