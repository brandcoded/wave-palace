"use client";

import { useEffect, useState } from "react";
import { Loader2, Plus, X } from "lucide-react";
import { getVideoBuilds, saveVideoBuilds, type VideoBuilds } from "@/features/admin/lib/adminApi";

const MAX_TIMES = 4;
const INPUT = "rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-sm text-white outline-none focus:border-white/30 [color-scheme:dark]";

const eastern = (iso: string) =>
  `${new Date(iso).toLocaleString("en-US", {
    timeZone: "America/New_York", weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  })} ET`;

export default function VideoBuildsPage() {
  const [data, setData] = useState<VideoBuilds | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    getVideoBuilds().then(setData).catch(() => setMessage("Couldn't load the settings. Reload to try again."));
  }, []);

  if (!data) return <p className="text-sm text-white/50">{message || "Loading…"}</p>;

  const set = (patch: Partial<VideoBuilds>) => {
    setData({ ...data, ...patch });
    setMessage("");
  };
  const times = data.times.filter(Boolean);

  async function save() {
    if (!data) return;
    setSaving(true);
    try {
      const { enabled, pausedUntil, includeEdits } = data;
      setData(await saveVideoBuilds({ enabled, pausedUntil, includeEdits, times }));
      setMessage("Saved");
    } catch {
      setMessage("Couldn't save. Check your connection and try again.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex max-w-xl flex-col gap-5">
      <div>
        <h1 className="text-lg font-semibold text-white">VR video builds</h1>
        <p className="mt-1 text-sm text-white/50">
          Videos rebuild by themselves when a group event is added, removed, moved or has started. Each long
          mix build uses about 1.4 GB of server bandwidth. The build buttons on a channel always work.
        </p>
      </div>

      <div className="rounded-lg border border-white/10 bg-white/5 p-4 text-sm text-white/70">
        <p>{data.nextRunAt ? `Next check: ${eastern(data.nextRunAt)}` : "Automatic builds are off."}</p>
        {data.lastRunAt && (
          <p className="mt-1 text-white/50">
            Last check: {eastern(data.lastRunAt)} · {data.lastBuilt.length ? `built ${data.lastBuilt.join(", ")}` : "nothing built"}
          </p>
        )}
      </div>

      <label className="flex items-center gap-2 text-sm text-white/80">
        <input type="checkbox" checked={data.enabled} onChange={(e) => set({ enabled: e.target.checked })} className="accent-cyan-400" />
        Automatic builds
      </label>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="pausedUntil" className="text-xs font-medium text-white/50">Pause until (optional)</label>
        <div className="flex items-center gap-2">
          <input id="pausedUntil" type="date" value={data.pausedUntil} onChange={(e) => set({ pausedUntil: e.target.value })} className={INPUT} />
          {data.pausedUntil && (
            <button type="button" onClick={() => set({ pausedUntil: "" })} className="text-xs text-white/50 hover:text-white">Clear</button>
          )}
        </div>
      </div>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1.5 text-xs font-medium text-white/50">Build times (Eastern)</legend>
        {data.times.map((time, i) => (
          <div key={i} className="flex items-center gap-2">
            <input
              type="time"
              aria-label={`Build time ${i + 1}`}
              value={time}
              onChange={(e) => set({ times: data.times.map((t, j) => (j === i ? e.target.value : t)) })}
              className={INPUT}
            />
            {data.times.length > 1 && (
              <button type="button" aria-label={`Remove build time ${i + 1}`} onClick={() => set({ times: data.times.filter((_, j) => j !== i) })} className="text-white/30 hover:text-red-400">
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
        ))}
        {data.times.length < MAX_TIMES && (
          <button type="button" onClick={() => set({ times: [...data.times, "18:00"] })} className="flex w-fit items-center gap-1 text-sm text-white/60 hover:text-white">
            <Plus className="h-4 w-4" /> Add a time
          </button>
        )}
      </fieldset>

      <label className="flex items-start gap-2 text-sm text-white/80">
        <input type="checkbox" checked={data.includeEdits} onChange={(e) => set({ includeEdits: e.target.checked })} className="mt-1 accent-cyan-400" />
        <span>
          Include saved edits
          <span className="block text-xs text-white/40">Also build channels with title, picture or track changes waiting.</span>
        </span>
      </label>

      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={save}
          disabled={saving || !times.length}
          className="flex w-fit items-center gap-2 rounded-lg bg-white/10 px-4 py-1.5 text-sm font-medium text-white transition hover:bg-white/20 disabled:opacity-50"
        >
          {saving && <Loader2 className="h-4 w-4 animate-spin" />} Save
        </button>
        {message && <span role="status" className="text-xs text-white/50">{message}</span>}
      </div>
    </div>
  );
}
