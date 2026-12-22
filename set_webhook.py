import os
import secrets
import sys

import requests
from dotenv import load_dotenv

load_dotenv()

token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
webhook_url = os.getenv("WEBHOOK_URL", "").strip().rstrip("/")
secret = os.getenv("WEBHOOK_SECRET", "").strip()

if not token or not webhook_url or not secret:
    sys.exit("Set TELEGRAM_BOT_TOKEN, WEBHOOK_URL and WEBHOOK_SECRET first.")

if not webhook_url.startswith("https://"):
    sys.exit("WEBHOOK_URL must use HTTPS.")

if len(secret) < 1 or len(secret) > 256 or not all(
    c.isalnum() or c in "_-" for c in secret
):
    sys.exit("WEBHOOK_SECRET must contain only A-Z, a-z, 0-9, _ or - (1-256 chars).")

response = requests.post(
    f"https://api.telegram.org/bot{token}/setWebhook",
    json={
        "url": f"{webhook_url}/webhook",
        "secret_token": secret,
        "allowed_updates": ["message", "edited_message"],
    },
    timeout=20,
)
response.raise_for_status()
result = response.json()
print(result)

if not result.get("ok"):
    sys.exit("Telegram did not accept the webhook.")
print("Webhook successfully registered.")
