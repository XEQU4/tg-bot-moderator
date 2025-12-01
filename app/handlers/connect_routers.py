from aiogram import Dispatcher

from app.handlers.admin.owner import owner_basics_handling
from app.handlers.admin.owner.callback_admins import admin_add, admin_del
from app.handlers.admin import admin_basics_handling


async def connect_routers(dp: Dispatcher) -> None:
    """
    Include all routers into the dispatcher.

    :param dp: The Dispatcher instance to register handlers to.
    """
    # Owner routers
    dp.include_router(owner_basics_handling.router)
    dp.include_router(admin_add.router)
    dp.include_router(admin_del.router)

    # Admin routers
    dp.include_router(admin_basics_handling.router)
