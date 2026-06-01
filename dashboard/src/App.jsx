import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import "./index.css";
import { useMetricStream } from "./hooks/useMetricStream";

const STORE_ID = "ST1008";

function formatPercent(value) {
  return `${((value || 0) * 100).toFixed(1)}%`;
}

function metricCards(metrics) {
  return [
    {
      label: "Unique Visitors",
      value: metrics?.unique_visitors ?? 0,
      accent: "from-fuchsia-500 to-pink-500",
    },
    {
      label: "Conversion Rate",
      value: formatPercent(metrics?.conversion_rate),
      accent: "from-violet-500 to-indigo-500",
    },
    {
      label: "Current Queue",
      value: metrics?.current_queue_depth ?? 0,
      accent: "from-amber-400 to-orange-500",
    },
    {
      label: "Abandonment",
      value: formatPercent(metrics?.abandonment_rate),
      accent: "from-emerald-400 to-teal-500",
    },
  ];
}

function severityClass(severity) {
  if (severity === "CRITICAL") {
    return "bg-red-500/20 text-red-200 ring-red-400/40";
  }
  if (severity === "WARN") {
    return "bg-amber-500/20 text-amber-200 ring-amber-400/40";
  }
  return "bg-sky-500/20 text-sky-200 ring-sky-400/40";
}

function heatColor(score) {
  const value = Math.max(0, Math.min(100, score || 0));
  if (value >= 75) return "bg-red-500";
  if (value >= 50) return "bg-orange-500";
  if (value >= 25) return "bg-yellow-500";
  return "bg-emerald-500";
}

function App() {
  const { metrics, history, status, apiBaseUrl } = useMetricStream(STORE_ID);
  const [heatmap, setHeatmap] = useState([]);
  const [anomalies, setAnomalies] = useState([]);

  useEffect(() => {
    let ignore = false;

    async function refreshSidePanels() {
      try {
        const [heatmapResponse, anomalyResponse] = await Promise.all([
          fetch(`${apiBaseUrl}/stores/${STORE_ID}/heatmap`),
          fetch(`${apiBaseUrl}/stores/${STORE_ID}/anomalies`),
        ]);
        const heatmapData = await heatmapResponse.json();
        const anomalyData = await anomalyResponse.json();
        if (!ignore) {
          setHeatmap(heatmapData.zones || []);
          setAnomalies(anomalyData.active_anomalies || []);
        }
      } catch {
        if (!ignore) {
          setHeatmap([]);
          setAnomalies([]);
        }
      }
    }

    refreshSidePanels();
    const interval = setInterval(refreshSidePanels, 5000);
    return () => {
      ignore = true;
      clearInterval(interval);
    };
  }, [apiBaseUrl, metrics?.timestamp]);

  const cards = useMemo(() => metricCards(metrics), [metrics]);

  return (
    <main className="min-h-screen bg-slate-950 px-6 py-8 text-slate-100">
      <section className="mx-auto max-w-7xl">
        <header className="mb-8 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-sm uppercase tracking-[0.35em] text-fuchsia-300">
              Live Store Intelligence
            </p>
            <h1 className="mt-2 text-4xl font-black tracking-tight text-white">
              Brigade Bangalore - {STORE_ID}
            </h1>
            <p className="mt-2 text-slate-400">
              SSE metrics, rolling conversion trend, dwell heatmap, and active anomalies.
            </p>
          </div>
          <div className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm">
            <span className="mr-2 inline-block h-2 w-2 rounded-full bg-emerald-400" />
            {status}
          </div>
        </header>

        <section className="grid gap-4 md:grid-cols-4">
          {cards.map((card) => (
            <article
              key={card.label}
              className="overflow-hidden rounded-3xl border border-white/10 bg-white/[0.04] p-5 shadow-2xl shadow-black/20"
            >
              <div className={`mb-5 h-1.5 rounded-full bg-gradient-to-r ${card.accent}`} />
              <p className="text-sm text-slate-400">{card.label}</p>
              <p className="mt-3 text-3xl font-black text-white">{card.value}</p>
            </article>
          ))}
        </section>

        <section className="mt-6 grid gap-6 lg:grid-cols-[1.5fr_1fr]">
          <article className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
            <h2 className="text-xl font-bold">Conversion Rate - Rolling 20 Points</h2>
            <div className="mt-6 h-80">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={history}>
                  <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                  <XAxis dataKey="time" stroke="#94a3b8" tick={{ fontSize: 12 }} />
                  <YAxis stroke="#94a3b8" tickFormatter={(value) => `${value * 100}%`} />
                  <Tooltip
                    contentStyle={{
                      background: "#0f172a",
                      border: "1px solid rgba(255,255,255,0.1)",
                      borderRadius: 16,
                    }}
                    formatter={(value) => [formatPercent(value), "Conversion"]}
                  />
                  <Line
                    type="monotone"
                    dataKey="conversion_rate"
                    stroke="#e879f9"
                    strokeWidth={3}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </article>

          <article className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
            <h2 className="text-xl font-bold">Zone Heatmap</h2>
            <p className="mt-1 text-sm text-slate-400">Green is low dwell, red is high dwell.</p>
            <div className="mt-5 grid grid-cols-2 gap-3">
              {heatmap.length === 0 ? (
                <p className="col-span-2 rounded-2xl border border-dashed border-white/10 p-6 text-slate-400">
                  Waiting for zone events.
                </p>
              ) : (
                heatmap.map((zone) => (
                  <div
                    key={zone.zone_id}
                    className={`${heatColor(zone.dwell_score)} rounded-2xl p-4 text-slate-950 shadow-lg`}
                  >
                    <p className="font-black">{zone.zone_id}</p>
                    <p className="text-sm">Dwell {zone.avg_dwell_ms} ms</p>
                    <p className="text-sm">Visits {zone.visit_frequency}</p>
                  </div>
                ))
              )}
            </div>
          </article>
        </section>

        <section className="mt-6 rounded-3xl border border-white/10 bg-white/[0.04] p-6">
          <h2 className="text-xl font-bold">Active Anomalies</h2>
          <div className="mt-4 space-y-3">
            {anomalies.length === 0 ? (
              <p className="rounded-2xl border border-dashed border-white/10 p-5 text-slate-400">
                No active anomalies detected.
              </p>
            ) : (
              anomalies.map((anomaly, index) => (
                <article key={`${anomaly.anomaly_type}-${index}`} className="rounded-2xl bg-slate-900 p-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold ring-1 ${severityClass(
                        anomaly.severity,
                      )}`}
                    >
                      {anomaly.severity}
                    </span>
                    <h3 className="font-bold text-white">{anomaly.anomaly_type}</h3>
                  </div>
                  <p className="mt-2 text-slate-300">{anomaly.description}</p>
                  <p className="mt-1 text-sm text-slate-500">{anomaly.suggested_action}</p>
                </article>
              ))
            )}
          </div>
        </section>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
