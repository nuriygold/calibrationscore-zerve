const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function fetchJSON<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`);
  return res.json();
}

export const api = {
  calibration: () => fetchJSON<CalibrationResult[]>("/calibration"),
  calibrationPlatform: (p: string) => fetchJSON<CalibrationResult[]>(`/calibration/${p}`),
  calibrationDetail: (p: string, c: string) =>
    fetchJSON<CalibrationResult>(`/calibration/${p}/${c}`),
  brier: () => fetchJSON<BrierRow[]>("/brier"),
  fade: (minScore = 0.05, platform?: string, category?: string) => {
    const params = new URLSearchParams({ min_score: String(minScore) });
    if (platform) params.set("platform", platform);
    if (category) params.set("category", category);
    return fetchJSON<FadeResponse>(`/fade?${params}`);
  },
  markets: (filters: MarketFilters) => {
    const params = new URLSearchParams();
    if (filters.platform) params.set("platform", filters.platform);
    if (filters.category) params.set("category", filters.category);
    if (filters.page) params.set("page", String(filters.page));
    params.set("page_size", String(filters.page_size ?? 50));
    return fetchJSON<PaginatedMarkets>(`/markets/resolved?${params}`);
  },
};

// Types
export interface BinStat {
  bin_lower: number;
  bin_upper: number;
  avg_prob: number;
  resolution_rate: number | null;
  n: number;
}

export interface CalibrationResult {
  platform: string;
  category: string;
  n_markets: number;
  brier_score: number | null;
  ece: number | null;
  mce: number | null;
  overconfidence_index: number | null;
  trailing_12m_brier: number | null;
  trailing_12m_ece: number | null;
  bins: BinStat[];
}

export interface BrierRow {
  platform: string;
  category: string;
  brier_score: number;
  n_markets: number;
  ece: number;
}

export interface FadeSignal {
  platform: string;
  platform_id: string;
  question: string;
  category: string;
  implied_prob: number;
  historical_resolution_rate: number;
  fade_delta: number;
  fade_confidence: number;
  fade_score: number;
  n_comparables: number;
  direction: "overpriced" | "underpriced";
}

export interface FadeResponse {
  generated_at: string;
  signals: FadeSignal[];
}

export interface MarketRow {
  id: string;
  platform: string;
  platform_id: string;
  question: string;
  category: string;
  implied_prob: number;
  resolved_yes: boolean;
  closed_at: string;
  volume_usd: number | null;
}

export interface PaginatedMarkets {
  total: number;
  page: number;
  page_size: number;
  markets: MarketRow[];
}

export interface MarketFilters {
  platform?: string;
  category?: string;
  page?: number;
  page_size?: number;
}
