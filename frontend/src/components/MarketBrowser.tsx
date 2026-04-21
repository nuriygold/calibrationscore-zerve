import React, { useState } from "react";
import { api, MarketRow, PaginatedMarkets } from "../api";
import { useData } from "../hooks/useData";

const PLATFORMS = ["polymarket", "kalshi", "metaculus"];
const CATEGORIES = ["politics", "macro", "crypto", "sports", "ai", "geopolitics", "other"];

const PLATFORM_COLORS: Record<string, string> = {
  polymarket: "#6366f1",
  kalshi: "#10b981",
  metaculus: "#f59e0b",
};

export function MarketBrowser() {
  const [platform, setPlatform] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);

  const { data, loading, error } = useData<PaginatedMarkets>(
    () => api.markets({ platform: platform || undefined, category: category || undefined, page }),
    [platform, category, page],
  );

  const totalPages = data ? Math.ceil(data.total / data.page_size) : 1;

  return (
    <div className="space-y-4">
      <div className="flex gap-3 flex-wrap">
        <div>
          <label className="block text-xs text-gray-400 mb-1">Platform</label>
          <select
            value={platform}
            onChange={(e) => { setPlatform(e.target.value); setPage(1); }}
            className="text-sm border border-gray-200 rounded px-2 py-1"
          >
            <option value="">All</option>
            {PLATFORMS.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-400 mb-1">Category</label>
          <select
            value={category}
            onChange={(e) => { setCategory(e.target.value); setPage(1); }}
            className="text-sm border border-gray-200 rounded px-2 py-1"
          >
            <option value="">All</option>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        {data && (
          <div className="ml-auto self-end text-xs text-gray-500">
            {data.total.toLocaleString()} total markets
          </div>
        )}
      </div>

      {loading && (
        <div className="text-center py-16 text-gray-400 text-sm">Loading...</div>
      )}
      {error && (
        <div className="text-center py-8 text-red-500 text-sm">{error}</div>
      )}

      {data && !loading && (
        <>
          <div className="overflow-x-auto rounded-xl border border-gray-100">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 text-xs text-gray-500 uppercase tracking-wide">
                <tr>
                  <th className="text-left px-4 py-3">Question</th>
                  <th className="text-left px-4 py-3 whitespace-nowrap">Platform</th>
                  <th className="text-left px-4 py-3">Category</th>
                  <th className="text-right px-4 py-3 whitespace-nowrap">Implied Prob</th>
                  <th className="text-right px-4 py-3">Resolved</th>
                  <th className="text-right px-4 py-3">Volume</th>
                  <th className="text-right px-4 py-3 whitespace-nowrap">Closed At</th>
                </tr>
              </thead>
              <tbody>
                {data.markets.map((m) => (
                  <tr key={m.id} className="border-t border-gray-50 hover:bg-gray-50 transition-colors">
                    <td className="px-4 py-3 max-w-xs">
                      <span className="line-clamp-2 text-gray-700">{m.question}</span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className="text-xs font-semibold px-2 py-0.5 rounded text-white"
                        style={{ background: PLATFORM_COLORS[m.platform] ?? "#888" }}
                      >
                        {m.platform}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-500 capitalize">{m.category}</td>
                    <td className="px-4 py-3 text-right font-mono">
                      {(m.implied_prob * 100).toFixed(1)}%
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span
                        className={`text-xs font-semibold px-2 py-0.5 rounded ${
                          m.resolved_yes
                            ? "bg-green-100 text-green-700"
                            : "bg-red-100 text-red-700"
                        }`}
                      >
                        {m.resolved_yes ? "YES" : "NO"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-gray-500">
                      {m.volume_usd !== null
                        ? `$${(m.volume_usd / 1000).toFixed(0)}k`
                        : "—"}
                    </td>
                    <td className="px-4 py-3 text-right text-gray-400 text-xs whitespace-nowrap">
                      {new Date(m.closed_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
              className="text-sm px-3 py-1 border border-gray-200 rounded disabled:opacity-40 hover:bg-gray-50"
            >
              Previous
            </button>
            <span className="text-xs text-gray-500">
              Page {page} of {totalPages}
            </span>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages}
              className="text-sm px-3 py-1 border border-gray-200 rounded disabled:opacity-40 hover:bg-gray-50"
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}
