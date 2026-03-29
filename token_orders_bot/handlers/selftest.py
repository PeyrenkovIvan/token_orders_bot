# handlers/selftest.py
import asyncio
import logging
import requests
from aiogram import Router, types
from aiogram.filters import Command
from config import (
    ONEINCH_ENABLED, ONEINCH_BASE, ONEINCH_HEADERS, HTTP_TIMEOUT, NETWORKS,
    KYBER_BASE_PAIRS,
)
from services.utils import probe_token, format_probe_report

router = Router()
log = logging.getLogger("token_orders_bot.selftest")

DEFAULT_CHAINS = [1, 137, 42161]  # ETH, Polygon, Arbitrum

async def _to_thread(fn, *a, **kw):
    return await asyncio.to_thread(fn, *a, **kw)

def _test_1inch(chain_id: int):
    url = f"{ONEINCH_BASE}/{chain_id}/all?statuses=1&limit=1"
    try:
        r = requests.get(url, headers=ONEINCH_HEADERS, timeout=HTTP_TIMEOUT)
        return {"url": url, "status": r.status_code, "ok": r.ok, "len": len(r.text)}
    except Exception as e:
        return {"url": url, "status": None, "ok": False, "err": str(e)}

def _test_kyber_pairs(chain_id: int):
    url = f"{KYBER_BASE_PAIRS}?chainId={chain_id}"
    try:
        r = requests.get(url, timeout=HTTP_TIMEOUT)
        return {"url": url, "status": r.status_code, "ok": r.ok, "len": len(r.text)}
    except Exception as e:
        return {"url": url, "status": None, "ok": False, "err": str(e)}

@router.message(Command("selftest"))
async def selftest(message: types.Message):
    args = (message.text or "").split()
    chains = list(NETWORKS.keys()) if (len(args) > 1 and args[1].lower() == "all") else DEFAULT_CHAINS
    await message.answer("Запускаю самопроверку провайдеров…")

    async def test_chain(cid: int):
        name = NETWORKS.get(cid, str(cid))
        res = {"chain": cid, "name": name}
        if ONEINCH_ENABLED:
            res["oneinch"] = await _to_thread(_test_1inch, cid)
        else:
            res["oneinch"] = {"ok": False, "status": None, "note": "1inch disabled (no API key)"}
        res["kyber_pairs"] = await _to_thread(_test_kyber_pairs, cid)
        return res

    out = await asyncio.gather(*[test_chain(c) for c in chains])

    lines = ["📡 Самопроверка:"]
    for r in out:
        lines.append(f"\n🌐 {r['name']} ({r['chain']})")
        oi, ky = r["oneinch"], r["kyber_pairs"]
        if oi.get("ok"):
            lines.append(f"• 1inch: OK (HTTP {oi['status']}, body ~{oi.get('len',0)}b)")
        else:
            lines.append(f"• 1inch: FAIL ({oi.get('note') or oi.get('err')}, status={oi.get('status')})")
        if ky.get("ok"):
            lines.append(f"• Kyber pairs: OK (HTTP {ky['status']}, body ~{ky.get('len',0)}b)")
        else:
            lines.append(f"• Kyber pairs: FAIL (status={ky.get('status')}, err={ky.get('err')})")

    await message.answer("\n".join(lines))

@router.message(Command("selftest_token"))
async def selftest_token(message: types.Message):
    args = (message.text or "").split()
    if len(args) != 2:
        await message.reply("Использование: /selftest_token <0x...address>")
        return
    token = args[1].strip()
    await message.answer("Проверяю провайдеров по токену…")
    diag = await asyncio.to_thread(probe_token, token)
    report = format_probe_report(token, diag)
    await message.answer(report)  # plain text (без markdown)
