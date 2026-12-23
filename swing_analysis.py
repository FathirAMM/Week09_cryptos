"""Swing-high / swing-low and Fibonacci logic, with no Streamlit or exchange code.

Two setups:
- "short" (bearish): find the lowest low, then the swing high BEFORE it.
  Price bounced from the low; we look for sell entries on the Fibonacci levels above.
- "long" (bullish): find the lowest low, then the swing high AFTER it.
  We look for buy entries on the Fibonacci levels below the current price.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import numpy as np

FIB_LEVELS = (0.5, 0.618, 0.764)  # measured up from the swing low


def moving_average(values: Sequence[float], n: int) -> np.ndarray:
    """Trailing simple moving average; the first values use as many points as exist."""
    arr = np.asarray(values, dtype=float)
    if n < 1:
        raise ValueError("n must be >= 1")
    cumsum = np.cumsum(np.insert(arr, 0, 0.0))
    idx = np.arange(1, len(arr) + 1)
    start = np.maximum(idx - n, 0)
    return (cumsum[idx] - cumsum[start]) / (idx - start)


def local_maxima(values: Sequence[float]) -> np.ndarray:
    """Indices of peaks (like scipy.signal.find_peaks with no options).

    A flat top counts once, at its middle. Edges never count.
    """
    x = np.asarray(values, dtype=float)
    peaks = []
    i, n = 1, len(x)
    while i < n - 1:
        if x[i - 1] < x[i]:
            j = i
            while j + 1 < n and x[j + 1] == x[i]:
                j += 1
            if j + 1 < n and x[j + 1] < x[i]:
                peaks.append((i + j) // 2)
            i = j + 1
        else:
            i += 1
    return np.array(peaks, dtype=int)


def fib_levels(swing_low: float, swing_high: float, levels=FIB_LEVELS) -> List[float]:
    return [round(swing_low + level * (swing_high - swing_low), 8) for level in levels]


def find_swing_low(lows: Sequence[float], swing_percent: float):
    """Lowest low, if it sits at least swing_percent % below the latest low. Else None."""
    lows = np.asarray(lows, dtype=float)
    if lows.size == 0:
        return None
    idx = int(np.argmin(lows))
    value = float(lows[idx])
    if value <= lows[-1] * (100 - swing_percent) / 100:
        return idx, value
    return None


def find_swing_high(
    highs: Sequence[float],
    low_idx: int,
    swing_low: float,
    smooth: int,
    current_price: float,
    swing_percent: float,
    direction: str = "short",
):
    """Find the swing high before ("short") or after ("long") the swing low.

    A peak counts if it is at least swing_percent % above the current price and the
    current price is still below the top Fibonacci level. Returns (index, value) or None.
    """
    highs = np.asarray(highs, dtype=float)
    smooth_highs = moving_average(highs, smooth)
    offset = 0 if direction == "short" else low_idx
    window = smooth_highs[:low_idx] if direction == "short" else smooth_highs[low_idx:]
    peaks = local_maxima(window)
    if direction == "short":
        peaks = peaks[::-1]  # nearest peak before the low first

    for peak in peaks:
        start = offset + max(int(peak) - smooth + 1, 0)
        stop = offset + int(peak) + 1
        segment = highs[start:stop]
        if segment.size == 0:
            continue
        value = float(segment.max())
        idx = start + int(segment.argmax())
        if value < current_price * (100 + swing_percent) / 100:
            continue
        if current_price >= max(fib_levels(swing_low, value)):
            continue  # price already beyond the zone: try the next peak
        return idx, value
    return None


@dataclass
class Setup:
    direction: str
    last_price: float
    swing_low: Optional[float] = None
    swing_low_idx: Optional[int] = None
    swing_high: Optional[float] = None
    swing_high_idx: Optional[int] = None
    fibs: List[float] = field(default_factory=list)

    @property
    def found(self) -> bool:
        return self.swing_high is not None


def analyze(highs, lows, closes, smooth: int, swing_percent: float, direction: str = "short",
            last_price: Optional[float] = None) -> Setup:
    closes = np.asarray(closes, dtype=float)
    price = float(last_price if last_price is not None else closes[-1])
    setup = Setup(direction=direction, last_price=price)
    low = find_swing_low(lows, swing_percent)
    if low is None:
        return setup
    setup.swing_low_idx, setup.swing_low = low
    high = find_swing_high(highs, low[0], low[1], smooth, float(closes[-1]), swing_percent, direction)
    if high is None:
        return setup
    setup.swing_high_idx, setup.swing_high = high
    setup.fibs = fib_levels(setup.swing_low, setup.swing_high)
    return setup


def entry_checks(setup: Setup, last_high: float, last_low: float):
    """For each Fibonacci level, say whether it is a valid limit entry right now.

    short: sell above the current price and below the latest candle high.
    long:  buy below the current price and below the latest candle low.
    Returns a list of (price, ok, reason).
    """
    results = []
    for price in setup.fibs:
        if setup.direction == "short":
            ok = setup.last_price < price < last_high
            reason = "ok" if ok else "needs: current price < level < latest high"
        else:
            ok = price < setup.last_price and price < last_low
            reason = "ok" if ok else "needs: level < current price and < latest low"
        results.append((price, ok, reason))
    return results
