from io import BytesIO

import mplfinance as mpf
import pandas as pd
import requests

BINANCE_KLINES_API = "https://data-api.binance.vision/api/v3/klines"

ALLOWED_INTERVALS = {
    "1m", "3m", "5m", "15m", "30m",
    "1h", "2h", "4h", "6h", "8h", "12h",
    "1d", "3d", "1w", "1M",
}


def generate_chart(symbol, interval="1h", limit=100):
    """Download Binance spot klines and return a PNG file-like object."""
    if interval not in ALLOWED_INTERVALS:
        raise ValueError(
            "Unsupported interval. Use: " + ", ".join(sorted(ALLOWED_INTERVALS))
        )
    if not 1 <= int(limit) <= 500:
        raise ValueError("Candle limit must be between 1 and 500.")

    response = requests.get(
        BINANCE_KLINES_API,
        params={"symbol": symbol.upper(), "interval": interval, "limit": int(limit)},
        timeout=20,
    )
    if response.status_code == 400:
        raise ValueError(f"Binance does not list the {symbol} spot pair.")
    response.raise_for_status()

    rows = response.json()
    if not rows:
        raise ValueError(f"No candle data was returned for {symbol}.")

    columns = [
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trade_count",
        "taker_buy_base", "taker_buy_quote", "ignore",
    ]
    df = pd.DataFrame(rows, columns=columns)
    df["Date"] = pd.to_datetime(df["open_time"], unit="ms", utc=True).dt.tz_convert(None)
    df.set_index("Date", inplace=True)

    for column in ("Open", "High", "Low", "Close", "Volume"):
        source_column = column.lower()
        df[column] = pd.to_numeric(df[source_column], errors="coerce")

    chart_data = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    if chart_data.empty:
        raise ValueError("Binance returned no usable candle data.")

    market_colors = mpf.make_marketcolors(
        up="#00C087",
        down="#F6465D",
        edge="inherit",
        wick="inherit",
        volume="inherit",
    )
    style = mpf.make_mpf_style(
        base_mpf_style="nightclouds",
        marketcolors=market_colors,
        facecolor="#181A20",
        figcolor="#181A20",
        gridcolor="#343A40",
        rc={
            "axes.labelcolor": "white",
            "xtick.color": "white",
            "ytick.color": "white",
            "text.color": "white",
        },
    )

    output = BytesIO()
    mpf.plot(
        chart_data,
        type="candle",
        style=style,
        volume=True,
        title=f"{symbol.upper()} · Binance Spot · {interval}",
        ylabel="Price (USDT)",
        ylabel_lower="Volume",
        figsize=(12, 7),
        tight_layout=True,
        datetime_format="%m-%d %H:%M",
        xrotation=15,
        savefig={"fname": output, "dpi": 140, "bbox_inches": "tight"},
    )
    output.seek(0)
    return output
