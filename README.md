# 📊 Binance Futures Swing Analyzer

A Streamlit dashboard that scans many coins and timeframes at once on the **Binance Futures
testnet**, finds swing highs and lows, and works out Fibonacci entry levels for both
bearish (sell) and bullish (buy) setups. You can chart any row and place **test** orders.

> 🧪 **Testnet only.** The app always runs in sandbox mode, so orders use fake money.
> This is a learning project, not financial advice.

## How the analysis works

1. **Swing low**: the lowest low in the window, if it's at least *swing %* below the latest low.
2. **Swing high**: a peak in the smoothed highs that is at least *swing %* above the current price.
   - Bearish: the nearest peak **before** the swing low.
   - Bullish: the first peak **after** the swing low.
3. **Fibonacci levels** at 0.5, 0.618 and 0.764 of the range, measured up from the swing low.
4. **Entries**: a level is used only if it makes sense right now:
   - Sell: above the current price and below the latest candle's high.
   - Buy: below the current price and below the latest candle's low.
   Each entry gets a 1% take-profit and a 1% stop-loss.

## Quick start

```bash
git clone https://github.com/FathirAMM/Week09_cryptos.git
cd Week09_cryptos
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Scanning and charts work without keys. To place test orders, create keys at
[testnet.binancefuture.com](https://testnet.binancefuture.com), then paste them in the
sidebar or set `BINANCE_TESTNET_KEY` and `BINANCE_TESTNET_SECRET`.

## Project layout

```
app.py             Streamlit UI, exchange calls, orders (testnet)
swing_analysis.py  Swing / Fibonacci / entry logic (pure, tested)
tests/             Offline unit tests
```

## Run the tests

```bash
python -m unittest discover -s tests -v
```
