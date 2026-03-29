# config.py

# 🔹 Telegram
TELEGRAM_TOKEN = ""

# === Логи ===
LOG_LEVEL = "DEBUG"                # DEBUG / INFO / WARNING / ERROR
LOGGER_NAME = "token_orders_bot"

# === Сети (chain_id: name) — расширенный список ===
NETWORKS = {
    1: "Ethereum",
    10: "Optimism",
    56: "BNB Chain",
    137: "Polygon",
    250: "Fantom",
    324: "zkSync Era",
    8453: "Base",
    5000: "Mantle",
    59144: "Linea",
    42161: "Arbitrum One",
    43114: "Avalanche C-Chain",
}

# 1inch deep scan
ONEINCH_DEEP_LIMIT = 1000     # сколько ордеров за страницу просим
ONEINCH_DEEP_PAGES = 10       # максимум страниц (суммарно до 10k записей)
ONEINCH_PER_CHAIN_DEADLINE = 5.0  # сек на одну сеть при глубоком поиске

# === Таймауты/дедлайны ===
# requests.get timeout: (connect, read)
HTTP_TIMEOUT = (5, 8)
# общий мягкий дедлайн на агрегацию по ВСЕМ сетям (секунды)
CHECK_SOFT_DEADLINE = 35.0

# === 1inch Orderbook v4 (Dev Portal) ===
# Вставь свой ключ (без .env по ТЗ):
ONEINCH_API_KEY = ""
ONEINCH_BASE = "https://api.1inch.dev/orderbook/v4.0"
ONEINCH_ENABLED = bool(ONEINCH_API_KEY)

if ONEINCH_ENABLED:
    ONEINCH_HEADERS = {
        "Authorization": f"Bearer {ONEINCH_API_KEY}",
        "Accept": "application/json",
        "User-Agent": "TokenOrdersBot/1.1",
    }
else:
    ONEINCH_HEADERS = {
        "Accept": "application/json",
        "User-Agent": "TokenOrdersBot/1.1",
    }

# === KyberSwap Limit Order (read-partner / taker) ===
KYBER_BASE_PAIRS = "https://limit-order.kyberswap.com/read-partner/api/v1/orders/pairs"
KYBER_BASE_ORDERS = "https://limit-order.kyberswap.com/read-partner/api/v1/orders"

# кэш пар Kyber (сек)
KYBER_PAIRS_TTL = 300
# ограничение на количество пар токена для диагностики (чтобы не грузить API)
KYBER_MAX_PAIRS_PER_TOKEN = 8