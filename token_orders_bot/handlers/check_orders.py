# handlers/check_orders.py
import asyncio
import logging
from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest

from keyboards import main_kb, refresh_inline
from services.utils import (
    is_valid_address, check_all_networks, format_full_response
)
from config import NETWORKS, CHECK_SOFT_DEADLINE

log = logging.getLogger("token_orders_bot.handlers")
router = Router()

class QueryStates(StatesGroup):
    waiting_token = State()

@router.message(Command("ping"))
async def handle_ping(message: types.Message):
    await message.answer("pong ✅")

@router.message(Command("networks"))
async def handle_networks_cmd(message: types.Message):
    lst = "\n".join([f"{cid}: {name}" for cid, name in NETWORKS.items()])
    await message.answer(f"Базовые сети:\n{lst}", reply_markup=main_kb)

@router.message(Command("check"))
async def handle_check_cmd(message: types.Message, state: FSMContext):
    args = (message.text or "").split()
    if len(args) < 2:
        await state.set_state(QueryStates.waiting_token)
        await message.answer("Пришлите адрес токена `0x...`", parse_mode="Markdown", reply_markup=main_kb)
        return
    await process_token(message, args[1], state)

@router.message(F.text == "🔍 Проверить токен")
async def kb_check(message: types.Message, state: FSMContext):
    await state.set_state(QueryStates.waiting_token)
    await message.answer("Пришлите адрес токена `0x...`", parse_mode="Markdown", reply_markup=main_kb)

@router.message(F.text == "🌐 Сети")
async def kb_networks(message: types.Message):
    lst = "\n".join([f"{cid}: {name}" for cid, name in NETWORKS.items()])
    await message.answer(f"Базовые сети:\n{lst}", reply_markup=main_kb)

@router.message(QueryStates.waiting_token)
async def handle_token_input(message: types.Message, state: FSMContext):
    token = (message.text or "").strip()
    await process_token(message, token, state)

async def process_token(message: types.Message, token: str, state: FSMContext):
    if not is_valid_address(token):
        await message.answer("Неверный адрес токена. Ожидается формат `0x...` (40 hex).", parse_mode="Markdown")
        return

    await state.clear()
    await message.answer("Ищу лимитные ордера в базовых сетях…")

    try:
        per_net = await asyncio.wait_for(
            asyncio.to_thread(check_all_networks, token),
            timeout=CHECK_SOFT_DEADLINE + 5.0
        )
        text = format_full_response(token, per_net)
        await message.answer(text, parse_mode="Markdown", reply_markup=refresh_inline(token))
        log.info(f"/check done token={token} networks_found={list(per_net.keys())}")
    except asyncio.TimeoutError:
        log.warning(f"/check timeout token={token}")
        await message.answer("⏳ Таймаут при получении данных. Попробуйте ещё раз позже.", reply_markup=main_kb)
    except Exception as e:
        log.exception(f"/check error token={token}: {e}")
        await message.answer("Ошибка при получении данных. Попробуйте позже.", reply_markup=main_kb)

@router.callback_query(F.data.startswith("refresh:"))
async def handle_refresh(cb: types.CallbackQuery):
    token = cb.data.split(":", 1)[1]
    try:
        per_net = await asyncio.wait_for(
            asyncio.to_thread(check_all_networks, token),
            timeout=CHECK_SOFT_DEADLINE + 5.0
        )
        text = format_full_response(token, per_net)
        try:
            await cb.message.edit_text(text, parse_mode="Markdown", reply_markup=refresh_inline(token))
            await cb.answer("Обновлено ✅")
        except TelegramBadRequest as e:
            if "message is not modified" in str(e).lower():
                await cb.answer("Обновлений нет", show_alert=False)
            else:
                raise
        log.info(f"refresh token={token} networks_found={list(per_net.keys())}")
    except asyncio.TimeoutError:
        log.warning(f"refresh timeout token={token}")
        await cb.answer("Таймаут обновления", show_alert=False)
    except Exception as e:
        log.exception(f"refresh error token={token}: {e}")
        await cb.answer("Ошибка обновления", show_alert=False)

# Тест-алерт (только команда)
@router.message(Command("forcealert"))
async def handle_forcealert(message: types.Message):
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.reply("Использование: `/forcealert <0x...address>`", parse_mode="Markdown")
        return
    token = parts[1].strip()
    fake_order = {
        "maker": "0xFaaA...bEEF", "taker": "anyone",
        "makerAsset": token, "takerAsset": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
        "makerAmount": 100.0, "takerAmount": 85.0, "price": 0.85,
        "expiry": 4102444800, "status": "active",
    }
    per_net = {
        "BNB Chain": {"oneinch": [dict(fake_order, source="1inch")], "kyber": []},
        "Polygon":   {"oneinch": [], "kyber": [dict(fake_order, source="KyberSwap")]},
    }
    from services.utils import format_full_response
    txt = format_full_response(token, per_net)
    await message.reply("⚠️ *ТЕСТОВЫЙ АЛЕРТ* (симуляция)\n" + txt, parse_mode="Markdown")
