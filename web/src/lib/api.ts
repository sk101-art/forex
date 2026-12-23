import type {
  BarPoint,
  ForecastLatestResponse,
  HorizonMin,
  StaticStatsResponse,
  TrackRecordResponse,
  UpcomingEvent,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "";

export const IS_REPLAY_MODE = !API_BASE;

export async function fetchForecastLatest(
  horizon: HorizonMin
): Promise<ForecastLatestResponse> {
  const url = API_BASE
    ? `${API_BASE}/v1/forecast/latest?horizon=${horizon}`
    : `/mock/forecast_latest_h${horizon}.json`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to load forecast (h=${horizon})`);
  return res.json();
}

export async function fetchBars(
  pair: string,
  tf: "5m" | "15m" = "5m"
): Promise<BarPoint[]> {
  const url = API_BASE
    ? `${API_BASE}/v1/bars/${pair}?tf=${tf}&limit=500`
    : `/mock/bars_${pair}_${tf}.json`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to load bars for ${pair}`);
  return res.json();
}

export async function fetchTrackRecord(): Promise<TrackRecordResponse> {
  const url = API_BASE ? `${API_BASE}/v1/track-record` : "/mock/track_record.json";
  const res = await fetch(url);
  if (!res.ok) throw new Error("Failed to load track record");
  return res.json();
}

export async function fetchStaticStats(): Promise<StaticStatsResponse> {
  const url = API_BASE ? `${API_BASE}/v1/stats` : "/mock/stats_static.json";
  const res = await fetch(url);
  if (!res.ok) throw new Error("Failed to load static stats");
  return res.json();
}

export async function fetchUpcomingEvents(limit = 3): Promise<UpcomingEvent[]> {
  if (API_BASE) {
    const res = await fetch(`${API_BASE}/v1/events/upcoming?limit=${limit}`);
    if (res.ok) {
      const json = await res.json();
      return json.events ?? [];
    }
  }
  const fc = await fetchForecastLatest(60);
  const withEvents = fc.pairs
    .filter((p) => p.news?.event && p.news?.time_utc)
    .map((p) => ({
      time_utc: p.news.time_utc as string,
      currency: p.news.currency ?? p.pair.slice(0, 3),
      impact: "high",
      event: p.news.event as string,
    }));
  const seen = new Set<string>();
  return withEvents
    .filter((e) => {
      const key = `${e.time_utc}_${e.event}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .slice(0, limit);
}
