import argparse
import pandas as pd
import yaml
from src.data_fetcher import fetch_ohlcv, resample_ohlcv
from src.indicators import sma, rsi, atr
from src.signals import detect_trend_with_lookback, generate_signals
from src.visualize import plot_signals
from src.backtest import simulate_trades, atr_stop_target_strategy, hybrid_stop_target_strategy, swing_stop_target_strategy

def main():
    parser = argparse.ArgumentParser(description='BPCL OHLCV Signal Tool')
    parser.add_argument('--mode', choices=['backtest', 'live'], default=None, help='Run mode: backtest or live')
    parser.add_argument('--config', type=str, default='config.yaml', help='Path to config file')
    parser.add_argument('--ticker', type=str, help='Ticker symbol (overrides config)')
    parser.add_argument('--tickers', type=lambda s: s.split(','), help='Comma-separated list of tickers (overrides config)')
    parser.add_argument('--period', type=str, help='Data fetch period (overrides config)')
    parser.add_argument('--interval', type=str, help='Data fetch interval (overrides config)')
    parser.add_argument('--resample_to', type=str, help='Resample to this interval (overrides config)')
    parser.add_argument('--sma_fast', type=int, help='Fast SMA period (overrides config)')
    parser.add_argument('--sma_slow', type=int, help='Slow SMA period (overrides config)')
    parser.add_argument('--rsi_period', type=int, help='RSI period (overrides config)')
    parser.add_argument('--atr_period', type=int, help='ATR period (overrides config)')
    parser.add_argument('--lookback', type=int, help='Lookback bars for trend confirmation (overrides config)')
    parser.add_argument('--stop_loss_atr', type=float, help='Stop loss ATR multiple (overrides config)')
    parser.add_argument('--take_profit_atr', type=float, help='Take profit ATR multiple (overrides config)')
    parser.add_argument('--plot', dest='plot', action='store_true', help='Enable plotting (overrides config)')
    parser.add_argument('--no-plot', dest='plot', action='store_false', help='Disable plotting (overrides config)')
    parser.set_defaults(plot=None)
    parser.add_argument('--trailing-atr-mode', choices=['fixed', 'dynamic'], help='ATR mode: use ATR at entry (fixed) or at each bar (dynamic)')
    parser.add_argument('--ratcheting-stop', dest='ratcheting_stop', action='store_true', help='Enable ratcheting/trailing stop loss (overrides config)')
    parser.add_argument('--no-ratcheting-stop', dest='ratcheting_stop', action='store_false', help='Disable ratcheting/trailing stop loss (overrides config)')
    parser.set_defaults(ratcheting_stop=None)
    parser.add_argument('--trend-slope-window', type=int, help='Bars to check for fast SMA slope (trend affirmation)')
    parser.add_argument('--capital-fraction-per-trade', type=float, help='Fraction of capital to use per trade (0.0-1.0)')
    parser.add_argument('--initial-capital', type=float, help='Initial capital for backtest')
    parser.add_argument('--debug', action='store_true', help='Enable debug output (overrides config)')
    parser.add_argument('--stop-target-strategy', type=str, choices=['atr', 'hybrid', 'swing', 'all'], default=None, help='Stop/target strategy: atr, hybrid, swing, or all')
    args = parser.parse_args()

    # Load config
    with open(args.config, 'r') as f:
        config = yaml.safe_load(f)

    # Override config with CLI args if provided
    # Ticker(s)
    if args.tickers:
        tickers = args.tickers
    elif 'tickers' in config:
        tickers = config['tickers']
    elif args.ticker:
        tickers = [args.ticker]
    elif 'ticker' in config:
        tickers = [config['ticker']]
    else:
        tickers = ['BPCL.NS']

    period = args.period or config.get('period', '180d')
    interval = args.interval or config.get('interval', '1h')
    resample_to = args.resample_to or config.get('resample_to', '4h')
    indicators = config.get('indicators', {})
    sma_fast = args.sma_fast or indicators.get('sma_fast', 44)
    sma_slow = args.sma_slow or indicators.get('sma_slow', 200)
    rsi_period = args.rsi_period or indicators.get('rsi_period', 14)
    atr_period = args.atr_period or indicators.get('atr_period', 14)
    signals = config.get('signals', {})
    lookback = args.lookback or signals.get('min_bars_since_crossover', 3)
    trend_slope_window = args.trend_slope_window or signals.get('trend_slope_window', 3)
    backtest = config.get('backtest', {})
    stop_loss_atr = args.stop_loss_atr or backtest.get('stop_loss_atr', 1.5)
    take_profit_atr = args.take_profit_atr or backtest.get('take_profit_atr', 2.0)
    # Trailing ATR mode
    trailing_atr_mode = args.trailing_atr_mode or backtest.get('trailing_atr_mode', 'fixed')
    # Ratcheting stop
    if args.ratcheting_stop is not None:
        ratcheting_stop = args.ratcheting_stop
    elif 'ratcheting_stop' in backtest:
        ratcheting_stop = backtest['ratcheting_stop']
    elif 'ratcheting_stop' in config:
        ratcheting_stop = config['ratcheting_stop']
    else:
        ratcheting_stop = True  # Default to True for safety
    # Plot toggle
    plot = args.plot if args.plot is not None else config.get('plot', True)
    mode = args.mode or 'backtest'
    debug = args.debug or config.get('debug', False)
    debug_trade = args.debug or config.get('debug_trade', False)
    # Capital growth config
    backtest = config.get('backtest', {})
    capital_fraction_per_trade = args.capital_fraction_per_trade if args.capital_fraction_per_trade is not None else backtest.get('capital_fraction_per_trade', 0.5)
    initial_capital = args.initial_capital if args.initial_capital is not None else backtest.get('initial_capital', 100000)

    # Loop over all tickers
    for ticker in tickers:
        print(f"\n=== Running pipeline for {ticker} ===")
        # Fetch and resample data
        df = fetch_ohlcv(ticker=ticker, period=period, interval=interval, debug=debug)
        if df is None:
            print(f'Failed to fetch data for {ticker}.')
            continue
        if resample_to:
            df = resample_ohlcv(df, rule=resample_to)
        if df is None:
            print(f'Failed to resample data for {ticker}.')
            continue
        # Defensive: If columns are MultiIndex, flatten and log a warning (should not happen)
        if isinstance(df.columns, pd.MultiIndex):
            print(f"[WARNING] DataFrame columns are MultiIndex for {ticker}. Flattening columns.")
            df.columns = df.columns.get_level_values(0)
        # Defensive: Check required columns
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        if not all(col in df.columns for col in required_cols):
            print(f"[ERROR] Missing required columns for {ticker}: {df.columns}")
            continue
        # Each ticker's DataFrame is always flat columns: 'Open', 'High', 'Low', 'Close', 'Volume', ...
        df_ticker = df
        # Calculate indicators
        df_ticker[f'SMA{str(sma_fast)}'] = sma(df_ticker['Close'], sma_fast)
        df_ticker[f'SMA{str(sma_slow)}'] = sma(df_ticker['Close'], sma_slow)
        df_ticker[f'RSI{str(rsi_period)}'] = rsi(df_ticker['Close'], rsi_period)
        df_ticker[f'ATR{str(atr_period)}'] = atr(df_ticker, atr_period)
        # Trend logic
        df_ticker['Trend'] = detect_trend_with_lookback(df_ticker, f'SMA{str(sma_fast)}', f'SMA{str(sma_slow)}', lookback=lookback, slope_window=trend_slope_window)
        # Signal generation
        signal_params = config.get('signal_params', {})
        df_ticker = generate_signals(
            df_ticker,
            params=signal_params,
            trend_col='Trend',
            sma_fast_col=f'SMA{str(sma_fast)}',
            sma_slow_col=f'SMA{str(sma_slow)}',
            rsi_col=f'RSI{str(rsi_period)}'
        )

        if mode == 'backtest':
            print(f"Running backtest for {ticker}...")
        # Determine stop/target strategy from CLI or config
        stop_target_strategy_name = args.stop_target_strategy if args.stop_target_strategy is not None else backtest.get('stop_target_strategy', 'atr')
        # Select stop/target strategy function
        stop_target_strategy = atr_stop_target_strategy  # Default
        if stop_target_strategy_name == 'atr':
            stop_target_strategy = atr_stop_target_strategy
        elif stop_target_strategy_name == 'hybrid':
            stop_target_strategy = hybrid_stop_target_strategy
        elif stop_target_strategy_name == 'swing':
            stop_target_strategy = swing_stop_target_strategy

        # Batch evaluation: run all strategies if requested
        if stop_target_strategy_name == 'all':
            for strat_name, strat_func in [
                ('atr', atr_stop_target_strategy),
                ('hybrid', hybrid_stop_target_strategy),
                ('swing', swing_stop_target_strategy)
            ]:
                # (rest of the code unchanged)
                print(f"\n--- {strat_name.upper()} strategy ---")
                stats = simulate_trades(
                    df_ticker,
                    ticker,
                    atr_col=f'ATR{str(atr_period)}',
                    stop_loss_atr=stop_loss_atr,
                    take_profit_atr=take_profit_atr,
                    trailing_atr_mode=trailing_atr_mode,
                    ratcheting_stop=ratcheting_stop,
                    debug=debug,
                    debug_trade=debug_trade,
                    initial_capital=initial_capital,
                    capital_fraction_per_trade=capital_fraction_per_trade,
                    stop_target_strategy=strat_func
                )
                print(f"Summary for {ticker} ({strat_name}):")
                print(f"  Total Trades: {stats.get('total_trades', 0)}")
                print(f"  Wins: {stats.get('wins', 0)}")
                print(f"  Losses: {stats.get('losses', 0)}")
                print(f"  Win Rate: {stats.get('win_rate', 0):.2f}%")
                print(f"  Avg PnL: {stats.get('avg_pnl', 0):.2f}")
                print(f"  Final Capital: {stats.get('final_capital', 0):.2f}")
                print(f"  Total Return: {stats.get('total_return', 0):.2f}%")
                print(f"  Max Drawdown: {stats.get('max_drawdown', 0):.2f}%")
            continue

        stats = simulate_trades(
                 df_ticker,
                 ticker,
                 atr_col=f'ATR{str(atr_period)}',
                 stop_loss_atr=stop_loss_atr,
                 take_profit_atr=take_profit_atr,
                 trailing_atr_mode=trailing_atr_mode,
                 ratcheting_stop=ratcheting_stop,
                 debug=debug,
                 debug_trade=debug_trade,
                 initial_capital=initial_capital,
                 capital_fraction_per_trade=capital_fraction_per_trade,
                 stop_target_strategy=stop_target_strategy
             )
        print(f"Summary for {ticker}:")
        print(f"  Total Trades: {stats.get('total_trades', 0)}")
        print(f"  Wins: {stats.get('wins', 0)}")
        print(f"  Losses: {stats.get('losses', 0)}")
        print(f"  Win Rate: {stats.get('win_rate', 0):.2f}%")
        print(f"  Avg PnL: {stats.get('avg_pnl', 0):.2f}")
        print(f"  Final Capital: {stats.get('final_capital', 0):.2f}")
        print(f"  Total Return: {stats.get('total_return', 0):.2f}%")
        print(f"  Max Drawdown: {stats.get('max_drawdown', 0):.2f}%")
        if plot:
            plot_signals(df_ticker, close_col='Close', sma_fast_col=f'SMA{str(sma_fast)}', sma_slow_col=f'SMA{str(sma_slow)}', signal_col='Signal')
        elif mode == 'live':
            last_signal = df.dropna(subset=['Signal']).iloc[-1] if not df.dropna(subset=['Signal']).empty else None
            if last_signal is not None:
                print(f"Latest Signal for {ticker}: {last_signal['Signal']} at {last_signal.name} (Close: {last_signal['Close']})")
            else:
                print(f"No signal generated in the latest data for {ticker}.")
            if plot:
                plot_signals(df_ticker.tail(50), close_col='Close', sma_fast_col=f'SMA{str(sma_fast)}', sma_slow_col=f'SMA{str(sma_slow)}', signal_col='Signal')

    # (see above for new multi-ticker loop and plot toggle)


if __name__ == '__main__':
    main()
