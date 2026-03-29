# -*- coding: utf-8 -*-
"""
1inch Orderbook v4 adapter for token_orders_bot.
Exports:
  - get_orders(chain_id: int, token_address: str, max_pages: int = 1) -> list[dict]
  - get_orders_meta(chain_id: int, token_address: str) -> dict
"""

from typing import List, Dict, Any, Optional
import time
import requests

from config import ONEINCH_API_KEY

BASE_URL = "https://api.1inch.dev/orderbook/v4.0"
TIMEOUT = 15
RETRIES = 2

# Мини-allowlist сетей, где у 1inch реально есть orderbook
ONEINCH_SUPPORTED_CHAINS = {
    1,      # Ethereum
    10,     # Optimism
    56,     # BNB Chain
    137,    # Polygon
    42161,  # Arbitrum One
    8453,   # Base
    43114,  # Avalanche C
    324,    # zkSync Era
    250,    # Fantom
}

def _norm(x: str) -> str:
    return (x or "").lower()

def _http_get(url: str, headers=None, params=None) -> Optional[requests.Response]:
    err = None
    for _ in range(RETRIES + 1):
        try:
            return requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
        except requests.RequestException as e:
            err = e
            time.sleep(0.4)
    raise err  # пусть поймает вызывающий

def _fetch_page(chain_id: int, page: int, limit: int = 1000) -> tuple[int, list]:
    if chain_id not in ONEINCH_SUPPORTED_CHAINS:
        return 0, []
    url = f"{BASE_URL}/{chain_id}/all"
    headers = {"Authorization": f"Bearer {ONEINCH_API_KEY}"} if ONEINCH_API_KEY else {}
    params = {"statuses": "1", "limit": str(limit), "page": str(page)}
    r = _http_get(url, headers=headers, params=params)
    status = r.status_code
    if status != 200:
        return status, []
    data = r.json()
    items = data.get("data", data) if isinstance(data, dict) else data
    return status, (items or [])

def _enrich(order: Dict[str, Any], token: str) -> Dict[str, Any]:
    """
    Возвращает:
      side: BUY/SELL относительно token
      amount_token: число токена в ордере
      price: другая сторона за 1 токен (в тех же единицах, без decimals-склейки)
    """
    token_l = _norm(token)
    maker = _norm(order.get("makerAsset", ""))
    taker = _norm(order.get("takerAsset", ""))

    making = int(order.get("makingAmount", "0") or 0)
    taking = int(order.get("takingAmount", "0") or 0)

    if maker == token_l and making > 0:
        side = "SELL"
        amount_token = making
        price = (taking / making) if making else 0
    elif taker == token_l and taking > 0:
        side = "BUY"
        amount_token = taking
        price = (making / taking) if taking else 0
    else:
        side = "?"
        amount_token = 0
        price = 0

    return {
        "id": order.get("id"),
        "side": side,
        "amount_token": amount_token,   # raw (как в источнике); форматируете уже в utils
        "price": price,                 # raw ratio; в utils можно нормализовать по decimals
        "makerAsset": maker,
        "takerAsset": taker,
        "makerAmount": making,
        "takerAmount": taking,
        "expiry": order.get("expiry"),
    }

def get_orders(chain_id: int, token_address: str, max_pages: int = 1) -> List[Dict[str, Any]]:
    """
    Собираем открытые ордера 1inch по токену (maker==token OR taker==token).
    Возвращаем список, который дальше форматируется в utils.format_orders_block().
    """
    token = _norm(token_address)
    out: List[Dict[str, Any]] = []
    if chain_id not in ONEINCH_SUPPORTED_CHAINS:
        return out

    for page in range(1, max_pages + 1):
        try:
            status, items = _fetch_page(chain_id, page)
        except Exception:
            break
        if status != 200 or not items:
            break
        for o in items:
            maker = _norm(o.get("makerAsset", ""))
            taker = _norm(o.get("takerAsset", ""))
            if maker != token and taker != token:
                continue
            out.append(_enrich(o, token))
        if len(items) < 1000:
            break
    return out

def get_orders_meta(chain_id: int, token_address: str) -> Dict[str, Any]:
    """
    Небольшая диагностика для /selftest и /selftest_token:
      status: HTTP-код,
      total: сколько записей взяли со страницы,
      matched: сколько ордеров совпало по токену,
      duration_ms: время запроса,
      error: текст ошибки (если была).
    """
    start = time.monotonic()
    meta = {"status": None, "total": 0, "matched": 0, "duration_ms": 0}
    try:
        status, items = _fetch_page(chain_id, page=1, limit=1000)
        meta["status"] = status
        meta["total"] = len(items)
        t = _norm(token_address)
        meta["matched"] = sum(1 for o in items
                              if _norm(o.get("makerAsset","")) == t or _norm(o.get("takerAsset","")) == t)
    except Exception as e:
        meta["error"] = str(e)
    finally:
        meta["duration_ms"] = int((time.monotonic() - start) * 1000)
    return meta
