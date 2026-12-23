export * from "./openapi_types";

export interface TrackRecordPair {
  pair: string;
  hit_rate_ours: number;
  hit_rate_atr: number;
  n: number;
  daily: { day: string; ours: number; atr: number }[];
}

export interface TrackRecordSession {
  session: string;
  hit_rate_ours: number;
  hit_rate_atr: number;
  n: number;
}

export interface TrackRecordResponse {
  days: number;
  live_since?: string | null;
  live_rows?: number;
  drift_alerts?: import("./openapi_types").DriftAlert[];
  by_pair: TrackRecordPair[];
  by_session: TrackRecordSession[];
}

export interface StopoutRow {
  H: number;
  pair: string;
  group: string;
  n: number;
  model_mean_stop: number;
  atr_mean_stop: number;
  stop_ratio: number;
  mean_size_multiplier: number;
  stopout_rate_long: number;
  stopout_rate_short: number;
  stopout_rate_avg: number;
  atr_stopout_avg: number;
  reduction_pct: number;
  model_exp_loss_100_usd: number;
  atr_exp_loss_100_usd: number;
}

export interface TouchOneSidedRow {
  H: number;
  pair: string;
  k: number;
  bucket: string;
  n: number;
  pred_up: number;
  actual_up: number;
  abs_err_up_pts: number;
  pred_dn: number;
  actual_dn: number;
  abs_err_dn_pts: number;
  pred_either: number;
  actual_either: number;
  abs_err_either_pts: number;
}

export interface BestTimeRow {
  pair: string;
  dow_num: number;
  dow: string;
  utc_hour: number;
  expected_move_pips: number;
  recent_spread_pips: number;
  move_to_spread: number;
}

export interface BootstrapCIRow {
  H: number;
  metric: string;
  estimate: number;
  ci95_low: number;
  ci95_high: number;
  n: number;
}

export interface StaticStatsResponse {
  stopout_backtest: StopoutRow[];
  touch_prob_onesided: TouchOneSidedRow[];
  best_time_heatmap: BestTimeRow[];
  tail99_coverage: { pair: string; n_news: number; cov99_news: number; cov99_other: number; cov99_all: number }[];
  baselines_retail: Record<string, unknown>[];
  bootstrap_cis: BootstrapCIRow[];
}

export interface UpcomingEvent {
  time_utc: string;
  currency: string;
  impact: string;
  event: string;
}
