import logging
import contextlib

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.config import config
from app.db.methods.groups import add_group_to_db, get_all_group_ids_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.handlers.admin.callback_groups.clb_groups import clb_groups
from app.keyboards.admin_ikb import IKB
from app.utils.fsm import GroupAdd
from app.utils.sticker import del_sticker

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data == 'group_add')
async def clb_group_add(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"GroupAdd | owner/admin={query.from_user.id} opened group_add menu")

    await del_sticker(query, state)
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    text = (
        "📔 Отправьте Telegram ID новой группы бота. Например:\n\n"
        "-100845674856"
    )
    markup = await IKB.group_add_menu()

    msg = await query.message.edit_text(text=text, reply_markup=markup)

    await state.set_state(GroupAdd.wait_group_id)
    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)
    await state.update_data(
        query_message_id_add_group=msg.message_id,
        cancel_messages=cancel_messages
    )


@router.message(GroupAdd.wait_group_id)
async def msg_new_group_id(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get("cancel_messages", [])
    query_msg_id = data.get("query_message_id_add_group")  # type: int

    # Helper to output and exit
    async def handle_fail(text_: str):
        await message.delete()
        msg_ = await message.answer(text_)
        if msg_.message_id not in cancel_messages:
            cancel_messages.append(msg_.message_id)
        await state.update_data(cancel_messages=cancel_messages)
        return

    # Input validation
    if not message.text:
        log.warning(f"GroupAdd | empty input | from={message.from_user.id}")
        return await handle_fail("⚠️ Текст не обнаружен!")

    raw_id = message.text.strip()
    try:
        group_id = int(raw_id)
    except ValueError:
        log.warning(f"GroupAdd | non-numeric input | from={message.from_user.id} | value={message.text!r}")
        return await handle_fail("⚠️ Нужно числовое значение!")

    # A positive number is a supergroup ID without the "-100" prefix
    if group_id > 0:
        group_id = int(f"-100{group_id}")

    # Attempt fetch group
    try:
        group = await bot.get_chat(group_id)
    except TelegramBadRequest:
        log.warning(f"GroupAdd | group not found | input={message.text}")
        return await handle_fail("⚠️ Группа с таким ID не найдена!")

    # Check bot presence
    try:
        me = await bot.get_chat_member(group_id, bot.id)
    except TelegramBadRequest:
        log.warning(f"GroupAdd | bot is not a member | group_id={group_id}")
        return await handle_fail("⚠️ Бот не состоит в этой группе!")

    # Check admin
    if me.status not in ("administrator", "creator"):
        log.warning(f"GroupAdd | bot is not an admin | group_id={group_id}")
        return await handle_fail("⚠️ Бот должен быть администратором группы!")

    # Check permissions
    can_delete = me.can_delete_messages
    can_restrict = me.can_restrict_members

    if not (can_delete and can_restrict):
        log.warning(
            "GroupAdd | insufficient rights | group_id=%s | delete=%s | restrict=%s",
            group_id, can_delete, can_restrict
        )
        return await handle_fail(
            "⚠️ У бота должны быть права:\n"
            "1. Удаление сообщений\n"
            "2. Ограничение/бан участников"
        )

    # Check if already exists
    group_ids = await get_all_group_ids_from_db()
    if group.id in group_ids:
        log.info(f"GroupAdd | group already exists | group_id={group.id}")

        await message.delete()
        with contextlib.suppress(Exception):
            await bot.delete_message(message.chat.id, query_msg_id)

        for m_id in cancel_messages:
            with contextlib.suppress(Exception):
                await bot.delete_message(message.chat.id, m_id)

        text = (
            f"📔 Название группы: {group.title}\n"
            f"🆔 TG Идентификатор группы: <code>{group.id}</code>\n\n"
            f"Действие: ❌ <b>Не подключено</b>\n"
            f"Причина: <b>Данная группа уже существует в боте</b>"
        )
        await message.answer(text)
        await state.clear()
        return await clb_groups(message, state)

    # Everything OK -> waiting for confirmation
    log.info(f"GroupAdd | candidate accepted | group_id={group.id} ({group.title})")

    await message.delete()

    text = (
        f"📔 Название группы: {group.title}\n"
        f"🆔 TG Идентификатор группы: <code>{group.id}</code>\n\n"
        f"Действие: 🪑 <b>Ожидание подключения...</b>"
    )
    markup = await IKB.group_add_wait_menu(group.id)

    msg = await message.answer(text=text, reply_markup=markup)
    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)

    await state.update_data(
        cancel_messages=cancel_messages,
        new_group_title=group.title,
        cancel_text=(
            f"📔 Название группы: {group.title}\n"
            f"🆔 TG Идентификатор группы: <code>{group.id}</code>\n\n"
            f"Действие: ❌ <b>Подключение отменено</b>\n"
            f"Причина: <b>По инициативе владельца/админа</b>"
        )
    )
    await state.set_state(GroupAdd.confirm)
    return None


@router.callback_query(GroupAdd.confirm, F.data.startswith('group_add-'))
async def msg_new_group_confirm(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])
    group_id = int(query.data.split('-', 1)[1])
    group_title = data['new_group_title']

    log.info(f"GroupAdd | confirmed | group_id={group_id} | by_owner/by_admin={query.from_user.id}")

    for cancel_message in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=cancel_message)

    if group_id not in await get_all_group_ids_from_db():
        await add_group_to_db(group_id)
    log.info(f"GroupAdd | group added to DB | group_id={group_id}")

    text = (
        f"📔 Название группы: {group_title}\n"
        f"🆔 TG Идентификатор группы: <code>{group_id}</code>\n\n"
        f"Действие: ✅ <b>Подключена новая группа</b>"
    )
    await query.message.answer(text=text)

    if group_id not in config.GROUPS:
        config.GROUPS.append(group_id)
    log.debug(f"GroupAdd | added to config.GROUPS | group_id={group_id}")

    await state.clear()
    log.debug(f"GroupAdd | returning to groups menu | by_owner/by_admin={query.from_user.id}")
    return await clb_groups(query, state)
