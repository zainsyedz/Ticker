import plotext as plt
import pandas as pd

def plot_signals(df: pd.DataFrame, close_col: str = 'Close', sma_fast_col: str = 'SMA44', sma_slow_col: str = 'SMA200', signal_col: str = 'Signal'):
    """
    Plots Close, SMA44 (blue), SMA200 (yellow),
    BUY signals (cyan +), SELL signals (yellow x),
    and overlays green/red dots for candle color.
    """
    # Only keep rows where all required columns are not NaN
    plot_df = df[[close_col, sma_fast_col, sma_slow_col, 'Open']].dropna()
    if plot_df.empty:
        print("Nothing to plot: no data after filtering for NaNs in price/SMAs.")
        return

    x = [d.strftime('%d/%m/%Y') for d in plot_df.index]
    close = plot_df[close_col].tolist()
    sma_fast = plot_df[sma_fast_col].tolist()
    sma_slow = plot_df[sma_slow_col].tolist()

    # Candle color dots
    dots = []
    dot_colors = []
    for i, row in plot_df.iterrows():
        if row['Close'] > row['Open']:
            dots.append(row['Close'])
            dot_colors.append('green')
        elif row['Close'] < row['Open']:
            dots.append(row['Close'])
            dot_colors.append('red')
        else:
            dots.append(row['Close'])
            dot_colors.append('white')

    # Signal markers (use original df, not plot_df, to find signals)
    signal_df = df.dropna(subset=[signal_col])
    buy_x, buy_y = [], []
    sell_x, sell_y = [], []
    for i, row in signal_df.iterrows():
        date_str = i.strftime('%d/%m/%Y')
        if row[signal_col] == 'BUY':
            buy_x.append(date_str)
            buy_y.append(row[close_col])
        elif row[signal_col] == 'SELL':
            sell_x.append(date_str)
            sell_y.append(row[close_col])

    plt.clf()
    if x and close:
        plt.plot(x, close, label='Close', color='white')
    if x and sma_fast:
        plt.plot(x, sma_fast, label=sma_fast_col, color='blue')
    if x and sma_slow:
        plt.plot(x, sma_slow, label=sma_slow_col, color='yellow')
    # Dots for candle color
    for color in ['green', 'red', 'white']:
        dot_x = [x[i] for i, c in enumerate(dot_colors) if c == color]
        dot_y = [dots[i] for i, c in enumerate(dot_colors) if c == color]
        if dot_x and dot_y:
            plt.scatter(dot_x, dot_y, marker='dot', color=color, label=f'{color.capitalize()} Candle')
    # Signal markers
    if buy_x and buy_y:
        plt.scatter(buy_x, buy_y, marker='+', color='cyan', label='BUY Signal')
    if sell_x and sell_y:
        plt.scatter(sell_x, sell_y, marker='x', color='yellow', label='SELL Signal')
    plt.title('BPCL 4H OHLCV with Signals')
    plt.xlabel('Date')
    plt.ylabel('Price')
    plt.show()
