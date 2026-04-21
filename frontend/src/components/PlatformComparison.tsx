import React from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Cell,
} from "recharts";
import { BrierRow } from "../api";

const PLATFORM_COLORS: Record<string, string> = {
  polymarket: "#6366f1",
  kalshi: "#10b981",
  metaculus: "#f59e0b",
};

interface Props {
  data: BrierRow[];
}

export function PlatformComparison({ data }: Props) {
  // Group by category, show all platforms side by side
  const categories = Array.from(new Set(data.map((d) => d.category))).sort();
  const platforms = Array.from(new Set(data.map((d) => d.platform))).sort();

  const brierByCategory = categories.map((cat) => {
    const row: Record<string, string | number> = { category: cat };
    for (const plat of platforms) {
      const entry = data.find((d) => d.platform === plat && d.category === cat);
      row[`${plat}_brier`] = entry ? entry.brier_score : 0;
      row[`${plat}_ece`] = entry ? entry.ece : 0;
      row[`${plat}_n`] = entry ? entry.n_markets : 0;
    }
    return row;
  });

  // Overall summary table
  const platformSummary = platforms.map((plat) => {
    const rows = data.filter((d) => d.platform === plat);
    const avgBrier = rows.length ? rows.reduce((s, r) => s + r.brier_score, 0) / rows.length : 0;
    const avgEce = rows.length ? rows.reduce((s, r) => s + r.ece, 0) / rows.length : 0;
    const totalN = rows.reduce((s, r) => s + r.n_markets, 0);
    return { platform: plat, avgBrier, avgEce, totalN };
  }).sort((a, b) => a.avgBrier - b.avgBrier);

  return (
    <div className="space-y-8">
      {/* Summary cards */}
      <div className="grid grid-cols-3 gap-4">
        {platformSummary.map((p, rank) => (
          <div
            key={p.platform}
            className="bg-white rounded-xl border border-gray-100 p-4 relative overflow-hidden"
          >
            {rank === 0 && (
              <span className="absolute top-3 right-3 text-xs bg-green-100 text-green-700 rounded px-2 py-0.5 font-semibold">
                Best calibrated
              </span>
            )}
            <div
              className="text-sm font-bold mb-1 capitalize"
              style={{ color: PLATFORM_COLORS[p.platform] ?? "#888" }}
            >
              {p.platform}
            </div>
            <div className="text-2xl font-bold text-gray-900">
              {p.avgBrier.toFixed(4)}
            </div>
            <div className="text-xs text-gray-400 mt-1">Avg Brier Score (lower = better)</div>
            <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-gray-500">
              <span>ECE: {p.avgEce.toFixed(4)}</span>
              <span>n={p.totalN.toLocaleString()}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Brier by category chart */}
      <div className="bg-white rounded-xl border border-gray-100 p-5">
        <h3 className="text-sm font-semibold text-gray-700 mb-4">Brier Score by Category</h3>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={brierByCategory} margin={{ top: 5, right: 20, left: 0, bottom: 40 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f5f5f5" />
            <XAxis
              dataKey="category"
              tick={{ fontSize: 11 }}
              angle={-30}
              textAnchor="end"
              interval={0}
            />
            <YAxis tick={{ fontSize: 10 }} />
            <Tooltip formatter={(v: number) => v.toFixed(4)} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            {platforms.map((plat) => (
              <Bar
                key={plat}
                dataKey={`${plat}_brier`}
                name={plat}
                fill={PLATFORM_COLORS[plat] ?? "#888"}
                radius={[3, 3, 0, 0]}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* ECE by category chart */}
      <div className="bg-white rounded-xl border border-gray-100 p-5">
        <h3 className="text-sm font-semibold text-gray-700 mb-4">
          Expected Calibration Error (ECE) by Category
        </h3>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={brierByCategory} margin={{ top: 5, right: 20, left: 0, bottom: 40 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f5f5f5" />
            <XAxis
              dataKey="category"
              tick={{ fontSize: 11 }}
              angle={-30}
              textAnchor="end"
              interval={0}
            />
            <YAxis tick={{ fontSize: 10 }} />
            <Tooltip formatter={(v: number) => v.toFixed(4)} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            {platforms.map((plat) => (
              <Bar
                key={plat}
                dataKey={`${plat}_ece`}
                name={plat}
                fill={PLATFORM_COLORS[plat] ?? "#888"}
                opacity={0.8}
                radius={[3, 3, 0, 0]}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
