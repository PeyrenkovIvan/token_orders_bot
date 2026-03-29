# services/kyber_api.py
import logging
import requests
import time
from typing import List, Tuple, Dict, Any

from config import (
    KYBER_BASE_PAIRS, KYBER_BASE_ORDERS,
    HTTP_TIMEOUT, KYBER_PAIRS_TTL, KYBER_MAX_PAIRS_PER_TOKEN
)

log = logging.getLogger("token_orders_bot.services.kyber")

def _s(x):  # safe lower
    return (x or "").lower()

_pairs_cache: Dict[int, Dict[str, Any]] = {}  # {chain_id: {"t": monotonic, "pairs": [...]}}

def _get_pairs(chain_id: int) -> List[Dict[str, str]]:
    now = time.monotonic()
    entry = _pairs_cache.get(chain_id)
    if entry and (now - entry["t"] < KYBER_PAIRS_TTL):
        return entry["pairs"]

    url = f"{KYBER_BASE_PAIRS}?chainId={chain_id}"
    try:
        log.debug(f"GET {url}")
        r = requests.get(url, timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            log.info(f"Kyber pairs non-200: {r.status_code} chain={chain_id}")
            return []
        data = r.json() or {}
        pairs = (data.get("value") or data).get("data", {}).get("pairs", []) or []
        _pairs_cache[chain_id] = {"t": now, "pairs": pairs}
        return pairs
    except Exception as e:
        log.exception(f"Kyber pairs fetch error: {e}")
        return []

def _get_orders_for_pair(chain_id: int, maker_asset: str, taker_asset: str) -> List[dict]:
    url = f"{KYBER_BASE_ORDERS}?chainId={chain_id}&makerAsset={maker_asset}&takerAsset={taker_asset}"
    try:
        log.debug(f"GET {url}")
        r = requests.get(url, timeout=HTTP_TIMEOUT)
        if r.status_code != 200:
            log.info(f"Kyber orders non-200: {r.status_code} url={url}")
            return []
        data = r.json() or {}
        orders = (data.get("value") or data).get("data", {}).get("orders", []) or []
        out = []
        for o in orders:
            maker_amount = float(o.get("makingAmount", 0) or 0)
            taker_amount = float(o.get("takingAmount", 0) or 0)
            price = round(taker_amount / maker_amount, 12) if maker_amount > 0 else 0.0
            out.append({
                "maker": o.get("maker"),
                "taker": "anyone",
                "makerAsset": o.get("makerAsset"),
                "takerAsset": o.get("takerAsset"),
                "makerAmount": maker_amount,
                "takerAmount": taker_amount,
                "price": price,
                "expiry": o.get("expiredAt"),
                "status": o.get("status") or "open",
                "source": "KyberSwap",
            })
        return out
    except Exception as e:
        log.exception(f"Kyber orders fetch error: {e}")
        return []

def get_orders(chain_id: int, token_address: str) -> List[dict]:
    """Поиск ордеров Kyber для токена (в любой роли) в указанной сети."""
    pairs = _get_pairs(chain_id)
    token_lc = token_address.lower()
    relevant = [p for p in pairs if _s(p.get("makerAsset")) == token_lc
                               or _s(p.get("takerAsset")) == token_lc]
    # сильно не грузим: ограничиваем число пар
    relevant = relevant[:KYBER_MAX_PAIRS_PER_TOKEN]
    all_orders: List[dict] = []
    for p in relevant:
        all_orders.extend(_get_orders_for_pair(chain_id, p["makerAsset"], p["takerAsset"]))
    log.info(f"Kyber total orders chain={chain_id} token={token_address}: {len(all_orders)}")
    return all_orders

# --- диагностика ---
def _get_pairs_meta(chain_id: int) -> tuple[List[dict], dict]:
    url = f"{KYBER_BASE_PAIRS}?chainId={chain_id}"
    t0 = time.perf_counter()
    try:
        r = requests.get(url, timeout=HTTP_TIMEOUT)
        dur = int((time.perf_counter() - t0) * 1000)
        if r.status_code != 200:
            return [], {"status": r.status_code, "duration_ms": dur}
        data = r.json() or {}
        pairs = (data.get("value") or data).get("data", {}).get("pairs", []) or []
        return pairs, {"status": 200, "duration_ms": dur}
    except Exception as e:
        log.exception(f"Kyber pairs fetch error: {e}")
        return [], {"status": None, "duration_ms": 0, "err": str(e)}

def get_orders_meta(chain_id: int, token_address: str, max_pairs: int = KYBER_MAX_PAIRS_PER_TOKEN) -> dict:
    pairs, pmeta = _get_pairs_meta(chain_id)
    token_lc = token_address.lower()
    relevant = [p for p in pairs if _s(p.get("makerAsset")) == token_lc
                               or _s(p.get("takerAsset")) == token_lc]
    relevant = relevant[:max_pairs]
    orders_total = 0
    for p in relevant:
        orders = _get_orders_for_pair(chain_id, p["makerAsset"], p["takerAsset"])
        orders_total += len(orders)
    return {
        "chain": chain_id,
        "pairs_status": pmeta.get("status"),
        "pairs_duration_ms": pmeta.get("duration_ms"),
        "pairs_total": len(pairs),
        "pairs_for_token": len(relevant),
        "orders_checked": len(relevant),
        "orders_matched": orders_total,
        "ok": pmeta.get("status") == 200,
    }
