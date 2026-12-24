"""v2 pipeline tests on synthetic data: ordering invariants, causality of the kernel, and an end-to-end run."""
import numpy as np
import pandas as pd
import pytest

from engine import event_kernel as ek
from engine import conformal_methods as cm


def test_event_positions_requires_sorted_and_finds_earliest():
    m = 60_000_000_000
    origins = np.array([0, 60 * m])
    ev = np.array([10 * m, 50 * m, 70 * m])
    pos = ek.event_positions(origins, 60, ev, np.array([1, 1, 0]))
    assert pos[0, 1] == 10 and np.isnan(pos[0, 0])
    assert pos[1, 0] == 10 and np.isnan(pos[1, 1])
    with pytest.raises(AssertionError):
        ek.event_positions(origins, 60, ev[::-1], np.array([0, 1, 1]))


def test_window_weight_larger_when_release_early_in_window():
    pos = np.array([[0.0, np.nan, np.nan], [55.0, np.nan, np.nan]])
    W = ek.window_weights(pos, 60, 8.0)
    assert W[0, 0] > 0.9 and W[1, 0] < 0.5 and W[0, 1] == 0


def test_kernel_fit_uses_only_fit_mask():
    rng = np.random.default_rng(0)
    n = 3000
    base = np.ones(n)
    pos = np.full((n, 3), np.nan)
    pos[::20, 0] = 5.0
    rv = base * np.exp(rng.normal(0, 0.3, n))
    rv[::20] *= 20
    fit = np.arange(n) < 1500
    k1 = ek.fit_kernel(rv, base, pos, 60, fit)
    rv2 = rv.copy()
    rv2[1500:] *= 50                                   # change only the future
    k2 = ek.fit_kernel(rv2, base, pos, 60, fit)
    assert k1["half_life"] == k2["half_life"] and np.allclose(k1["m"], k2["m"])
    assert k1["m"][0] > 5


def test_methods_are_causal():
    rng = np.random.default_rng(1)
    s = np.abs(rng.standard_normal(1500))
    for f in (lambda x: cm.aci(x), lambda x: cm.pid(x), lambda x: cm.spci(x, n_estimators=20, refit=400)):
        q1 = f(s)
        s2 = s.copy()
        s2[1200:] *= 10
        q2 = f(s2)
        assert np.allclose(q1[:1201], q2[:1201], equal_nan=True)


def test_assign_tiers_rule():
    r = pd.DataFrame({"event": ["A"] * 10 + ["B"] * 10 + ["C"] * 10,
                      "ratio": [50.0] * 10 + [15.0] * 10 + [3.0] * 10})
    T = ek.assign_tiers(r).set_index("event")["tier"]
    assert T["A"] == 0 and T["B"] == 1 and T["C"] == 2


def test_end_to_end_synthetic(tmp_path, monkeypatch):
    import sys
    sys.path.insert(0, "tests")
    from conftest import make_synthetic_m1
    import engine.benchmark_v2 as b

    dl = tmp_path / "download"
    dl.mkdir()
    for i, p in enumerate(b.PAIRS):
        make_synthetic_m1("2024-01-01", "2024-03-01", seed=10 + i).to_parquet(dl / f"{p}_M1_2020_2025.parquet")
    days = pd.bdate_range("2024-01-03", "2024-02-28")
    ev = pd.DataFrame({"time_utc": [d + pd.Timedelta(hours=13, minutes=30) for d in days[::2]],
                       "currency": "USD", "event": ["US_CPI", "US_NFP"] * (len(days[::2]) // 2) + ["US_CPI"] * (len(days[::2]) % 2)})
    ev["time_utc"] = pd.to_datetime(ev["time_utc"]).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    ev.to_csv(tmp_path / "events.csv", index=False)
    (tmp_path / "results/v2_dev").mkdir(parents=True)
    pd.DataFrame({"event": ["US_CPI", "US_NFP"], "tier": [1, 0]}).to_csv(tmp_path / "results/v2_dev/event_tiers.csv", index=False)
    monkeypatch.setattr(b, "ROOT", tmp_path)
    monkeypatch.setattr(b, "TIERS_FILE", tmp_path / "results/v2_dev/event_tiers.csv")
    monkeypatch.setitem(b.PERIODS, "dev", {**b.PERIODS["dev"], "oos": "2024-02-01", "end": "2024-03-01"})
    summ = b.run("dev", 60, tmp_path / "out", methods=["global_aci", "mondrian_news", "kernel_tier", "pid"])
    assert set(summ) == set(b.PAIRS)
    for p in b.PAIRS:
        for m in ("global_aci", "mondrian_news", "kernel_tier", "pid"):
            assert 0.5 < summ[p][m]["all"]["cov"] <= 1.0
    assert (tmp_path / "out/predictions_h60.parquet").exists()


def test_calendar_validator(tmp_path):
    from engine.validate_calendar import validate
    good = pd.DataFrame([{"time_utc": "2026-01-09T13:30:00Z", "currency": "USD", "event": "US_NFP",
                          "local_time": "08:30", "tz": "America/New_York",
                          "source_url": "https://www.bls.gov/schedule/news_release/empsit.htm"}])
    p = tmp_path / "c.csv"
    good.to_csv(p, index=False)
    assert validate(str(p)) == []
    bad = good.assign(time_utc="2026-07-10T13:30:00Z", source_url="https://www.forexfactory.com/calendar")
    bad.to_csv(p, index=False)
    e = validate(str(p))
    assert any("official" in x for x in e) and any("DST" in x for x in e)


def test_selection_rule_and_primary_test(tmp_path):
    import json
    from engine.report_v2 import select_candidate, primary_test, report
    S = {60: {"EURUSD": {"kernel_tier": {"event": {"n": 100, "winkler": 9.0}, "all": {"n": 900, "winkler": 5.0, "cov": 0.90}},
                         "hybrid": {"event": {"n": 100, "winkler": 9.0}, "all": {"n": 900, "winkler": 4.0, "cov": 0.885}},
                         "cond_conformal": {"event": {"n": 100, "winkler": 8.0}, "all": {"n": 900, "winkler": 5.0, "cov": 0.87}},
                         "mondrian_news": {"event": {"n": 100, "winkler": 11.0}, "all": {"n": 900, "winkler": 5.5, "cov": 0.90}}}}}
    # cond_conformal has the best event score but fails the coverage gate; hybrid is never a candidate
    assert select_candidate(S)[0] == "kernel_tier"
    rng = np.random.default_rng(0)
    n = 2000
    t = pd.date_range("2024-01-01", periods=n, freq="h", tz="UTC")
    ev = rng.random(n) < 0.2
    ref = rng.gamma(2, 1, n)
    P = pd.DataFrame({"time_utc": t, "test": True, "event": ev, "hybrid_winkler": ref * 0.8,
                      "mondrian_news_winkler": ref, "hybrid_hit": rng.random(n) < 0.9})
    res = primary_test(P, "hybrid", B=500)
    assert -21 < res["winkler_change_pct"] < -19 and res["ci95"][1] < 0
    d = tmp_path / "r"
    d.mkdir()
    (d / "summary_h60.json").write_text(json.dumps(S[60]))
    P.to_parquet(d / "predictions_h60.parquet")
    txt = report(d, "hybrid")
    assert "Candidate: kernel_tier" in txt and (d / "PRIMARY_TEST.json").exists()


def test_unscheduled_events_never_reach_the_forecaster(tmp_path, monkeypatch):
    import engine.benchmark_v2 as b
    pd.DataFrame({"time_utc": ["2015-01-15T09:30:00Z", "2015-03-19T08:30:00Z"], "currency": ["CHF", "CHF"],
                  "event": ["SNB", "SNB"], "scheduled": [0, 1]}).to_csv(tmp_path / "e.csv", index=False)
    monkeypatch.setattr(b, "ROOT", tmp_path)
    ev = b.load_events(["e.csv"])
    assert len(ev) == 1 and ev["t"].iloc[0].month == 3
