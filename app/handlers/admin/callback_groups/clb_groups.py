import contextlib
import logging

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.db.methods.groups import get_all_group_ids_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.keybords.admin_ikb import IKB
from app.utils.browsing import get_browsing_list
from app.utils.text import edit_text
from app.utils.sticker import del_sticker

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data.in_({'groups', 'now_groups', 'next_groups'}))
async def clb_groups(query_message: CallbackQuery | Message, state: FSMContext) -> None:
    user_id = query_message.from_user.id

    is_callback = isinstance(query_message, CallbackQuery)
    action = query_message.data if is_callback else None

    if is_callback:
        log.info(f"[HANDLER:groups] user={user_id} action={action}")
    else:
        log.info(f"[HANDLER:groups] user={user_id} text={query_message.text}")

    data = await state.get_data()
    groups = []

    await bot.send_chat_action(user_id, 'typing')

    # загружаем список групп бота из стейта если листается now/next
    if isinstance(query_message, CallbackQuery) and query_message.data in ('now_groups', 'next_groups'):
        groups = data.get('groups_list', [])
        log.debug(f"[HANDLER:groups] using state groups_list, count={len(groups)}")

    # если пусто — грузим заново
    if not groups:
        group_ids = await get_all_group_ids_from_db()
        log.debug(f"[HANDLER:groups] found {len(group_ids)} user_ids={group_ids}")

        log.debug("[HANDLER:groups] loading fresh user info from Telegram API")
        for group_id in group_ids:
            try:
                group_data = await bot.get_chat(group_id)
                title = group_data.title
            except TelegramBadRequest:
                log.warning(f"[HANDLER:groups] cannot fetch name for user_id={user_id}")
                title = "–"

            groups.append({"group_id": group_id, "title": title})

        await state.update_data(groups_list=groups)
        log.debug(f"[HANDLER:groups] groups_list saved to state, count={len(groups)}")

    # пагинация
    groups = await get_browsing_list(query_message, state, groups, 'groups')
    text = "Список групп где включен бот"
    markup = await IKB.groups_menu(groups=groups)

    log.debug("[HANDLER:groups] sending group list page")

    await edit_text(query_message=query_message, text=text, markup=markup, handler='groups')


@router.callback_query(F.data == 'back_to_groups_menu')
async def clb_back_to_groups_menu(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:back_to_groups_menu] user={query.from_user.id}")

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    log.debug(f"[HANDLER:back_to_groups_menu] deleting {len(cancel_messages)} temp messages")

    for msg_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=msg_id)

    cancel_text = data.get('cancel_text')
    if cancel_text:
        log.debug("[HANDLER:back_to_groups_menu] sending cancel_text")
        await bot.send_message(query.message.chat.id, cancel_text)

    await state.clear()
    log.debug("[HANDLER:back_to_groups_menu] state cleared")

    await clb_groups(query, state)


@router.callback_query(F.data.in_({'groups_help'}))
async def clb_groups_help(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:groups_help] user={query.from_user.id}")

    await del_sticker(query, state)

    text = (
        "Здесь у вас есть список всех групп где бот включен. Он будет работать если только у него есть <b>права "
        "администратора на удаление чужих сообщений и на ограничение пользователей на отправку сообщений</b>.\n\n"
        "Бот будет проверять <b>каждое</b> сообщение отправляемые в группы. При проверке, сперва проверяется "
        "пользователь, админ он или нет. Если нет, то проверяется сам пользователь, есть ли он в базе данных или нет. "
        "Если есть, то сообщение удаляется, и пользователь ограничивается во всех группах на отправку сообщений. "
        "Если его нет в базе данных, то сообщение проверяется. Если он удовлетворяет сообщения бана или "
        "регулярным выражениям, то уже применяются действия."
    )
    markup = await IKB.back_to_clb_menu('groups')

    await edit_text(query_message=query, text=text, markup=markup, handler='groups')
