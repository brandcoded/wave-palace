"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { VRChatPlaysTable } from "@/features/admin/components/VRChatPlaysTable";
import { downloadUsageLog, getMetricsReport } from "@/features/admin/lib/adminApi";
import type { MetricsReport, MetricTotals } from "@/features/admin/types/metrics";

// Report days are UTC, matching the backend.
function isoDay(daysAgo: number) {
  return new Date(Date.now() - daysAgo * 86_400_000).toISOString().slice(0, 10);
}

function StatCard({ label, value, hint }: { label: string; value: number; hint: string }) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/5 p-4">
      <p className="text-xs text-white/40">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-white">{value.toLocaleString()}</p>
      <p className="mt-1 text-xs text-white/30">{hint}</p>
    </div>
  );
}

function ReportTable({
  title,
  heading,
  rows,
}: {
  title: string;
  heading: string;
  rows: (MetricTotals & { key: string; name: string; detail?: string })[];
}) {
  return (
    <section>
      <h2 className="mb-3 text-xs font-bold uppercase tracking-widest text-white/30">{title}</h2>
      {rows.length === 0 ? (
        <p className="text-sm text-white/40">Nothing recorded in this range.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-white/10">
          <table className="w-full min-w-[32rem] text-sm">
            <thead>
              <tr className="border-b border-white/10 text-left text-xs text-white/40">
                <th className="px-3 py-2">{heading}</th>
                <th className="px-3 py-2 text-right">Qualified plays</th>
                <th className="px-3 py-2 text-right">Listener sessions</th>
                <th className="px-3 py-2 text-right">Minutes</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.key} className="border-b border-white/5">
                  <td className="px-3 py-2 text-white/90">
                    {r.name}
                    {r.detail && <span className="block text-xs text-white/40">{r.detail}</span>}
                  </td>
                  <td className="px-3 py-2 text-right text-white/70">{r.qualified_plays}</td>
                  <td className="px-3 py-2 text-right text-white/70">{r.unique_listeners}</td>
                  <td className="px-3 py-2 text-right text-white/70">{r.listener_minutes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function ReportsPage() {
  const [start, setStart] = useState(() => isoDay(29));
  const [end, setEnd] = useState(() => isoDay(0));
  const [report, setReport] = useState<MetricsReport | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!start || !end) return;
    let current = true;
    setError("");
    setReport(null);
    getMetricsReport(start, end)
      .then((r) => current && setReport(r))
      .catch((e) => current && setError(e instanceof Error ? e.message : "Failed to load report"));
    return () => {
      current = false;
    };
  }, [start, end]);

  async function handleExport() {
    try {
      const url = URL.createObjectURL(await downloadUsageLog(start, end));
      const a = document.createElement("a");
      a.href = url;
      a.download = `wavepalace-internal-usage-${start}_${end}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to export usage log");
    }
  }

  const inputClass =
    "rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white outline-none focus:border-white/30 [color-scheme:dark]";

  return (
    <div className="max-w-4xl">
      <h1 className="sr-only">Reports</h1>
      <p className="mb-6 text-sm text-white/40">
        The figures below cover the web player; VRChat link opens are listed last. Internal metrics, not certified royalty
        data. A qualified play is 30 continuous seconds. Dates are UTC.
      </p>

      <div className="mb-6 flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-xs text-white/40">
          From
          <input type="date" value={start} max={end} onChange={(e) => setStart(e.target.value)} className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-white/40">
          To
          <input type="date" value={end} min={start} onChange={(e) => setEnd(e.target.value)} className={inputClass} />
        </label>
        <button
          onClick={handleExport}
          disabled={!report}
          className="flex items-center gap-2 rounded-lg bg-white/10 px-4 py-2 text-sm font-medium text-white transition hover:bg-white/20 disabled:opacity-40"
        >
          <Download className="h-4 w-4" /> Export usage log (CSV)
        </button>
      </div>

      {error && <p role="alert" className="mb-4 text-sm text-red-300">{error}</p>}

      {!report ? (
        !error && <p className="text-sm text-white/40">Loading…</p>
      ) : (
        <div className="flex flex-col gap-8">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="Qualified plays" value={report.totals.qualified_plays} hint={`${report.totals.plays_started} started`} />
            <StatCard label="Listener sessions" value={report.totals.unique_listeners} hint="Anonymous browser sessions" />
            <StatCard label="Listener minutes" value={report.totals.listener_minutes} hint="Counted in 15s steps" />
            <StatCard label="Listening hours" value={report.totals.aggregate_tuning_hours} hint="Aggregate" />
          </div>
          <ReportTable
            title="Channels"
            heading="Channel"
            rows={report.channels.map((c) => ({ ...c, key: c.channel_slug, name: c.channel_title, detail: c.host_name }))}
          />
          <ReportTable
            title="Artists"
            heading="Artist"
            rows={report.artists.map((a) => ({ ...a, key: a.artist, name: a.artist }))}
          />
          <ReportTable
            title="Tracks"
            heading="Track"
            rows={report.tracks.map((t) => ({
              ...t,
              key: `${t.channel_slug}:${t.track_url}`,
              name: t.track_title || "Untitled",
              detail: [t.artist, t.isrc].filter(Boolean).join(" · "),
            }))}
          />
        </div>
      )}

      <VRChatPlaysTable start={start} end={end} />
    </div>
  );
}
