import React, { useState } from "react";
import { FadeSignal } from "../api";

const PLATFORM_COLORS: Record<string, string> = {
  polymarket: "#6366f1",
  kalshi: "#10b981",
  metaculus: "#f59e0b",
};

const DIRECTION_COLORS = {
  overpriced: { bg: "bg-red-50", text: "text-red-700", badge: "bg-red-100" },
  underpriced: { bg: "bg-green-50", text: "text-green-700", badge: "bg-green-100" },
};

interface Props {
  signals: FadeSignal[];
  generatedAt: string;
  loading?: boolean;
}

const CATEGORIES = ["politics", "macro", "crypto", "sports", "ai", "geopolitics", "other"];
const PLATFORMS = ["polymarket", "kalshi", "metaculus"];

export function FadeFeed({ signals, generatedAt, loading }: Props) {
  const [platFilter, setPlatFilter] = useState("all");
  const [catFilter, setCatFilter] = useState("all");
  const [dirFilter, setDirFilter] = useState("all");
  const [minScore, setMinScore] = useState(0.05);

  const filtered = signals.filter((s) => {
    if (platFilter !== "all" && s.platform !== platFilter) return false;
    if (catFilter !== "all" && s.category !== catFilter) return false;
    if (dirFilter !== "all" && s.direction !== dirFilter) return false;
    if (Math.abs(s.fade_score) < minScore) return false;
    return true;
  });

  return (
    <div className="space-y-4">
      <div className="flex gap-3 flex-wrap items-end">
        <div>
          <label className="block text-xs text-gray-400 mb-1">Platform</label>
          <select
            value={platFilter}
            onChange={(e) => setPlatFilter(e.target.value)}
            className="text-sm border border-gray-200 rounded px-2 py-1"
          >
            <option value="all">All</option>
            {PLATFORMS.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-400 mb-1">Category</label>
          <select
            value={catFilter}
            onChange={(e) => setCatFilter(e.target.value)}
            className="text-sm border border-gray-200 rounded px-2 py-1"
          >
            <option value="all">All</option>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-400 mb-1">Direction</label>
          <select
            value={dirFilter}
            onChange={(e) => setDirFilter(e.target.value)}
            className="text-sm border border-gray-200 rounded px-2 py-1"
          >
            <option value="all">All</option>
            <option value="overpriced">Overpriced</option>
            <option value="underpriced">Underpriced</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-400 mb-1">Min |score|</label>
          <input
            type="number"
            step="0.01"
            min="0"
            max="1"
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="text-sm border border-gray-200 rounded px-2 py-1 w-20"
          />
        </div>
        <div className="ml-auto text-xs text-gray-400">
          {loading ? "Refreshing..." : `Updated ${new Date(generatedAt).toLocaleTimeString()}`}
          <span className="ml-2 text-gray-600 font-medium">{filtered.length} signals</span>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="text-center py-16 text-gray-400 text-sm">
          No fade signals match current filters.
        </div>
      ) : (
        <div className="space-y-2">
          {filtered.map((s) => {
            const dir = DIRECTION_COLORS[s.direction];
            return (
              <div
                key={`${s.platform}-${s.platform_id}`}
                className={`rounded-xl border border-gray-100 p-4 ${dir.bg}`}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span
                        className="inline-block px-2 py-0.5 rounded text-xs font-semibold text-white shrink-0"
                        style={{ background: PLATFORM_COLORS[s.platform] ?? "#888" }}
                      >
                        {s.platform}
                      </span>
                      <span className="text-xs text-gray-500 capitalize shrink-0">{s.category}</span>
                      <span className={`text-xs font-semibold px-2 py-0.5 rounded ${dir.badge} ${dir.text} shrink-0`}>
                        {s.direction}
                      </span>
                    </div>
                    <p className="text-sm text-gray-800 font-medium truncate">{s.question}</p>
                  </div>

                  <div className="shrink-0 text-right space-y-1">
                    <div className={`text-xl font-bold ${dir.text}`}>
                      {s.fade_score > 0 ? "+" : ""}{(s.fade_score * 100).toFixed(1)}
                      <span className="text-xs font-normal ml-0.5">pts</span>
                    </div>
                    <div className="text-xs text-gray-500">
                      Mkt: {(s.implied_prob * 100).toFixed(0)}% →
                      Hist: {(s.historical_resolution_rate * 100).toFixed(0)}%
                    </div>
                    <div className="text-xs text-gray-400">
                      conf={( s.fade_confidence * 100).toFixed(0)}% n={s.n_comparables}
                    </div>
                  </div>
                </div>

                {/* Probability bar */}
                <div className="mt-3 relative h-2 bg-gray-200 rounded-full overflow-hidden">
                  <div
                    className="absolute h-full rounded-full bg-gray-400 opacity-50"
                    style={{ width: `${s.implied_prob * 100}%` }}
                  />
                  <div
                    className={`absolute h-full rounded-full ${s.direction === "overpriced" ? "bg-red-400" : "bg-green-400"}`}
                    style={{ width: `${s.historical_resolution_rate * 100}%` }}
                  />
                </div>
                <div className="flex justify-between text-xs text-gray-400 mt-0.5">
                  <span>0%</span>
                  <span>50%</span>
                  <span>100%</span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
