export type HorizonMin = 5 | 15 | 60;
export type DataStatus = "live" | "delayed" | "stale" | "replay";
export type ActivityLevel = "Calm" | "Normal" | "Busy";

export interface TouchProb {
  k: number;
  p: number;
}

export interface NewsInfo {
  in_window: boolean;
  event: string | null;
  currency: string | null;
  time_utc: string | null;
  minutes_to: number | null;
}

export interface PairForecast {
  pair: string;
  mid: number;
  horizon_min: HorizonMin;
  expected_move_pips: number;
  range90_pips: number;
  range99_pips: number;
  atr_range_pips: number;
  activity: ActivityLevel;
  session: string;
  spread_pips: number;
  cost_share: number;
  news: NewsInfo;
  touch_probs: TouchProb[];
  touch_reliable: boolean;
  band_5m_ok: boolean;
  sparkline_24?: number[];
  cov99_news?: number;
}

export interface ForecastLatestResponse {
  generated_at: string;
  model_version: string;
  data_status: DataStatus;
  pairs: PairForecast[];
}

export interface BarPoint {
  t: number;
  o: number;
  h: number;
  l: number;
  c: number;
}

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
  model_stopout_rate: number;
  atr_stopout_rate: number;
  reduction_pct: number;
  model_loss_per_stop: number;
  atr_loss_per_stop: number;
}

export interface TouchRollingRow {
  H: number;
  pair: string;
  k: number;
  bucket: string;
  n: number;
  pred_prob: number;
  actual_rate: number;
  abs_err_pts: number;
  signed_err_pts: number;
}

export interface HeatmapRow {
  pair: string;
  dow_num: number;
  dow: string;
  utc_hour: number;
  expected_move_pips: number;
  recent_spread_pips: number;
  move_to_spread: number;
}

export interface StaticStatsResponse {
  stopout_backtest: StopoutRow[];
  touch_prob_rolling: TouchRollingRow[];
  best_time_heatmap: HeatmapRow[];
  tail99_coverage: {
    pair: string;
    n_news: number;
    cov99_news: number;
    cov99_other: number;
    cov99_all: number;
  }[];
  baselines_retail: {
    H: number;
    pair: string;
    method: string;
    hit_rate: number;
    news_hit: number;
    sess_spread_pts: number;
    med_width_pips: number;
  }[];
}
