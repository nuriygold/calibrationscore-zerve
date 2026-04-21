import React, { useState } from "react";
import { api } from "./api";
import { useData } from "./hooks/useData";
import { CalibrationCurve } from "./components/CalibrationCurve";
import { PlatformComparison } from "./components/PlatformComparison";
import { FadeFeed } from "./components/FadeFeed";
import { MarketBrowser } from "./components/MarketBrowser";

const REFRESH_MS = 10 * 60 * 1000; // 10 minutes

type Tab = "calibration" | "comparison" | "fade" | "browser";

const TABS: { id: Tab; label: string; icon: string }[] = [
  { id: "calibration", label: "Calibration Curves", icon: "📈" },
  { id: "comparison", label: "Platform Comparison", icon: "⚖️" },
  { id: "fade", label: "Fade Signal Feed", icon: "🎯" },
  { id: "browser", label: "Market Browser", icon: "🔍" },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>("fade");

  const calData = useData(api.calibration, [], REFRESH_MS);
  const brierData = useData(api.brier, [], REFRESH_MS);
  const fadeData = useData(() => api.fade(0.05), [], REFRESH_MS);

  const loading = calData.loading || brierData.loading || fadeData.loading;
  const hasError = calData.error || brierData.error || fadeData.error;

  return (
    <div className="min-h-screen bg-gray-50 font-sans">
      {/* Header */}
      <header className="bg-white border-b border-gray-100 sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-gray-900 tracking-tight">
              📊 Calibration Score
            </h1>
            <p className="text-xs text-gray-400 mt-0.5">
              Cross-platform prediction market audit · Polymarket · Kalshi · Metaculus
            </p>
          </div>
          <div className="flex items-center gap-3">
            {loading && (
              <span className="text-xs text-gray-400 animate-pulse">Syncing...</span>
            )}
            {hasError && (
              <span className="text-xs text-red-400">API unreachable — showing cached data</span>
            )}
            <a
              href="/docs"
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs px-3 py-1.5 border border-gray-200 rounded-lg text-gray-600 hover:bg-gray-50 transition-colors"
            >
              API Docs
            </a>
          </div>
        </div>

        {/* Tab bar */}
        <div className="max-w-6xl mx-auto px-6 flex gap-1 pb-0">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                activeTab === tab.id
                  ? "border-indigo-500 text-indigo-700"
                  : "border-transparent text-gray-500 hover:text-gray-700"
              }`}
            >
              <span className="mr-1.5">{tab.icon}</span>
              {tab.label}
            </button>
          ))}
        </div>
      </header>

      {/* Main content */}
      <main className="max-w-6xl mx-auto px-6 py-8">
        {activeTab === "calibration" && (
          <section>
            <div className="mb-6">
              <h2 className="text-base font-semibold text-gray-800">Calibration Curves</h2>
              <p className="text-sm text-gray-500 mt-1">
                Each dot is a probability decile. The dashed diagonal is perfect calibration.
                Dots above the line = underpriced; dots below = overpriced.
              </p>
            </div>
            {calData.data ? (
              <CalibrationCurve data={calData.data} />
            ) : calData.loading ? (
              <LoadingState />
            ) : (
              <ErrorState message={calData.error ?? "Failed to load"} />
            )}
          </section>
        )}

        {activeTab === "comparison" && (
          <section>
            <div className="mb-6">
              <h2 className="text-base font-semibold text-gray-800">Platform Comparison</h2>
              <p className="text-sm text-gray-500 mt-1">
                Brier scores and ECE across all platforms and categories.
                Lower Brier = better calibrated.
              </p>
            </div>
            {brierData.data ? (
              <PlatformComparison data={brierData.data} />
            ) : brierData.loading ? (
              <LoadingState />
            ) : (
              <ErrorState message={brierData.error ?? "Failed to load"} />
            )}
          </section>
        )}

        {activeTab === "fade" && (
          <section>
            <div className="mb-6">
              <h2 className="text-base font-semibold text-gray-800">Fade Signal Feed</h2>
              <p className="text-sm text-gray-500 mt-1">
                Live open markets where historical calibration patterns suggest systematic mispricing.
                Refreshes every 10 minutes.
              </p>
            </div>
            {fadeData.data ? (
              <FadeFeed
                signals={fadeData.data.signals}
                generatedAt={fadeData.data.generated_at}
                loading={fadeData.loading}
              />
            ) : fadeData.loading ? (
              <LoadingState />
            ) : (
              <ErrorState message={fadeData.error ?? "Failed to load"} />
            )}
          </section>
        )}

        {activeTab === "browser" && (
          <section>
            <div className="mb-6">
              <h2 className="text-base font-semibold text-gray-800">Historical Market Browser</h2>
              <p className="text-sm text-gray-500 mt-1">
                Searchable resolved market history across all three platforms.
              </p>
            </div>
            <MarketBrowser />
          </section>
        )}
      </main>
    </div>
  );
}

function LoadingState() {
  return (
    <div className="text-center py-20 text-gray-400 text-sm">
      <div className="animate-spin inline-block w-6 h-6 border-2 border-gray-300 border-t-indigo-500 rounded-full mb-3" />
      <div>Loading data...</div>
    </div>
  );
}

function ErrorState({ message }: { message: string }) {
  return (
    <div className="text-center py-16">
      <div className="text-red-400 text-sm mb-2">Failed to load data</div>
      <div className="text-xs text-gray-400">{message}</div>
      <div className="text-xs text-gray-400 mt-1">
        Make sure the API is running at the configured URL.
      </div>
    </div>
  );
}
