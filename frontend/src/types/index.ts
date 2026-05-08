export type SignalDirection = "BUY" | "SELL" | "NO_TRADE";
export type SignalStatus = "active" | "hit_tp" | "hit_sl" | "expired" | "cancelled" | "partial_tp";
export type SignalOutcome = "win" | "loss" | "breakeven" | "pending";
export type MarketRegime = "trending_up" | "trending_down" | "ranging" | "transitioning" | "volatile" | "unknown";
export type TradingSession = "asian" | "london" | "new_york" | "overlap_close" | "off_hours";

export interface Signal {
  id: string;
  direction: SignalDirection;
  timeframe: string;
  strategy_name: string;
  entry_price: number;
  stop_loss: number;
  take_profit_1: number;
  take_profit_2?: number;
  take_profit_3?: number;
  risk_reward_ratio: number;
  confidence_score: number;
  ml_score?: number;
  signal_quality?: string;
  market_regime?: MarketRegime;
  session?: TradingSession;
  htf_bias?: string;
  rsi_value?: number;
  adx_value?: number;
  atr_at_signal?: number;
  status: SignalStatus;
  outcome: SignalOutcome;
  reasoning?: string;
  conditions_met?: string[];
  is_paper: boolean;
  generated_at: string;
  exit_price?: number;
  pnl_pips?: number;
  pnl_pct?: number;
}

export interface Tick {
  symbol: string;
  bid: number;
  ask: number;
  mid: number;
  spread: number;
  timestamp: string;
}

export interface Candle {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface AnalyticsSummary {
  total_signals: number;
  active_signals: number;
  total_trades: number;
  paper_trades: number;
  live_trades: number;
  win_rate: number;
  profit_factor: number;
  sharpe_ratio?: number;
  sortino_ratio?: number;
  expectancy_pips: number;
  expectancy_pct: number;
  total_pips: number;
  total_pct: number;
  avg_win_pips: number;
  avg_loss_pips: number;
  best_trade_pips: number;
  worst_trade_pips: number;
  avg_rr_realized: number;
  max_drawdown_pct: number;
  max_drawdown_pips: number;
  current_drawdown_pct: number;
  consecutive_losses: number;
  consecutive_wins: number;
  strategy_breakdown: StrategyStats[];
  session_breakdown: SessionStats[];
  equity_curve: EquityCurvePoint[];
  period_start?: string;
  period_end?: string;
  last_updated: string;
}

export interface StrategyStats {
  strategy_name: string;
  total_signals: number;
  wins: number;
  losses: number;
  win_rate: number;
  avg_confidence: number;
  total_pips: number;
  expectancy: number;
  profit_factor: number;
  sharpe?: number;
  avg_rr: number;
}

export interface SessionStats {
  session: string;
  signals: number;
  win_rate: number;
  avg_pips: number;
  best_strategy: string;
}

export interface EquityCurvePoint {
  timestamp: string;
  equity: number;
  drawdown: number;
  cumulative_pips: number;
}

export interface MarketConditions {
  regime: string;
  trend_direction: string;
  volatility_level: string;
  session: string;
  atr: number;
  rsi: number;
  adx: number;
  spread: number;
  is_news_window: boolean;
  next_event?: string;
  dxy_trend?: string;
  timestamp: string;
}

export interface BacktestRequest {
  strategy_name: string;
  timeframe: string;
  start_date: string;
  end_date: string;
  initial_balance: number;
  risk_per_trade_pct: number;
  spread_pips: number;
  slippage_pips: number;
  walk_forward: boolean;
  monte_carlo_runs: number;
}

export interface BacktestResult {
  id: string;
  strategy_name: string;
  timeframe: string;
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  profit_factor: number;
  sharpe_ratio?: number;
  max_drawdown_pct: number;
  total_pnl_pips: number;
  expectancy_pips: number;
  status: string;
  created_at: string;
}

export interface WSMessage {
  type: "tick" | "new_signal" | "signal_update" | "pong";
  data?: unknown;
  signal_id?: string;
  timestamp: string;
}
