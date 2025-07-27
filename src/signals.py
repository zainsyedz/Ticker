import pandas as pd
from typing import Optional, List

def detect_trend_with_lookback(df: pd.DataFrame, sma_fast_col: str, sma_slow_col: str, lookback: int, slope_window: int = 3) -> List[Optional[str]]:
    """
    Returns a list with 'bullish', 'bearish', or None for each row,
    depending on whether the trend is established (crossover not within lookback)
    and the fast SMA is rising/falling over the slope window.
    """
    trend = [None] * len(df)
    last_bullish_idx = None
    last_bearish_idx = None
    for i in range(1, len(df)):
        prev_fast = df.iloc[i-1][sma_fast_col]
        prev_slow = df.iloc[i-1][sma_slow_col]
        curr_fast = df.iloc[i][sma_fast_col]
        curr_slow = df.iloc[i][sma_slow_col]
        # Detect crossovers
        if prev_fast <= prev_slow and curr_fast > curr_slow:
            last_bullish_idx = i
        elif prev_fast >= prev_slow and curr_fast < curr_slow:
            last_bearish_idx = i
        # Assign trend if not within lookback and slope window is available
        if i >= slope_window:
            fast_sma_past = df.iloc[i-slope_window][sma_fast_col]
            if curr_fast > curr_slow and (last_bullish_idx is not None) and (i - last_bullish_idx > lookback) and (curr_fast > fast_sma_past):
                trend[i] = 'bullish'
            elif curr_fast < curr_slow and (last_bearish_idx is not None) and (i - last_bearish_idx > lookback) and (curr_fast < fast_sma_past):
                trend[i] = 'bearish'
            else:
                trend[i] = None
        else:
            trend[i] = None
    return trend

def generate_signals(df: pd.DataFrame, trend_col: str = 'Trend', sma44_col: str = 'SMA44') -> pd.DataFrame:
    """
    Adds a 'Signal' column to the DataFrame with values:
    'BUY', 'SELL', or None based on trend, candle color, and SMA44 within high/low.
    """
    signals = []
    for i, row in df.iterrows():
        trend = row.get(trend_col)
        open_ = row['Open']
        close = row['Close']
        high = row['High']
        low = row['Low']
        sma44 = row[sma44_col]
        # BUY: bullish, green candle, SMA44 between high/low
        if trend == 'bullish' and close > open_ and low <= sma44 <= high:
            signals.append('BUY')
        # SELL: bearish, red candle, SMA44 between high/low
        elif trend == 'bearish' and close < open_ and low <= sma44 <= high:
            signals.append('SELL')
        else:
            signals.append(None)
    df = df.copy()
    df['Signal'] = signals
    return df
