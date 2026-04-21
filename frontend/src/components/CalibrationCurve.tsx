import React, { useState } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
  ScatterChart,
  Scatter,
  ZAxis,
} from "recharts";
import { CalibrationResult, BinStat } from "../api";

const PLATFORM_COLORS: Record<string, string> = {
  polymarket: "#6366f1",
  kalshi: "#10b981",
  metaculus: "#f59e0b",
};

const CATEGORIES = ["politics", "macro", "crypto", "sports", "ai", "geopolitics", "other"];
const PLATFORMS = ["polymarket", "kalshi", "metaculus"];

interface Props {
  data: CalibrationResult[];
}

export function CalibrationCurve({ data }: Props) {
  const [selectedPlatform, setSelectedPlatform] = useState<string>("all");
  const [selectedCategory, setSelectedCategory] = useState<string>("all");

  const filtered = data.filter((d) => {
    if (selectedPlatform !== "all" && d.platform !== selectedPlatform) return false;
    if (selectedCategory !== "all" && d.category !== selectedCategory) return false;
    return true;
  });

  // Perfect calibration reference line data
  const perfectLine = Array.from({ length: 11 }, (_, i) => ({
    x: i / 10,
    y: i / 10,
  }));

  // Build scatter data per result
  const scatterSeries = filtered.map((cal) => {
    const points = cal.bins
      .filter((b) => b.resolution_rate !== null && b.n >= 5)
      .map((b) => ({
        x: b.avg_prob,
        y: b.resolution_rate as number,
        n: b.n,
        label: `${cal.platform}/${cal.category}`,
      }));
    return { cal, points };
  });

  return (
    <div className="space-y-6">
      <div className="flex gap-4 flex-wrap">
        <div>
          <label className="block text-xs text-gray-500 mb-1">Platform</label>
          <select
            value={selectedPlatform}
            onChange={(e) => setSelectedPlatform(e.target.value)}
            className="text-sm border border-gray-200 rounded px-2 py-1"
          >
            <option value="all">All Platforms</option>
            {PLATFORMS.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Category</label>
          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            className="text-sm border border-gray-200 rounded px-2 py-1"
          >
            <option value="all">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
      </div>

      {scatterSeries.length === 0 ? (
        <div className="text-gray-400 text-sm text-center py-12">
          No calibration data for selected filters.
        </div>
      ) : (
        <div className="space-y-8">
          {scatterSeries.map(({ cal, points }) => (
            <div key={`${cal.platform}-${cal.category}`} className="bg-white rounded-xl border border-gray-100 p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <span
                    className="inline-block px-2 py-0.5 rounded text-xs font-semibold text-white mr-2"
                    style={{ background: PLATFORM_COLORS[cal.platform] ?? "#888" }}
                  >
                    {cal.platform}
                  </span>
                  <span className="text-sm font-medium text-gray-700 capitalize">{cal.category}</span>
                </div>
                <div className="flex gap-4 text-xs text-gray-500">
                  <span>n={cal.n_markets.toLocaleString()}</span>
                  {cal.brier_score !== null && (
                    <span>Brier: {cal.brier_score.toFixed(4)}</span>
                  )}
                  {cal.ece !== null && (
                    <span>ECE: {cal.ece.toFixed(4)}</span>
                  )}
                </div>
              </div>

              <ResponsiveContainer width="100%" height={220}>
                <ScatterChart margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis
                    dataKey="x"
                    type="number"
                    domain={[0, 1]}
                    tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
                    label={{ value: "Implied Probability", position: "insideBottom", offset: -2, fontSize: 11 }}
                    tick={{ fontSize: 10 }}
                  />
                  <YAxis
                    dataKey="y"
                    type="number"
                    domain={[0, 1]}
                    tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
                    label={{ value: "Resolution Rate", angle: -90, position: "insideLeft", fontSize: 11 }}
                    tick={{ fontSize: 10 }}
                  />
                  <ZAxis dataKey="n" range={[40, 400]} />
                  <Tooltip
                    formatter={(v: number) => `${(v * 100).toFixed(1)}%`}
                    labelFormatter={() => ""}
                    content={({ active, payload }) => {
                      if (!active || !payload?.length) return null;
                      const d = payload[0].payload;
                      return (
                        <div className="bg-white border border-gray-200 rounded p-2 text-xs shadow">
                          <div>Implied: {(d.x * 100).toFixed(1)}%</div>
                          <div>Resolved: {(d.y * 100).toFixed(1)}%</div>
                          <div>n={d.n}</div>
                        </div>
                      );
                    }}
                  />
                  {/* Perfect calibration diagonal */}
                  <ReferenceLine
                    segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]}
                    stroke="#d1d5db"
                    strokeDasharray="6 3"
                    label={{ value: "Perfect", fontSize: 9, fill: "#9ca3af" }}
                  />
                  <Scatter
                    data={points}
                    fill={PLATFORM_COLORS[cal.platform] ?? "#888"}
                    fillOpacity={0.7}
                  />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
