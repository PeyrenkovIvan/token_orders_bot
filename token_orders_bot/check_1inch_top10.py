# -*- coding: utf-8 -*-
"""
Проверка топ-10 токенов через новый 1inch Fusion API (limit-order/all)
Запуск: python check_1inch_top10_fusion.py
"""
import requests, time
from config import ONEINCH_API_KEY

BASE = "https://api.1inch.dev/fusion-plus/api/v1.0"
CHAIN_ID = 1
TIMEOUT = 10

TOKENS = {
    "WETH":  "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
    "USDC":  "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "USDT":  "0xdAC17F958D2ee523a2206206994597C13D831ec7",
    "DAI":   "0x6B175474E89094C44Da98b954EedeAC495271d0F",
    "WBTC":  "0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599",
    "LINK":  "0x514910771AF9Ca656af840dff83E8264EcF986CA",
    "UNI":   "0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984",
    "SHIB":  "0x95aD61b0a150d79219dCF64E1E6Cc01f0B64C4cE",
    "AAVE":  "0x7Fc66500c84A76Ad7e9c93437bFc5Ac33E2DDaE9",
    "PEPE":  "0x6982508145454Ce325dDbE47a25d4ec3d2311933",
}

def check_token(symbol, addr):
    url = f"{BASE}/{CHAIN_ID}/limit-order/all"
    headers = {"Authorization": f"Bearer {ONEINCH_API_KEY}"}
    params = {"limit": "100", "statuses": "ACTIVE"}
    try:
        r = requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
        if r.status_code != 200:
            return f"{symbol}: HTTP {r.status_code}"
        data = r.json()
        orders = data.get("orders", data.get("data", []))
        matched = [
            o for o in orders
            if o.get("makerAsset", "").lower() == addr.lower()
            or o.get("takerAsset", "").lower() == addr.lower()
        ]
        return f"{symbol}: {len(matched)} совпадений из {len(orders)}"
    except Exception as e:
        return f"{symbol}: ошибка {e.__class__.__name__}"

def main():
    print("🔎 Перебор топ-10 токенов через 1inch Fusion API")
    print("------------------------------------------------")
    for sym, addr in TOKENS.items():
        res = check_token(sym, addr)
        print(res)
        time.sleep(0.5)

if __name__ == "__main__":
    main()
