import html
import logging

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.db.methods.messages import add_banned_content
from app.filters.chat_filters import IsOwnerOrAdmin
from app.keyboards.admin_ikb import IKB
from app.utils.check import parse_message, get_russian_msg_type

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.message()
async def handle(message: Message, state: FSMContext):
    log.info(f"[BAN_HANDLER] user={message.from_user.id} msg_id={message.message_id} — processing incoming message")

    elements, links = parse_message(message)
    log.info(f"[BAN_HANDLER] Parsed message: media/text={len(elements)}, links={len(links)}")

    ban_items = {}

    # Media content
    for idx, item in enumerate(elements):
        if item["type"].startswith("text"):
            continue

        item_id = f"{message.message_id}_media_{idx}"
        ban_items[item_id] = item

        log.info(f"[BAN_HANDLER] Media element detected: type={item['type']} item_id={item_id}")

        caption = f"<b>Найден элемент:</b> {get_russian_msg_type(item['type'])}"

        await message.answer(
            text=caption,
            reply_markup=IKB.kb_ban_media(item_id),
        )
        # Only the first media element is offered (a message holds one media file)
        break

    # Text content
    text_items = [i for i in elements if i["type"] in ("text_full", "text_caption")]
    if text_items:
        log.info("[BAN_HANDLER] Text element detected")

        text_item = text_items[0]
        item_id = f"{message.message_id}_text"

        ban_items[item_id] = {
            "type": "text",
            "text": text_item["text"]
        }

        log.info(f"[BAN_HANDLER] Registered TEXT item_id={item_id}")

        txt = (
            "<b>Найден элемент:</b> Текст\n\n"
            "Как будет осуществляться проверка?\n"
            "1. Полное совпадение.\n"
            "2. Как часть сообщения."
        )

        await message.answer(
            text=txt,
            reply_markup=IKB.kb_ban_text(item_id),
        )

    # Links
    if links:
        item_id = f"{message.message_id}_links"
        ban_items[item_id] = {"links": links}

        log.info(f"[BAN_HANDLER] Link elements detected: count={len(links)}, item_id={item_id}")

        txt = "<b>Найден элемент:</b> Ссылки\n\n"
        for i, ln in enumerate(links, start=1):
            txt += f"{i}. {html.escape(ln)}\n"

        await message.answer(
            txt,
            reply_markup=IKB.kb_ban_links(item_id),
            parse_mode="HTML"
        )

    await state.update_data(ban_items=ban_items)
    log.info(f"[BAN_HANDLER] Stored {len(ban_items)} items in FSM state")


async def _pop_item(callback: CallbackQuery, state: FSMContext) -> dict | None:
    """Takes the item from FSM; answers "expired" if the menu was reset or the button was already used."""
    data = await state.get_data()
    ban_items = data.get("ban_items", {})
    item = ban_items.pop(callback.data.split(":", 1)[1], None)
    if item is None:
        log.warning(f"[BAN] item for {callback.data} not found in state (expired)")
        await callback.answer("Кнопка устарела. Отправьте сообщение ещё раз.", show_alert=True)
        return None
    await state.update_data(ban_items=ban_items)
    return item


@router.callback_query(F.data.startswith("ban_media:"))
async def cb_media(callback: CallbackQuery, state: FSMContext):
    log.info(f"[BAN_MEDIA] user={callback.from_user.id} clicked media ban button")

    item = await _pop_item(callback, state)
    if item is None:
        return None

    log.info(f"[BAN_MEDIA] Writing media to DB: type={item['type']} pattern={item['pattern']}")

    ban_id = await add_banned_content(
        content_type=item["type"],
        match_type="file_id",
        pattern=item["pattern"],
        added_by=callback.from_user.id,
        file_unique_id=item.get("file_unique_id"),
    )

    log.info(f"[BAN_MEDIA] Inserted into DB with id={ban_id}")

    await callback.message.edit_reply_markup()

    text = (
        f"🆔 ID сообщения бана: <code>{ban_id}</code>\n"
        f"🆔 TG ID автора: <code>{callback.from_user.id}</code>\n\n"
        f"Действие: ✅ <b>Добавлен</b>"
    )

    await callback.message.answer(
        text=text,
    )
    return None


@router.callback_query(F.data.startswith("ban_text_exact:"))
async def cb_text_exact(callback: CallbackQuery, state: FSMContext):
    log.info(f"[BAN_TEXT_EXACT] user={callback.from_user.id} clicked exact text ban")

    item = await _pop_item(callback, state)
    if item is None:
        return None

    log.info("[BAN_TEXT_EXACT] Writing exact text to DB")

    ban_id = await add_banned_content(
        content_type="text",
        match_type="exact",
        pattern=item["text"],
        added_by=callback.from_user.id
    )

    log.info(f"[BAN_TEXT_EXACT] Inserted into DB with id={ban_id}")

    await callback.message.edit_reply_markup()

    text = (
        f"🆔 ID сообщения бана: <code>{ban_id}</code>\n"
        f"🆔 TG ID автора: <code>{callback.from_user.id}</code>\n\n"
        f"Действие: ✅ <b>Добавлен</b>"
    )

    await callback.message.answer(
        text=text,
    )
    return None


@router.callback_query(F.data.startswith("ban_text_sub:"))
async def cb_text_sub(callback: CallbackQuery, state: FSMContext):
    log.info(f"[BAN_TEXT_SUB] user={callback.from_user.id} clicked substring text ban")

    item = await _pop_item(callback, state)
    if item is None:
        return None

    log.info("[BAN_TEXT_SUB] Writing substring text to DB")

    ban_id = await add_banned_content(
        content_type="text",
        match_type="substring",
        pattern=item["text"],
        added_by=callback.from_user.id
    )

    log.info(f"[BAN_TEXT_SUB] Inserted into DB with id={ban_id}")

    await callback.message.edit_reply_markup()

    text = (
        f"🆔 ID сообщения бана: <code>{ban_id}</code>\n"
        f"🆔 TG ID автора: <code>{callback.from_user.id}</code>\n\n"
        f"Действие: ✅ <b>Добавлен</b>"
    )

    await callback.message.answer(
        text=text,
    )
    return None


@router.callback_query(F.data.startswith("ban_links:"))
async def cb_links(callback: CallbackQuery, state: FSMContext):
    log.info(f"[BAN_LINKS] user={callback.from_user.id} clicked link ban button")

    item = await _pop_item(callback, state)
    if item is None:
        return None

    log.info(f"[BAN_LINKS] Writing links to DB: count={len(item['links'])}")

    for link in item["links"]:
        await add_banned_content(
            content_type="text",
            match_type="link",
            pattern=link,
            added_by=callback.from_user.id
        )

    log.info("[BAN_LINKS] All links written to DB")

    await callback.message.edit_reply_markup()

    await callback.message.answer(
        f"🆔 TG ID автора: <code>{callback.from_user.id}</code>\n\n"
        f"Действие: ✅ <b>Добавлен</b>"
    )
    return None
