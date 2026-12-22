# Binance Telegram Crypto Bot

<p align="center">
  <img src="assets/bot-avatar.png" alt="Crypto Price Bot avatar" width="280" />
</p>

<p align="center">
  A Telegram bot for Binance spot prices, coin listings, and candlestick charts.
</p>

A Python Telegram bot built with Flask. It fetches spot prices and candlestick data from Binance public market-data endpoints and sends prices and chart images to Telegram.

## Features

- `/start` and `/help`
- `/price BTC` — latest BTC/USDT spot price
- `/price ETHUSDT` — latest price for a full pair
- `/chart BTC` — 100 recent 1-hour candles
- `/chart BTC 15m` — choose a candle interval
- Candlestick chart with volume
- Telegram webhook secured with Telegram's secret-token header
- No Binance API key required; this project only reads public market data

## Requirements

- Python 3.10 or newer
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- A public HTTPS hosting URL for Telegram webhooks

## Run locally

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Create and activate a virtual environment:

   Windows:
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

   macOS/Linux:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set:
   - `TELEGRAM_BOT_TOKEN`
   - `WEBHOOK_URL` (your public HTTPS URL)
   - `WEBHOOK_SECRET` (1-256 characters; use letters, numbers, `_` or `-`)

5. Start Flask:

   ```bash
   python app.py
   ```

   The home health endpoint is `http://localhost:5000/`.

A Telegram webhook requires a publicly reachable HTTPS URL. For local development, expose your local server with a secure tunnel, set `WEBHOOK_URL` to the tunnel's HTTPS URL, and run `python set_webhook.py`.

## Deploy to Render

1. Push this project to a **private** or public GitHub repository. Do not commit `.env`.
2. In Render, choose **New → Blueprint** and select the repository (or create a Web Service using the settings below).
3. The included `render.yaml` defines the service:
   - Build: `pip install -r requirements.txt`
   - Start: `gunicorn --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT app:app`
   - Health check: `/`
4. In the Render service Environment settings, set:
   - `TELEGRAM_BOT_TOKEN`: token from BotFather
   - `WEBHOOK_SECRET`: your random secret
   - `WEBHOOK_URL`: the service's actual HTTPS URL, e.g. `https://your-service.onrender.com`
5. Deploy or redeploy after setting the environment variables.
6. From your local machine, with the same token and secret in `.env` and the deployed URL in `WEBHOOK_URL`, run:

   ```bash
   python set_webhook.py
   ```

7. Open `https://your-service.onrender.com/`. It should return JSON with `"status": "online"`.
8. Message your bot on Telegram and try `/start`, `/price BTC`, and `/chart BTC 1h`.

For continuous availability, select a paid always-on web service. Free hosting tiers may sleep after inactivity and are not suitable for guaranteed 24/7 operation. Check your provider's current pricing and sleep policy.

## Commands

| Command | Description |
|---|---|
| `/start` | Welcome message |
| `/help` | Help and supported intervals |
| `/coins` | First page of active Binance USDT spot coins |
| `/coins 2` | Second page of the coin list (40 coins per page) |
| `/price BTC` | Latest BTC/USDT price |
| `/price ETHUSDT` | Latest ETH/USDT price |
| `/chart BTC` | BTC/USDT 1-hour candlestick chart |
| `/chart ETH 4h` | ETH/USDT 4-hour candlestick chart |

Supported chart intervals: `1m`, `3m`, `5m`, `15m`, `30m`, `1h`, `2h`, `4h`, `6h`, `8h`, `12h`, `1d`, `3d`, `1w`, `1M`.

## Useful endpoints

- Price: `https://data-api.binance.vision/api/v3/ticker/price`
- Candles: `https://data-api.binance.vision/api/v3/klines`
- Coin list: `https://data-api.binance.vision/api/v3/exchangeInfo`
- Telegram Bot API: `https://core.telegram.org/bots/api`

## Security and limitations

- Never commit `.env`, share your bot token, or paste it into public issue trackers.
- Rotate the BotFather token immediately if it is exposed.
- The bot uses Binance **spot** market data and USDT pairs. It does not place trades.
- Prices are market data, not investment advice.
- The webhook route checks Telegram's `X-Telegram-Bot-Api-Secret-Token` header.
- This starter processes Telegram updates synchronously. For high traffic, move update handling to a background queue and add rate limiting.
