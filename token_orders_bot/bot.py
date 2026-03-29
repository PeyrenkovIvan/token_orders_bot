# bot.py
import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import TELEGRAM_TOKEN, LOG_LEVEL, LOGGER_NAME
from logging_setup import setup_logging
from keyboards import main_kb
from handlers.check_orders import router as check_router
from handlers.selftest import router as selftest_router

def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_router(check_router)
    dp.include_router(selftest_router)
    return dp

async def main():
    level = getattr(logging, LOG_LEVEL.upper(), logging.INFO)
    logger = setup_logging(LOGGER_NAME, level)
    logger.info("Bot starting…")

    bot = Bot(token=TELEGRAM_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = build_dispatcher()

    @dp.message(CommandStart())
    async def start(m: types.Message):
        await m.answer(

            "• `/check <0x...address>` — поиск ордеров по всем сетям\n"
            "• `/networks` — список сетей\n"
            
            "• `/selftest` или `/selftest all` — проверка доступности API\n"
            "• `/selftest_token <0x...>` — диагностика по токену\n",
            parse_mode="Markdown",
            reply_markup=main_kb
        )

    try:
        await dp.start_polling(bot)
    except KeyboardInterrupt:
        pass
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
