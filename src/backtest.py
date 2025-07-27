import pandas as pd
from typing import Optional, Dict, Callable

def atr_stop_target_strategy(trade_state: dict) -> dict:
    """
    ATR-based stop/target strategy. Supports trailing/ratcheting if enabled in trade_state.
    """
    signal = trade_state['signal']
    entry_price = trade_state['entry_price']
    atr_entry = trade_state['atr_entry']
    stop_loss_atr = trade_state['stop_loss_atr']
    take_profit_atr = trade_state['take_profit_atr']
    trailing_atr_mode = trade_state.get('trailing_atr_mode', 'fixed')
    ratcheting_stop = trade_state.get('ratcheting_stop', True)
    atr_used = trade_state.get('atr_used', atr_entry)
    max_price = trade_state.get('max_price', entry_price)
    min_price = trade_state.get('min_price', entry_price)
    stop_loss = trade_state.get('stop_loss', None)
    take_profit = trade_state.get('take_profit', None)
    # Initial stop/target
    if stop_loss is None or take_profit is None:
        stop_loss = entry_price - stop_loss_atr * atr_entry if signal == 'BUY' else entry_price + stop_loss_atr * atr_entry
        take_profit = entry_price + take_profit_atr * atr_entry if signal == 'BUY' else entry_price - take_profit_atr * atr_entry
    # Trailing logic
    if ratcheting_stop:
        if signal == 'BUY':
            stop_loss = max(stop_loss, max_price - stop_loss_atr * atr_used)
        elif signal == 'SELL':
            stop_loss = min(stop_loss, min_price + stop_loss_atr * atr_used)
    return {'stop_loss': stop_loss, 'take_profit': take_profit}

def hybrid_stop_target_strategy(trade_state: dict) -> dict:
    """
    Hybrid: No trailing until target or stop is reached, then target becomes stop and trailing begins.
    """
    signal = trade_state['signal']
    entry_price = trade_state['entry_price']
    atr_entry = trade_state['atr_entry']
    stop_loss_atr = trade_state['stop_loss_atr']
    take_profit_atr = trade_state['take_profit_atr']
    atr_used = trade_state.get('atr_used', atr_entry)
    max_price = trade_state.get('max_price', entry_price)
    min_price = trade_state.get('min_price', entry_price)
    stop_loss = trade_state.get('stop_loss', None)
    take_profit = trade_state.get('take_profit', None)
    j = trade_state.get('j', 0)
    # Initial stop/target
    if stop_loss is None or take_profit is None:
        stop_loss = entry_price - stop_loss_atr * atr_entry if signal == 'BUY' else entry_price + stop_loss_atr * atr_entry
        take_profit = entry_price + take_profit_atr * atr_entry if signal == 'BUY' else entry_price - take_profit_atr * atr_entry
    # Hybrid logic: after target is reached, stop loss becomes the old target and starts trailing
    # We'll use a flag in trade_state to track if target was reached
    if 'hybrid_trailing' not in trade_state:
        trade_state['hybrid_trailing'] = False
    if not trade_state['hybrid_trailing']:
        # Check if price has crossed target (simulate bar crossing)
        high = trade_state.get('high', entry_price)
        low = trade_state.get('low', entry_price)
        if (signal == 'BUY' and high >= take_profit) or (signal == 'SELL' and low <= take_profit):
            trade_state['hybrid_trailing'] = True
            # Lock in at least the target as stop
            stop_loss = take_profit
    if trade_state['hybrid_trailing']:
        # Now trail stop as in ATR trailing
        if signal == 'BUY':
            stop_loss = max(stop_loss, max_price - stop_loss_atr * atr_used)
        elif signal == 'SELL':
            stop_loss = min(stop_loss, min_price + stop_loss_atr * atr_used)
    return {'stop_loss': stop_loss, 'take_profit': take_profit}

def swing_stop_target_strategy(trade_state: dict) -> dict:
    """
    Swing-high/low stop: Use most recent swing high/low as stop.
    """
    signal = trade_state['signal']
    entry_price = trade_state['entry_price']
    stop_lookback = 5  # configurable if needed
    df = trade_state['df']
    idx = trade_state['j'] if 'j' in trade_state else trade_state['idx']
    stop_loss = None
    take_profit = trade_state.get('take_profit', None)
    atr_entry = trade_state['atr_entry']
    take_profit_atr = trade_state['take_profit_atr']
    if take_profit is None:
        take_profit = entry_price + take_profit_atr * atr_entry if signal == 'BUY' else entry_price - take_profit_atr * atr_entry
    if signal == 'BUY':
        # Most recent swing low
        lookback_lows = df.iloc[max(0, idx-stop_lookback):idx]['Low']
        if not lookback_lows.empty:
            stop_loss = lookback_lows.min()
        else:
            stop_loss = entry_price - 1.5 * atr_entry
    elif signal == 'SELL':
        # Most recent swing high
        lookback_highs = df.iloc[max(0, idx-stop_lookback):idx]['High']
        if not lookback_highs.empty:
            stop_loss = lookback_highs.max()
        else:
            stop_loss = entry_price + 1.5 * atr_entry
    return {'stop_loss': stop_loss, 'take_profit': take_profit}

def simulate_trades(
    df: pd.DataFrame,
    ticker: str,
    signal_col: str = 'Signal',
    atr_col: str = 'ATR14',
    stop_loss_atr: float = 1.5,
    take_profit_atr: float = 2.0,
    trailing_atr_mode: str = 'fixed',
    ratcheting_stop: bool = True,
    debug: bool = False,
    debug_trade: bool = False,
    initial_capital: float = 100000,
    capital_fraction_per_trade: float = 0.5,
    stop_target_strategy: Callable[[dict], dict] = None
) -> Dict[str, float]:
    """
    Simulates trades based on signals, using pluggable stop/target strategy.
    Returns stats: win rate, total trades, avg P/L, etc.
    """
    trades = []
    capital = initial_capital
    capital_curve = [capital]
    max_capital = capital
    drawdowns = []
    for idx, (i, row) in enumerate(df.iterrows()):
        signal = row.get(signal_col)
        if signal not in ['BUY', 'SELL']:
            continue
        entry_price = (row['High'] + row['Low']) / 2
        entry_time = i
        atr_entry = row.get(atr_col, None)
        if pd.isna(atr_entry) or atr_entry == 0:
            continue
        max_price = entry_price
        min_price = entry_price
        trade_state = {
            'signal': signal,
            'entry_price': entry_price,
            'entry_time': entry_time,
            'atr_entry': atr_entry,
            'row': row,
            'max_price': max_price,
            'min_price': min_price,
            'stop_loss_atr': stop_loss_atr,
            'take_profit_atr': take_profit_atr,
            'trailing_atr_mode': trailing_atr_mode,
            'ratcheting_stop': ratcheting_stop,
            'df': df,
            'idx': idx
        }
        if stop_target_strategy is not None:
            stops_targets = stop_target_strategy(trade_state)
            stop_loss = stops_targets['stop_loss']
            take_profit = stops_targets['take_profit']
        else:
            stop_loss = entry_price - stop_loss_atr * atr_entry if signal == 'BUY' else entry_price + stop_loss_atr * atr_entry
            take_profit = entry_price + take_profit_atr * atr_entry if signal == 'BUY' else entry_price - take_profit_atr * atr_entry
        exit_price = None
        result = None
        for j in range(idx+1, len(df)):
            high = df.iloc[j]['High']
            low = df.iloc[j]['Low']
            if trailing_atr_mode == 'fixed':
                atr_used = atr_entry
            else:
                atr_used = df.iloc[j][atr_col] if atr_col in df.columns else atr_entry
            trade_state.update({
                'j': j,
                'high': high,
                'low': low,
                'max_price': max(trade_state['max_price'], high) if trade_state['signal'] == 'BUY' else trade_state['max_price'],
                'min_price': min(trade_state['min_price'], low) if trade_state['signal'] == 'SELL' else trade_state['min_price'],
                'atr_used': atr_used,
                'stop_loss': stop_loss,
                'take_profit': take_profit
            })
            if stop_target_strategy is not None:
                stops_targets = stop_target_strategy(trade_state)
                stop_loss = stops_targets['stop_loss']
                take_profit = stops_targets['take_profit']
            if debug:
                print(f"[DEBUG] ATR is {atr_used}")
                print(f"[DEBUG] {signal}: At {entry_price} on {entry_time} with target at {take_profit} and stop loss at {stop_loss}")
            if signal == 'BUY':
                trade_state['max_price'] = max(trade_state['max_price'], high)
                if low <= stop_loss:
                    exit_price = stop_loss
                    result = 'loss'
                    if debug:
                        print(f"[DEBUG] BUY: Stop loss hit at {exit_price:.2f} (idx {j})")
                    break
                elif high >= take_profit:
                    exit_price = take_profit
                    result = 'win'
                    if debug:
                        print(f"[DEBUG] BUY: Take profit hit at {exit_price:.2f} (idx {j})")
                    break
            elif signal == 'SELL':
                trade_state['min_price'] = min(trade_state['min_price'], low)
                if high >= stop_loss:
                    exit_price = stop_loss
                    result = 'loss'
                    if debug:
                        print(f"[DEBUG] SELL: Stop loss hit at {exit_price:.2f} (idx {j})")
                    break
                elif low <= take_profit:
                    exit_price = take_profit
                    result = 'win'
                    if debug:
                        print(f"[DEBUG] SELL: Take profit hit at {exit_price:.2f} (idx {j})")
                    break
        if exit_price is not None:
            pnl = (exit_price - entry_price) if signal == 'BUY' else (entry_price - exit_price)
            exit_time = df.index[j]
            if (signal == 'BUY' and exit_price > entry_price) or (signal == 'SELL' and exit_price < entry_price):
                result = 'win'
            elif exit_price == entry_price:
                result = 'breakeven'
            else:
                result = 'loss'
            position_size = capital * capital_fraction_per_trade
            pct_return = pnl / entry_price
            trade_pnl = position_size * pct_return
            capital_before = capital
            capital += trade_pnl
            capital_curve.append(capital)
            max_capital = max(max_capital, capital)
            drawdown = (max_capital - capital) / max_capital if max_capital > 0 else 0
            drawdowns.append(drawdown)
            trades.append({
                'signal': signal,
                'entry': entry_price,
                'entry_time': entry_time,
                'exit': exit_price,
                'exit_time': exit_time,
                'result': result,
                'pnl': pnl,
                'position_size': position_size,
                'pct_return': pct_return,
                'trade_pnl': trade_pnl,
                'capital_before': capital_before,
                'capital_after': capital
            })
            if debug_trade:
                print(f"[TRADE] {signal} at {entry_price:.2f} on {entry_time} | exit at {exit_price:.2f} on {exit_time} | result: {result} | pnl: {pnl:.2f} | pos: {position_size:.2f} | cap: {capital_before:.2f} -> {capital:.2f}")
    total = len(trades)
    wins = sum(1 for t in trades if t['result'] == 'win')
    losses = sum(1 for t in trades if t['result'] == 'loss')
    win_rate = wins / total * 100 if total > 0 else 0
    avg_pnl = sum(t['pnl'] for t in trades) / total if total > 0 else 0
    final_capital = capital
    total_return = (final_capital - initial_capital) / initial_capital * 100 if initial_capital > 0 else 0
    max_drawdown = max(drawdowns) * 100 if drawdowns else 0
    if debug:
        print(f"[DEBUG] Trades: {trades}")
        print(f"[DEBUG] Stats: total={total}, wins={wins}, losses={losses}, win_rate={win_rate:.2f}, avg_pnl={avg_pnl:.2f}")
        print(f"[DEBUG] Capital curve: {capital_curve}")
        print(f"[DEBUG] Max drawdown: {max_drawdown:.2f}%")
    print(f"Final capital: {final_capital:.2f} | Total return: {total_return:.2f}% | Max drawdown: {max_drawdown:.2f}%")
    return {
        'total_trades': total,
        'wins': wins,
        'losses': losses,
        'win_rate': win_rate,
        'avg_pnl': avg_pnl,
        'final_capital': final_capital,
        'total_return': total_return,
        'max_drawdown': max_drawdown,
        'capital_curve': capital_curve
    }
