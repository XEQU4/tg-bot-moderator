import logging

from aiogram import Router, F
from aiogram.types import CallbackQuery

from app.filters.chat_filters import IsOwnerOrAdmin

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data == 'pass')
async def clb_pass(query: CallbackQuery) -> None:
    log.debug(f"[handler pass] user={query.from_user.id}")
    await query.answer()
