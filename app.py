import logging
import os
import re

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from chart import generate_chart

load_dotenv()

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}" if BOT_TOKEN else ""
BINANCE_PRICE_API = "https://data-api.binance.vision/api/v3/ticker/price"
BINANCE_EXCHANGE_INFO_API = "https://data-api.binance.vision/api/v3/exchangeInfo"
COINS_PER_PAGE = 40

app = Flask(__name__)

session = requests.Session()
retries = Retry(
    total=3,
    backoff_factor=0.4,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET", "POST"],
)
session.mount("https://", HTTPAdapter(max_retries=retries))


def normalize_symbol(raw_symbol: str) -> str:
    """Accept symbols such as BTC or BTCUSDT; return a validated USDT pair."""
    symbol = raw_symbol.upper().strip()
    if not re.fullmatch(r"[A-Z0-9]{2,15}", symbol):
        raise ValueError("Invalid symbol. Use letters/numbers, e.g. BTC.")
    return symbol if symbol.endswith("USDT") else f"{symbol}USDT"


def send_message(chat_id, text):
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN is not configured.")
        return
    try:
        response = session.post(
            f"{TELEGRAM_API}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=15,
        )
        response.raise_for_status()
    except requests.RequestException:
        logger.exception("Could not send Telegram message")


def send_photo(chat_id, photo, caption):
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN is not configured.")
        return
    try:
        response = session.post(
            f"{TELEGRAM_API}/sendPhoto",
            data={"chat_id": chat_id, "caption": caption},
            files={"photo": ("binance_chart.png", photo, "image/png")},
            timeout=45,
        )
        response.raise_for_status()
    except requests.RequestException:
        logger.exception("Could not send Telegram photo")
        send_message(chat_id, "Sorry, Telegram could not send the chart. Please try again.")


def get_crypto_price(raw_symbol):
    symbol = normalize_symbol(raw_symbol)
    try:
        response = session.get(
            BINANCE_PRICE_API, params={"symbol": symbol}, timeout=15
        )
        if response.status_code == 400:
            return None, f"Binance does not list the {symbol} spot pair."
        response.raise_for_status()
        data = response.json()
        return float(data["price"]), None
    except requests.RequestException:
        logger.exception("Binance price request failed")
        return None, "Binance is temporarily unavailable. Please try again."
    except (KeyError, TypeError, ValueError):
        return None, "Could not read the price returned by Binance."


def get_binance_coins():
    """Return unique base assets that have an active Binance USDT spot pair."""
    response = session.get(BINANCE_EXCHANGE_INFO_API, timeout=20)
    response.raise_for_status()
    data = response.json()
    coins = {
        item["baseAsset"]
        for item in data.get("symbols", [])
        if item.get("status") == "TRADING"
        and item.get("quoteAsset") == "USDT"
        and item.get("isSpotTradingAllowed", True)
    }
    return sorted(coins)


def handle_message(message):
    chat = message.get("chat", {})
    chat_id = chat.get("id")
    text = (message.get("text") or "").strip()

    if not chat_id or not text:
        return

    parts = text.split()
    command = parts[0].split("@")[0].lower()

    if command == "/start":
        send_message(
            chat_id,
            "👋 Welcome to the Binance Crypto Bot!\n\n"
            "Commands:\n"
            "/price BTC - latest BTC/USDT price\n"
            "/chart BTC - 1-hour candlestick chart\n"
            "/chart ETH 4h - chart with a timeframe\n"
            "/coins - list Binance USDT spot coins\n"
            "/coins 2 - show page 2 of the coin list\n"
            "/help - show help\n\n"
            "Prices and candles are fetched from Binance public market data.",
        )

    elif command == "/help":
        send_message(
            chat_id,
            "Available commands:\n\n"
            "/price BTC\n"
            "/price ETHUSDT\n"
            "/chart BTC\n"
            "/chart BTC 15m\n"
            "/chart ETH 4h\n"
            "/coins [page] - list Binance USDT spot coins\n\n"
            "Chart intervals: 1m, 5m, 15m, 30m, 1h, 2h, 4h, "
            "6h, 8h, 12h, 1d, 3d, 1w, 1M.\n"
            "Charts show up to 100 recent candles.",
        )

    elif command == "/coins":
        if len(parts) > 2:
            send_message(chat_id, "Usage: /coins [page]\nExample: /coins 2")
            return
        try:
            page = int(parts[1]) if len(parts) == 2 else 1
            if page < 1:
                raise ValueError
            coins = get_binance_coins()
            total_pages = max(1, (len(coins) + COINS_PER_PAGE - 1) // COINS_PER_PAGE)
            if page > total_pages:
                send_message(chat_id, f"Page {page} does not exist. There are {total_pages} pages. Try /coins {total_pages}")
                return
            start = (page - 1) * COINS_PER_PAGE
            page_coins = coins[start:start + COINS_PER_PAGE]
            listing = "\n".join(f"• {coin}/USDT" for coin in page_coins)
            send_message(
                chat_id,
                f"🪙 Binance USDT Spot Coins\n"
                f"Page {page}/{total_pages} · {len(coins)} coins\n\n"
                f"{listing}\n\n"
                f"Next: /coins {page + 1}" if page < total_pages else
                f"🪙 Binance USDT Spot Coins\n"
                f"Page {page}/{total_pages} · {len(coins)} coins\n\n"
                f"{listing}\n\n"
                f"Use /coins 1 to return to the first page."
            )
        except ValueError:
            send_message(chat_id, "Page must be a positive number. Usage: /coins [page]")
        except requests.RequestException:
            logger.exception("Binance coin list request failed")
            send_message(chat_id, "⚠️ Could not load Binance's coin list. Please try again.")
        except (KeyError, TypeError, AttributeError):
            logger.exception("Unexpected Binance exchange information response")
            send_message(chat_id, "⚠️ Binance returned an unexpected coin list. Please try again.")

    elif command == "/price":
        if len(parts) != 2:
            send_message(chat_id, "Usage: /price BTC\nExample: /price ETH")
            return

        try:
            pair = normalize_symbol(parts[1])
        except ValueError as error:
            send_message(chat_id, str(error))
            return

        price, error = get_crypto_price(pair)
        if error:
            send_message(chat_id, f"⚠️ {error}")
            return

        send_message(chat_id, f"🪙 {pair}\n💰 {price:,.8f} USDT\nSource: Binance")

    elif command == "/chart":
        if len(parts) not in (2, 3):
            send_message(chat_id, "Usage: /chart BTC [interval]\nExample: /chart BTC 1h")
            return

        try:
            pair = normalize_symbol(parts[1])
            interval = parts[2] if len(parts) == 3 else "1h"
            send_message(chat_id, f"📊 Creating {pair} {interval} chart...")
            chart_file = generate_chart(pair, interval=interval, limit=100)
            send_photo(chat_id, chart_file, f"📈 {pair} · {interval}\nSource: Binance")
            chart_file.close()
        except ValueError as error:
            send_message(chat_id, f"⚠️ {error}")
        except requests.RequestException:
            logger.exception("Binance chart request failed")
            send_message(chat_id, "⚠️ Binance is temporarily unavailable. Please try again.")
        except Exception:
            logger.exception("Unexpected chart generation error")
            send_message(chat_id, "⚠️ Could not generate the chart. Please try again.")

    else:
        send_message(chat_id, "Unknown command. Send /help to see available commands.")


@app.get("/")
def health():
    return jsonify({"status": "online", "service": "Binance Telegram Crypto Bot"}), 200


@app.post("/webhook")
def webhook():
    if not WEBHOOK_SECRET:
        logger.error("WEBHOOK_SECRET is not configured.")
        return jsonify({"error": "Webhook is not configured"}), 503

    supplied_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if supplied_secret != WEBHOOK_SECRET:
        return jsonify({"error": "Unauthorized"}), 403

    update = request.get_json(silent=True) or {}
    message = update.get("message") or update.get("edited_message")
    if message:
        handle_message(message)

    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    if not BOT_TOKEN:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in your .env file.")
    if not WEBHOOK_SECRET:
        raise RuntimeError("Set WEBHOOK_SECRET in your .env file.")
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
