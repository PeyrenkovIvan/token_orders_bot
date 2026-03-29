# -*- coding: utf-8 -*-
"""
Многоуровневая диагностика 1inch orderbook.
Запуск: python check_1inch.py <TOKEN_ADDRESS>
"""
import sys, time, requests
from config import ONEINCH_API_KEY

BASE = "https://api.1inch.dev/orderbook/v4.0"
CHAIN_ID = 1  # Ethereum mainnet
TIMEOUT = 10

def test_connect():
    print("1️⃣ Проверка подключения и API-ключа…")
    url = f"{BASE}/{CHAIN_ID}/all?statuses=1&limit=1&page=1"
    headers = {"Authorization": f"Bearer {ONEINCH_API_KEY}"}
    try:
        r = requests.get(url, headers=headers, timeout=TIMEOUT)
        print(f"→ HTTP {r.status_code}")
        if r.status_code == 401 or r.status_code == 403:
            print("🚫 Ошибка авторизации — проверь ONEINCH_API_KEY.")
            return False, None
        if r.status_code != 200:
            print("⚠️ Эндпоинт недоступен или неверный URL.")
            return False, None
        data = r.json()
        items = data.get("data", data) if isinstance(data, dict) else data
        print(f"✅ Соединение OK, получено {len(items)} записей.")
        return True, items
    except Exception as e:
        print(f"❌ Ошибка запроса: {e}")
        return False, None

def test_filter(items, token):
    print("\n2️⃣ Проверка фильтрации по токену…")
    token = token.lower()
    matched = [o for o in items if o.get("makerAsset","").lower()==token or o.get("takerAsset","").lower()==token]
    print(f"→ Совпадений по токену: {len(matched)} из {len(items)}")
    if not matched:
        print("⚠️ Ничего не совпало — либо токен не торгуется на 1inch, либо адрес не из этой сети.")
    else:
        print("✅ Есть совпадения, фильтр работает правильно.")
        for m in matched[:3]:
            print(f"   {m.get('makerAsset')[:10]}… / {m.get('takerAsset')[:10]}…")
    return matched

def main():
    if len(sys.argv) < 2:
        print("Использование: python check_1inch.py <TOKEN_ADDRESS>")
        sys.exit(1)

    token = sys.argv[1].strip()
    print(f"🔎 Диагностика 1inch для токена: {token}\n")

    ok, items = test_connect()
    if not ok:
        sys.exit(1)
    time.sleep(0.3)
    test_filter(items, token)

if __name__ == "__main__":
    main()
