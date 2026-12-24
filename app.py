"""Binance Futures Swing Analyzer (TESTNET ONLY).

Finds swing highs/lows and Fibonacci entry levels for many coins and timeframes at once,
shows them in a table, plots any row, and can place test orders on the Binance Futures
TESTNET (fake money). Run with:  streamlit run app.py
"""

import itertools
import os
from datetime import datetime, timezone

import ccxt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import swing_analysis as sa

st.set_page_config(page_title="Futures Swing Analyzer", page_icon="📊", layout="wide")
st.markdown(
    '<h1 style="color:#f2a900;">📊 Binance Futures Swing Analyzer</h1>',
    unsafe_allow_html=True,
)
st.info("🧪 **Testnet only.** Orders go to the Binance Futures testnet, which uses fake money.")

TIMEFRAMES = ["1M", "1w", "1d", "12h", "6h", "4h", "2h", "1h", "30m"]

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("🔑 Testnet API keys", divider="rainbow")
    st.caption("Only needed to place orders. Get keys at testnet.binancefuture.com.")
    api_key = st.text_input("API key", value=os.getenv("BINANCE_TESTNET_KEY", ""), type="password")
    api_secret = st.text_input("API secret", value=os.getenv("BINANCE_TESTNET_SECRET", ""), type="password")

    st.header("⚙️ Settings", divider="rainbow")
    candles = st.slider("Candles to analyse", 50, 1000, 720)
    smooth = st.number_input("Smoothing (SMA length)", 1, 100, 6)
    swing_percent = st.number_input("Swing size (%)", 1, 10, 5)
    cost = st.number_input("Margin per order (USDT)", min_value=1, value=20)
    leverage = st.number_input("Leverage", min_value=1, max_value=50, value=10)


@st.cache_resource(show_spinner=False)
def get_exchange(key: str, secret: str):
    exchange = ccxt.binance({
        "apiKey": key or None,
        "secret": secret or None,
        "enableRateLimit": True,
        "options": {"defaultType": "future"},
    })
    exchange.set_sandbox_mode(True)  # always testnet
    return exchange


exchange = get_exchange(api_key, api_secret)


@st.cache_data(ttl=3600, show_spinner=False)
def load_symbols():
    markets = exchange.load_markets()
    return sorted(s for s, m in markets.items() if m.get("swap") and m.get("quote") == "USDT")


@st.cache_data(ttl=60, show_spinner=False)
def load_candles(symbol: str, timeframe: str, limit: int) -> pd.DataFrame:
    rows = exchange.fetch_ohlcv(symbol, timeframe, limit=limit, params={"price": "mark"})
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
    df["time"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    return df


@st.cache_data(ttl=30, show_spinner=False)
def last_price(symbol: str):
    try:
        return float(exchange.fetch_ticker(symbol)["last"])
    except Exception:
        return None


try:
    symbols = load_symbols()
except Exception as err:
    st.error(f"Could not load markets from the testnet: {err}")
    st.stop()

with st.sidebar:
    st.header("🪙 What to scan", divider="rainbow")
    chosen = st.multiselect("Coins", symbols, default=[s for s in ["BTC/USDT:USDT", "ETH/USDT:USDT"] if s in symbols])
    frames = st.multiselect("Timeframes", TIMEFRAMES, default=["4h", "1d"])

if not chosen or not frames:
    st.warning("Pick at least one coin and one timeframe in the sidebar.")
    st.stop()


def build_setup(symbol, timeframe, direction):
    df = load_candles(symbol, timeframe, candles)
    if df.empty:
        return df, None
    setup = sa.analyze(df["high"], df["low"], df["close"], smooth, swing_percent,
                       direction, last_price(symbol))
    return df, setup


def plot(df, setup, symbol, timeframe):
    fig = go.Figure()
    fig.add_trace(go.Candlestick(x=df["time"], open=df["open"], high=df["high"],
                                 low=df["low"], close=df["close"], name=symbol))
    fig.add_trace(go.Scatter(x=df["time"], y=sa.moving_average(df["close"], smooth),
                             mode="lines", name=f"SMA {smooth}", line=dict(color="orange")))
    if setup.swing_low is not None:
        fig.add_hline(y=setup.swing_low, line_dash="dash", line_color="green",
                      annotation_text=f"Swing low {setup.swing_low:g}")
        fig.add_trace(go.Scatter(x=[df["time"].iloc[setup.swing_low_idx]], y=[setup.swing_low],
                                 mode="markers", marker=dict(color="green", size=10), name="Swing low"))
    if setup.found:
        fig.add_hline(y=setup.swing_high, line_dash="dash", line_color="red",
                      annotation_text=f"Swing high {setup.swing_high:g}")
        fig.add_trace(go.Scatter(x=[df["time"].iloc[setup.swing_high_idx]], y=[setup.swing_high],
                                 mode="markers", marker=dict(color="red", size=10), name="Swing high"))
        for level, price in zip(sa.FIB_LEVELS, setup.fibs):
            fig.add_hline(y=price, line_dash="dot", annotation_text=f"Fib {level} = {price:g}")
    fig.update_layout(title=f"{symbol} ({timeframe})", xaxis_rangeslider_visible=False, height=600)
    st.plotly_chart(fig, use_container_width=True)


def place_order(symbol, side, price, margin, lev):
    """Limit entry plus 1% take-profit and 1% stop-loss, on the testnet."""
    exchange.set_leverage(lev, symbol)
    qty = float(exchange.amount_to_precision(symbol, margin * lev / price))
    price = float(exchange.price_to_precision(symbol, price))
    exit_side = "sell" if side == "buy" else "buy"
    tp = price * (0.99 if side == "sell" else 1.01)
    sl = price * (1.01 if side == "sell" else 0.99)
    exchange.create_order(symbol, "limit", side, qty, price)
    exchange.create_order(symbol, "TAKE_PROFIT_MARKET", exit_side, qty, None,
                          params={"stopPrice": exchange.price_to_precision(symbol, tp), "reduceOnly": True})
    exchange.create_order(symbol, "STOP_MARKET", exit_side, qty, None,
                          params={"stopPrice": exchange.price_to_precision(symbol, sl), "reduceOnly": True})
    return qty


def section(direction):
    title = "BEARISH 📉 (sell setups)" if direction == "short" else "BULLISH 📈 (buy setups)"
    side = "sell" if direction == "short" else "buy"
    st.header(title)
    rows, cache = [], {}
    with st.spinner("Scanning..."):
        for symbol, tf in itertools.product(chosen, frames):
            try:
                df, setup = build_setup(symbol, tf, direction)
            except Exception as err:
                st.warning(f"{symbol} {tf}: {err}")
                continue
            if setup is None:
                continue
            cache[(symbol, tf)] = (df, setup)
            fibs = setup.fibs + [None] * (3 - len(setup.fibs))
            rows.append({"Coin": symbol, "TF": tf, "Price": setup.last_price,
                         "Swing high": setup.swing_high, "Swing low": setup.swing_low,
                         "Fib 0.5": fibs[0], "Fib 0.618": fibs[1], "Fib 0.764": fibs[2],
                         "Setup": "✅" if setup.found else "—"})
    if not rows:
        st.write("No data.")
        return
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    options = [f"{r['Coin']} | {r['TF']}" for r in rows]
    pick = st.selectbox("Row", options, key=f"pick_{direction}")
    symbol, tf = [p.strip() for p in pick.split("|")]
    df, setup = cache[(symbol, tf)]

    c1, c2 = st.columns(2)
    if c1.button("📊 Show chart", key=f"plot_{direction}"):
        plot(df, setup, symbol, tf)

    confirm = c2.checkbox(f"I want to place testnet {side} orders for {symbol}", key=f"confirm_{direction}")
    if c2.button(f"Place {side} orders", key=f"order_{direction}", disabled=not confirm):
        if not (api_key and api_secret):
            st.error("Add your testnet API key and secret in the sidebar first.")
        elif not setup.found:
            st.warning("No complete swing setup for this row.")
        else:
            checks = sa.entry_checks(setup, df["high"].iloc[-1], df["low"].iloc[-1])
            for price, ok, reason in checks:
                if not ok:
                    st.warning(f"Skipped {price:g}: {reason}")
                    continue
                try:
                    qty = place_order(symbol, side, price, cost, leverage)
                    st.success(f"Testnet {side} {qty} {symbol} at {price:g} (+TP/SL 1%)")
                except Exception as err:
                    st.error(f"Order at {price:g} failed: {err}")


tab_short, tab_long = st.tabs(["📉 Bearish", "📈 Bullish"])
with tab_short:
    section("short")
with tab_long:
    section("long")

st.caption(f"Updated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC · For learning only, not financial advice.")
