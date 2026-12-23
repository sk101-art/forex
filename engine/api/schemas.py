"""Pydantic schemas for the FX Move Forecast FastAPI contract (L1, E1, E4, E5, E7, U6)."""
from typing import Literal, Optional
from pydantic import BaseModel

DataStatus = Literal["live", "delayed", "stale", "closed", "replay"]
ActivityLevel = Literal["Calm", "Normal", "Busy"]
VerdictLevel = Literal["Good", "OK", "Wait"]


class NewsInfo(BaseModel):
    in_window: bool
    event: Optional[str] = None
    currency: Optional[str] = None
    time_utc: Optional[str] = None
    minutes_to: Optional[int] = None


class TouchProbItem(BaseModel):
    k: float
    p_up: float
    p_dn: float
    p_either: float


class PairForecast(BaseModel):
    pair: str
    mid: float
    horizon_min: int
    expected_move_pips: float
    range90_pips: float
    range90_path_up_pips: float
    range90_path_dn_pips: float
    range99_path_up_pips: float
    range99_path_dn_pips: float
    range99_pips: float | None = None
    atr_range_pips: float
    pip_value_usd_per_lot: float
    size_pct_of_normal: float
    activity: ActivityLevel
    verdict: VerdictLevel
    verdict_reason: str
    session: str
    spread_pips: float
    cost_share: float
    news: NewsInfo
    touch_probs: list[TouchProbItem]
    touch_reliable: bool
    touch_calib_err_pts: float | None = None
    touch_calib_n: int | None = None
    band_5m_ok: bool
    sparkline_24: list[float]
    cov99_news_backtest: float | None = None
    cov99_news_backtest_n: int | None = None


class ForecastResponse(BaseModel):
    generated_at: str
    model_version: str
    data_status: DataStatus
    pairs: list[PairForecast]


class BarItem(BaseModel):
    t: int
    o: float
    h: float
    l: float
    c: float


class DriftAlert(BaseModel):
    bucket: str
    hit_rate: float
    n: int
    message: str


class TrackRecordResponse(BaseModel):
    days: int
    live_since: Optional[str] = None
    live_rows: int = 0
    drift_alerts: list[DriftAlert] = []
    by_pair: list[dict]
    by_session: list[dict]
