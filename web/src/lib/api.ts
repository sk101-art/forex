import type {
  BarPoint,
  ForecastLatestResponse,
  HorizonMin,
  StaticStatsResponse,
  TrackRecordResponse,
} from "./types";

export async function fetchForecastLatest(
  horizon: HorizonMin
): Promise<ForecastLatestResponse> {
  const res = await fetch(`/mock/forecast_latest_h${horizon}.json`);
  if (!res.ok) throw new Error(`Failed to load forecast (h=${horizon})`);
  return res.json();
}

export async function fetchBars(
  pair: string,
  tf: "5m" | "15m" = "5m"
): Promise<BarPoint[]> {
  const res = await fetch(`/mock/bars_${pair}_${tf}.json`);
  if (!res.ok) throw new Error(`Failed to load bars for ${pair}`);
  return res.json();
}

export async function fetchTrackRecord(): Promise<TrackRecordResponse> {
  const res = await fetch("/mock/track_record.json");
  if (!res.ok) throw new Error("Failed to load track record");
  return res.json();
}

export async function fetchStaticStats(): Promise<StaticStatsResponse> {
  const res = await fetch("/mock/stats_static.json");
  if (!res.ok) throw new Error("Failed to load static stats");
  return res.json();
}
