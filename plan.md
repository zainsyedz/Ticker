# Composite Signal Strategy: Two-Phase Development Plan

## Phase 1: Composite Entry Logic (Configurable)
- Implement composite entry logic:
  - Trend regime: SMA fast > SMA slow for N candles
  - Buy entry: price above SMA fast, pulling back, green candle closes above SMA fast
  - Alternative buy: price hits SMA slow (support)
  - Sell entry: bullish regime, price > SMA fast > SMA slow, RSI > X (configurable, default 75), red candle
- All numeric parameters (SMA windows, RSI threshold, N candles, etc.) must be configurable in `config.yaml`
- Exit logic remains as current (ATR/hybrid/swing stop/target strategies)
- Update documentation and config file with all new parameters

## Phase 2: Volume and Price Action Filters (Configurable)
- Add volume-based filters/confirmations to the entry logic (e.g., volume spike threshold, rolling average window)
- Add price action pattern filters (e.g., bullish engulfing, hammer, doji, etc.), with pattern definitions and lookback windows configurable
- All new numeric thresholds and pattern settings must be configurable in `config.yaml`
- Update documentation and config file accordingly

## Example: Configurable Parameters in config.yaml
```yaml
signal_params:
  sma_fast_window: 20
  sma_slow_window: 50
  trend_lookback: 5
  rsi_overbought: 75
  rsi_oversold: 25
  volume_spike_multiplier: 1.5
  volume_lookback: 20
  price_action_patterns:
    bullish_engulfing: true
    hammer: true
    doji: false
    lookback: 3
```
*All values above are examples; actual config will match your code’s needs.*
