"""L1: FastAPI application exposing forecasts, bars, track record, stats, and upcoming events."""
import os
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from engine.api.schemas import BarItem, ForecastResponse, TrackRecordResponse
from engine.api.service import (
    LiveHistoryStore,
    PAIRS,
    compute_data_status,
    compute_verdict,
    load_json_cached,
)

app = FastAPI(title="FX Move Forecast API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

MOCK_DIR = os.environ.get("FX_MOCK_DIR", os.path.join("web", "public", "mock"))
LIVE_HISTORY_PATH = os.environ.get("FX_LIVE_HISTORY", os.path.join("live", "history.parquet"))
EVENTS_PATH = os.environ.get("FX_EVENTS_PATH", "events.csv")


@app.get("/health")
def health():
    return {"status": "ok", "mode": os.environ.get("FX_FEED_MODE", "replay")}


@app.get("/v1/forecast/latest", response_model=ForecastResponse)
def get_forecast_latest(horizon: int = Query(60, pattern="^(5|15|60)$") if False else Query(60)):
    if horizon not in (5, 15, 60):
        raise HTTPException(status_code=400, detail="horizon must be 5, 15, or 60")
    path = os.path.join(MOCK_DIR, f"forecast_latest_h{horizon}.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"Forecast snapshot not found for horizon {horizon}")
    raw = load_json_cached(path)
    is_replay = os.environ.get("FX_FEED_MODE", "replay") == "replay"
    raw["data_status"] = compute_data_status(None, is_replay=is_replay)
    for p in raw["pairs"]:
        v, reason = compute_verdict(p["activity"], p["cost_share"], p["news"]["in_window"])
        p["verdict"] = v
        p["verdict_reason"] = reason
    return raw


@app.get("/v1/bars/{pair}", response_model=list[BarItem])
def get_bars(pair: str, tf: str = Query("5m"), limit: int = Query(500, ge=1, le=2000)):
    p_up = pair.upper()
    if p_up not in PAIRS:
        raise HTTPException(status_code=404, detail=f"Unknown pair: {pair}")
    if tf not in ("5m", "15m"):
        raise HTTPException(status_code=400, detail="tf must be 5m or 15m")
    path = os.path.join(MOCK_DIR, f"bars_{p_up}_{tf}.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"Bars not found for {p_up} {tf}")
    bars = load_json_cached(path)
    return bars[-limit:]


@app.get("/v1/track-record", response_model=TrackRecordResponse)
def get_track_record():
    path = os.path.join(MOCK_DIR, "track_record.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="track_record.json not found")
    tr = load_json_cached(path)
    store = LiveHistoryStore(LIVE_HISTORY_PATH)
    live_df = store.load()
    tr["live_rows"] = int(len(live_df))
    tr["live_since"] = str(live_df["time_utc"].min()) if len(live_df) else None
    tr["drift_alerts"] = [a.model_dump() for a in store.check_drift(days=30)]
    return tr


@app.get("/v1/stats")
def get_stats():
    path = os.path.join(MOCK_DIR, "stats_static.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="stats_static.json not found")
    return load_json_cached(path)


@app.get("/v1/events/upcoming")
def get_upcoming_events(limit: int = Query(5, ge=1, le=20), after: str | None = None):
    if not os.path.exists(EVENTS_PATH):
        return {"events": []}
    df = pd.read_csv(EVENTS_PATH)
    if after:
        df = df[df["time_utc"] >= after]
    else:
        df = df.tail(limit)
    return {"events": df.head(limit).to_dict("records")}
