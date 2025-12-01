from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def cut_name(name: str, limit: int = 16) -> str:
    return name if len(name) <= limit else name[:limit] + "…"


class IKB:
    """
    Class with inline keyboard functions for admins.
    """

    @staticmethod
    async def start_menu(is_owner: bool) -> InlineKeyboardMarkup:
        """
        Build the main admin menu.
        Includes extra options if the user is the owner.

        :param is_owner: whether the user has owner rights
        """

        keyboard = [
            [
                InlineKeyboardButton(text='📇 Пользователи', callback_data='users'),
            ],
            [
                InlineKeyboardButton(text='📝 Сообщения', callback_data='messages'),
            ],
            [
                InlineKeyboardButton(text='🔖 Регулярки', callback_data='regexes'),
            ],
            [
                InlineKeyboardButton(text='🗃 Группы', callback_data='groups'),
            ],
        ]

        if is_owner:
            keyboard.append(
                [
                    InlineKeyboardButton(text='🪪 Админы', callback_data='admins'),
                ]
            )

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )

    @staticmethod
    async def admins_menu(admins: list[dict]) -> InlineKeyboardMarkup:
        """
        Build a paginated list of admins with delete buttons.

        :param admins: list of admin entries from DB
        """

        keyboard = [
            [
                InlineKeyboardButton(text=str(admin['user_id']), callback_data='pass'),
                InlineKeyboardButton(text=str(cut_name(admin["first_name"], 20)), callback_data='pass'),
                InlineKeyboardButton(text='🗑', callback_data=f'admin_del-main:{admin['user_id']}')
            ]
            for admin in admins
        ]

        keyboard.insert(0, [
            InlineKeyboardButton(text=f'🆔 ID', callback_data='pass'),
            InlineKeyboardButton(text=f'🕵🏻‍♂️ Имя', callback_data='pass'),
            InlineKeyboardButton(text='🗑 Уволить', callback_data='pass')
        ])

        keyboard.append(
            [
                InlineKeyboardButton(text='◀️', callback_data='now_admins'),
                InlineKeyboardButton(text='➕', callback_data='admin_add'),
                InlineKeyboardButton(text='▶️', callback_data='next_admins'),
            ]
        )
        keyboard.append(
            [
                InlineKeyboardButton(text='🏠 В меню', callback_data='back_to_main_menu'),
            ]
        )

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )

    @staticmethod
    async def admin_add_menu() -> InlineKeyboardMarkup:
        """
        Build menu for adding a new admin.
        """

        keyboard = [
            [
                InlineKeyboardButton(text='🔗 Получить ID админа', url='https://t.me/username_to_id_bot'),
            ],
            [
                InlineKeyboardButton(text='◀️', callback_data='back_to_admins_menu'),
            ]
        ]

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )

    @staticmethod
    async def admin_add_wait_menu(admin_id: int | str) -> InlineKeyboardMarkup:
        """
        Confirmation keyboard before adding a new admin.

        :param admin_id: ID of the future admin
        """

        keyboard = [
            [
                InlineKeyboardButton(text='🚫 Отменить', callback_data='back_to_admins_menu'),
                InlineKeyboardButton(text='✅ Подтвердить', callback_data=f'admin_add-{admin_id}'),
            ]
        ]

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )

    @staticmethod
    async def admin_del_wait_menu(admin_id: int | str) -> InlineKeyboardMarkup:
        """
        Confirmation keyboard before removing an admin.

        :param admin_id: admin ID to remove
        """

        keyboard = [
            [
                InlineKeyboardButton(text='🚫 Отменить', callback_data='back_to_admins_menu'),
                InlineKeyboardButton(text='🗑 Уволить', callback_data=f'admin_del-{admin_id}'),
            ]
        ]

        return InlineKeyboardMarkup(
            inline_keyboard=keyboard,
        )
