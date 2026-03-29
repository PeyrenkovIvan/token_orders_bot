# keyboards.py
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🔍 Проверить токен"), KeyboardButton(text="🌐 Сети")],
    ],
    resize_keyboard=True,
    input_field_placeholder="Пришлите адрес токена или выберите действие…"
)

def refresh_inline(token: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔁 Обновить", callback_data=f"refresh:{token}")]
        ]
    )
