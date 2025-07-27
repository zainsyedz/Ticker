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

def generate_signals(
    df: pd.DataFrame,
    params: dict,
    trend_col: str = 'Trend',
    sma_fast_col: str = 'SMA44',
    sma_slow_col: str = 'SMA200',
    rsi_col: str = 'RSI',
) -> pd.DataFrame:
    """
    Adds a 'Signal' column to the DataFrame with values:
    'BUY', 'SELL', or None based on composite entry logic.
    All numeric thresholds are read from params.
    """
    trend_lookback = params.get('trend_lookback', 5)
    sma_fast_window = params.get('sma_fast_window', 44)
    sma_slow_window = params.get('sma_slow_window', 200)
    rsi_overbought = params.get('rsi_overbought', 75)
    min_bars_since_crossover = params.get('min_bars_since_crossover', 10)
    trend_slope_window = params.get('trend_slope_window', 3)

    signals = []
    df = df.reset_index(drop=True)  # Ensure integer index for safe iloc
    pullback_window = params.get('pullback_window', 3)
    for i, row in df.iterrows():
        trend = row.get(trend_col)
        open_ = row['Open']
        close = row['Close']
        high = row['High']
        low = row['Low']
        sma_fast = row[sma_fast_col]
        sma_slow = row[sma_slow_col]
        rsi = row.get(rsi_col, None)

        # --- BUY ENTRY LOGIC ---
        # 1. Bullish regime, price above SMA fast, pulling back (N-bar downward closes), green candle closes above SMA fast
        buy_signal = False
        if trend == 'bullish':
            # Check for N-bar pullback: last N closes before current are strictly decreasing
            if i >= pullback_window:
                pullback_closes = [df.iloc[i-j]['Close'] for j in range(pullback_window, 0, -1)]
                is_pullback = all(pullback_closes[j] > pullback_closes[j+1] for j in range(len(pullback_closes)-1))
            else:
                is_pullback = False
            # Green candle closes above SMA fast, after pullback
            if close > sma_fast and is_pullback and close > open_:
                buy_signal = True
            # 2. Alternative: price hits SMA slow (support)
            if not buy_signal and abs(close - sma_slow) / sma_slow < 0.002:  # within 0.2% of SMA slow
                buy_signal = True
        # --- SELL ENTRY LOGIC ---
        # 3. Bullish regime, price > SMA fast > SMA slow, RSI > rsi_overbought, red candle
        sell_signal = False
        if trend == 'bullish' and close > sma_fast > sma_slow and rsi is not None:
            if rsi > rsi_overbought and close < open_:
                sell_signal = True
        # --- Assign signal ---
        if buy_signal:
            signals.append('BUY')
        elif sell_signal:
            signals.append('SELL')
        else:
            signals.append(None)
    df['Signal'] = signals
    return df
