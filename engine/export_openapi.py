"""W13: Export FastAPI OpenAPI schema and generate TypeScript types for web/src/lib/."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.api.main import app


def main():
    schema = app.openapi()
    os.makedirs("engine/api", exist_ok=True)
    with open("engine/api/openapi.json", "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2)

    lines = [
        "/* Auto-generated from FastAPI OpenAPI schema (engine/export_openapi.py) */",
        "export type HorizonMin = 5 | 15 | 60;",
        'export type DataStatus = "live" | "delayed" | "stale" | "closed" | "replay";',
        'export type ActivityLevel = "Calm" | "Normal" | "Busy";',
        'export type VerdictLevel = "Good" | "OK" | "Wait";',
        "",
        "export interface NewsInfo {",
        "  in_window: boolean;",
        "  event: string | null;",
        "  currency: string | null;",
        "  time_utc: string | null;",
        "  minutes_to: number | null;",
        "}",
        "",
        "export interface TouchProb {",
        "  k: number;",
        "  p_up: number;",
        "  p_dn: number;",
        "  p_either: number;",
        "}",
        "",
        "export interface PairForecast {",
        "  pair: string;",
        "  mid: number;",
        "  horizon_min: HorizonMin;",
        "  expected_move_pips: number;",
        "  range90_pips: number;",
        "  range90_path_up_pips: number;",
        "  range90_path_dn_pips: number;",
        "  range99_path_up_pips: number;",
        "  range99_path_dn_pips: number;",
        "  range99_pips: number | null;",
        "  atr_range_pips: number;",
        "  pip_value_usd_per_lot: number;",
        "  size_pct_of_normal: number;",
        "  activity: ActivityLevel;",
        "  verdict?: VerdictLevel;",
        "  verdict_reason?: string;",
        "  session: string;",
        "  spread_pips: number;",
        "  cost_share: number;",
        "  news: NewsInfo;",
        "  touch_probs: TouchProb[];",
        "  touch_reliable: boolean;",
        "  touch_calib_err_pts?: number | null;",
        "  touch_calib_n?: number | null;",
        "  band_5m_ok: boolean;",
        "  sparkline_24?: number[];",
        "  cov99_news_backtest?: number | null;",
        "  cov99_news_backtest_n?: number | null;",
        "}",
        "",
        "export interface ForecastLatestResponse {",
        "  generated_at: string;",
        "  model_version: string;",
        "  data_status: DataStatus;",
        "  pairs: PairForecast[];",
        "}",
        "",
        "export interface BarPoint {",
        "  t: number;",
        "  o: number;",
        "  h: number;",
        "  l: number;",
        "  c: number;",
        "}",
        "",
        "export interface DriftAlert {",
        "  bucket: string;",
        "  hit_rate: number;",
        "  n: number;",
        "  message: string;",
        "}",
    ]
    with open("web/src/lib/openapi_types.ts", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("Generated engine/api/openapi.json and web/src/lib/openapi_types.ts")


if __name__ == "__main__":
    main()
