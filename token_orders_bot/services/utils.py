# services/utils.py
import re
import logging
import time
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Tuple, Any

from config import NETWORKS, CHECK_SOFT_DEADLINE
from services.oneinch_api import get_orders as oneinch_get, get_orders_meta as oneinch_meta
from services.kyber_api import get_orders as kyber_get, get_orders_meta as kyber_meta

log = logging.getLogger("token_orders_bot.utils")

HEX_ADDR_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")

def is_valid_address(addr: str) -> bool:
    return bool(addr) and bool(HEX_ADDR_RE.match(addr.strip()))

def short_addr(addr: str, n: int = 4) -> str:
    if not addr or len(addr) < 10:
        return addr or ""
    return f"{addr[:2+n]}…{addr[-n:]}"

def ts_to_dt(ts) -> str:
    try:
        ts = int(ts)
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return "-"

def _ttl(expiry: Any) -> str:
    """Простой TTL: Xm / Xh / Xd / expired."""
    try:
        exp = int(expiry)
    except Exception:
        return "—"
    now = int(time.time())
    d = exp - now
    if d <= 0:
        return "expired"
    m = d // 60
    if m < 60:
        return f"{m}m"
    h = m // 60
    if h < 48:
        return f"{h}h"
    return f"{h//24}d"

def _num(v, sig=6) -> str:
    try:
        v = float(v)
        return f"{v:.{sig}g}"
    except Exception:
        return str(v)

def format_orders_block(source_name: str, orders: List[dict]) -> str:
    """
    Простой читабельный список:
    <BUY/SELL emoji> <AMOUNT> @ <PRICE> | pair: <maker> → <taker> | ttl: <TTL>
    """
    if not orders:
        return f"• {source_name}: нет активных ордеров"

    # немного упорядочим по цене
    try:
        orders = sorted(orders, key=lambda x: (x.get("price") or 0))
    except Exception:
        pass

    lines = [f"• {source_name}: {len(orders)} ордеров"]
    for o in orders[:50]:  # ограничим вывод
        side = "BUY" if o.get("side") == "BUY" else "SELL"
        emoji = "🟩" if side == "BUY" else "🟥"
        amount = _num(o.get("amount_token", o.get("makerAmount", 0)))
        price = _num(o.get("price", 0), sig=8)
        pair = f"{short_addr(o.get('makerAsset',''))} → {short_addr(o.get('takerAsset',''))}"
        ttl = _ttl(o.get("expiry"))
        lines.append(f"  — {emoji} {side} {amount} @ {price} | pair: {pair} | ttl: {ttl}")

    return "\n".join(lines)

# --- параллельная агрегация по сетям с мягким дедлайном ---
def check_all_networks(token_address: str) -> Dict[str, dict]:
    """
    Параллельно обходит ВСЕ сети из NETWORKS и собирает ордера из 1inch и Kyber.
    Возвращает ТОЛЬКО то, что успели получить до CHECK_SOFT_DEADLINE.
    """
    results: Dict[str, dict] = {}
    items = list(NETWORKS.items())

    def worker(item: Tuple[int, str]):
        chain_id, net_name = item
        try:
            one = oneinch_get(chain_id, token_address) or []
        except Exception as e:
            log.warning(f"1inch worker error {net_name}: {e}")
            one = []
        try:
            kyb = kyber_get(chain_id, token_address) or []
        except Exception as e:
            log.warning(f"Kyber worker error {net_name}: {e}")
            kyb = []
        return net_name, {"oneinch": one, "kyber": kyb}

    deadline = time.monotonic() + CHECK_SOFT_DEADLINE
    with ThreadPoolExecutor(max_workers=min(8, len(items) or 1)) as ex:
        futures = [ex.submit(worker, it) for it in items]
        while futures and time.monotonic() < deadline:
            try:
                for f in as_completed(futures, timeout=0.1):
                    futures.remove(f)
                    try:
                        net, data = f.result()
                    except Exception as e:
                        log.warning(f"worker result error: {e}")
                    else:
                        if data and (data.get("oneinch") or data.get("kyber")):
                            results[net] = data
            except TimeoutError:
                pass
        for f in futures:
            f.cancel()
    return results

def format_full_response(token_address: str, per_net: Dict[str, dict]) -> str:
    if not per_net:
        return (
            f"🔍 Токен: `{token_address}`\n"
            f"Лимитных ордеров в базовых сетях не найдено."
        )
    lines = [f"🔍 Токен: `{token_address}`", "Найдены активные лимитные ордера:"]
    for net_name in sorted(per_net.keys()):
        data = per_net[net_name]
        lines.append(f"\n🌐 {net_name}")
        lines.append(format_orders_block("1inch", data.get("oneinch", [])))
        lines.append(format_orders_block("KyberSwap", data.get("kyber", [])))
    return "\n".join(lines)

# --- диагностика токена ---
def probe_token(token_address: str) -> dict:
    out: Dict[str, Any] = {}
    for chain_id, net_name in NETWORKS.items():
        oi = oneinch_meta(chain_id, token_address)
        ky = kyber_meta(chain_id, token_address)
        out[net_name] = {"oneinch": oi, "kyber": ky}
    return out

def format_probe_report(token: str, diag: dict) -> str:
    if not isinstance(diag, dict):
        return f"📡 Проверка токена: `{token}`\n• ERR: internal (diag is {type(diag).__name__})"

    lines = [f"📡 Проверка токена: `{token}`"]
    found = 0
    for net in sorted(diag.keys()):
        d = diag.get(net, {})
        lines.append(f"\n🌐 {net}")
        oi = d.get("oneinch", {})
        ky = d.get("kyber", {})

        if "error" in oi:
            lines.append(f"• 1inch: ERR ({oi['error']})")
        elif oi.get("status") is not None:
            lines.append(f"• 1inch: HTTP {oi.get('status')}, {oi.get('duration_ms',0)}ms, "
                         f"orders={oi.get('matched',0)}/{oi.get('total',0)}")
            found += int(oi.get("matched", 0))
        else:
            lines.append("• 1inch: disabled/unknown")

        if "error" in ky:
            lines.append(f"• Kyber: ERR ({ky['error']})")
        elif ky.get("pairs_status") is not None:
            lines.append(f"• Kyber: pairs HTTP {ky.get('pairs_status')}, {ky.get('pairs_duration_ms',0)}ms, "
                         f"token_pairs={ky.get('pairs_for_token',0)}/{ky.get('pairs_total',0)}, "
                         f"orders={ky.get('orders_matched',0)}")
            found += int(ky.get("orders_matched", 0))
        else:
            lines.append("• Kyber: disabled/unknown")

    lines.append("\n—")
    lines.append(
        f"✅ Найдено активных ордеров: {found}"
        if found > 0 else
        "ℹ️ Сейчас активных лимитных ордеров по этому токену не найдено (провайдеры доступны, запросы выполняются)."
    )
    return "\n".join(lines)
