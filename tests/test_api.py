"""L1-L6 FastAPI backend, status honesty, scheduler, and live history tests."""
from datetime import datetime, timezone
import pandas as pd
from fastapi.testclient import TestClient

from engine.api.main import app
from engine.api.scheduler import due_jobs, should_rollback
from engine.api.service import LiveHistoryStore, compute_data_status, compute_verdict

client = TestClient(app)


def test_l1_endpoints():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    r_fc = client.get("/v1/forecast/latest?horizon=60")
    assert r_fc.status_code == 200
    data = r_fc.json()
    assert data["data_status"] == "replay"
    assert len(data["pairs"]) == 6
    p0 = data["pairs"][0]
    assert "range90_path_up_pips" in p0
    assert "atr_range_pips" in p0
    assert "pip_value_usd_per_lot" in p0
    assert p0["verdict"] in ("Good", "OK", "Wait")

    r_bars = client.get("/v1/bars/EURUSD?tf=5m&limit=50")
    assert r_bars.status_code == 200
    assert len(r_bars.json()) == 50

    r_tr = client.get("/v1/track-record")
    assert r_tr.status_code == 200
    assert "by_pair" in r_tr.json()

    r_st = client.get("/v1/stats")
    assert r_st.status_code == 200
    assert "stopout_backtest" in r_st.json()


def test_l5_data_status_all_five_states():
    mon = datetime(2026, 12, 21, 12, 0, 0, tzinfo=timezone.utc)
    sat = datetime(2026, 12, 26, 12, 0, 0, tzinfo=timezone.utc)
    assert compute_data_status(mon, mon, is_replay=True) == "replay"
    assert compute_data_status(sat, sat, is_replay=False) == "closed"
    assert compute_data_status(datetime(2026, 12, 21, 11, 59, 0, tzinfo=timezone.utc), mon) == "live"
    assert compute_data_status(datetime(2026, 12, 21, 11, 55, 0, tzinfo=timezone.utc), mon) == "delayed"
    assert compute_data_status(datetime(2026, 12, 21, 11, 0, 0, tzinfo=timezone.utc), mon) == "stale"


def test_l3_scheduler_and_rollback():
    t_close = datetime(2026, 12, 20, 22, 30, 12, tzinfo=timezone.utc)  # Sunday 22:30:12 UTC
    jobs = due_jobs(t_close)
    assert "forecast_h5" in jobs and "forecast_h15" in jobs and "forecast_h60" in jobs
    assert "refit_har_nightly" in jobs and "refit_gbm_weekly" in jobs
    assert should_rollback(0.20, 0.215) is True
    assert should_rollback(0.20, 0.205) is False


def test_l4_l6_live_history_and_drift_alert(tmp_path):
    store = LiveHistoryStore(str(tmp_path / "history.parquet"))
    rows = [
        {
            "time_utc": f"2026-12-{1 + (i // 24):02d}T{i % 24:02d}:00:00Z",
            "pair": "EURUSD",
            "horizon_min": 60,
            "session": "london",
            "mid": 1.085,
            "range90_pips": 10.0,
            "range90_path_up_pips": 12.0,
            "range90_path_dn_pips": 12.0,
            "actual_move_pips": 20.0 if i < 10 else 5.0,  # 20/30 = 66.7% hit -> triggers L6 drift!
            "actual_up_pips": 6.0,
            "actual_dn_pips": 4.0,
        }
        for i in range(30)
    ]
    store.append(rows)
    assert len(store.load()) == 30
    alerts = store.check_drift(days=30)
    assert len(alerts) == 1
    assert alerts[0].bucket == "london"


def test_u6_verdict_rules():
    assert compute_verdict("Normal", 0.08, True)[0] == "Wait"
    assert compute_verdict("Normal", 0.30, False)[0] == "Wait"
    assert compute_verdict("Calm", 0.10, False)[0] == "OK"
    assert compute_verdict("Busy", 0.05, False)[0] == "Good"


def test_l1_l3_l4_live_replay_day(tmp_path):
    """L1/L3/L4: Replay a real day of 1m bars, execute scheduler jobs, write & settle live/history.parquet."""
    import os
    from engine.api.scheduler import execute_due_jobs

    pq = "download/EURUSD_M1_2020_2025.parquet"
    if not os.path.exists(pq):
        return
    m1 = pd.read_parquet(pq).tail(3000)
    idx = pd.DatetimeIndex(m1.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    m1.index = idx

    store = LiveHistoryStore(str(tmp_path / "history.parquet"))
    # Step 1: run at bar -120 on an exact 15m boundary (forecasts written, pending settlement)
    t_early = idx[-120].to_pydatetime().replace(minute=0, second=12)
    res1 = execute_due_jobs(t_early, {"EURUSD": m1.iloc[:-120]}, store)
    assert len(res1) >= 1
    df1 = store.load()
    assert len(df1) >= 1
    assert df1["actual_move_pips"].isna().all()

    # Step 2: run at latest bar (120m later -> previous 60m & 15m forecasts settle!)
    t_late = idx[-1].to_pydatetime().replace(minute=0, second=12)
    execute_due_jobs(t_late, {"EURUSD": m1}, store)
    df2 = store.load()
    assert df2["actual_move_pips"].notna().any()
    assert df2["actual_up_pips"].notna().any()
    assert df2["actual_dn_pips"].notna().any()


def test_l1_fx_vol_lab_parity():
    """L1: live forecaster calls fx_vol_lab.py directly and matches within 1e-6 on a replayed day."""
    import numpy as np
    import pandas as pd
    from engine.api.forecaster import _bars_to_series, forecast_pair_from_bars
    from engine.engine_helpers import pip_size
    from engine.fx_vol_lab import fit_and_forecast_from_series

    df = pd.read_parquet("download/EURUSD_M1_2020_2025.parquet")
    df = df.loc["2024-01-01":"2024-02-15"].copy()
    oos_start = "2024-02-01"

    mid, spr, hi, lo = _bars_to_series(df)
    _, _, live_lab = fit_and_forecast_from_series(
        {"EURUSD": (mid, spr, hi, lo)}, oos_start=oos_start, H=60, events=None, include_live=True
    )
    lv = live_lab["EURUSD"]
    mid_now = float(lv["F_live"]["mid"].iloc[0])
    to_pips = mid_now / 1e4 / pip_size("EURUSD")
    lab_exp = float(np.sqrt(lv["rv_hat"])) * to_pips
    lab_r90 = float(lv["q90"]) * lab_exp

    live_fc = forecast_pair_from_bars("EURUSD", df, horizon_min=60, oos_start=oos_start)
    for comp in ("GBM", "HAR-X rolling", "HAR", "SEWMA+cal"):
        assert comp in live_fc["components"]
    assert abs(live_fc["raw_expected_move_pips"] - lab_exp) < 1e-6
    assert abs(live_fc["raw_range90_pips"] - lab_r90) < 1e-6
