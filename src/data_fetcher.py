import yfinance as yf
import pandas as pd
from typing import Optional

def fetch_ohlcv(ticker: str, period: str, interval: str, debug: bool = False) -> Optional[pd.DataFrame]:
    """
    Fetches OHLCV data for the given ticker, period, and interval using yfinance.
    Returns a pandas DataFrame with columns: Open, High, Low, Close, Volume, and Datetime index.
    """
    try:
        df = yf.download(ticker, period=period, interval=interval, auto_adjust=False, progress=False)
        print(f"Fetching: ticker={ticker}, period={period}, interval={interval}")
        if debug:
            print(f"Fetched DataFrame shape: {df.shape}")
            print(f"Fetched DataFrame columns: {df.columns}")
            if not df.empty:
                print(f"First index: {df.index[0]}, Last index: {df.index[-1]}")
                print("First 3 rows:")
                print(df.head(3))
                print("Last 3 rows:")
                print(df.tail(3))
        # Flatten MultiIndex columns if present
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if df.empty:
            print(f"No data fetched for {ticker}.")
            return None
        # Ensure columns are present
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        if not all(col in df.columns for col in required_cols):
            print(f"Missing columns in fetched data: {df.columns}")
            return None
        # Drop rows with missing values
        df = df.dropna(subset=required_cols)
        return df
    except Exception as e:
        print(f"Error fetching data: {e}")
        return None

def resample_ohlcv(df: pd.DataFrame, rule: str) -> Optional[pd.DataFrame]:
    """
    Resamples OHLCV DataFrame to a new timeframe (e.g., 4H for 4-hour candles).
    Returns a new DataFrame with the same columns and resampled index.
    """
    if df is None or df.empty:
        print("Input DataFrame is empty or None.")
        return None
    ohlc_dict = {
        'Open': 'first',
        'High': 'max',
        'Low': 'min',
        'Close': 'last',
        'Volume': 'sum',
    }
    df_resampled = df.resample(rule).agg(ohlc_dict)
    df_resampled = df_resampled.dropna(subset=['Open', 'High', 'Low', 'Close'])
    return df_resampled
