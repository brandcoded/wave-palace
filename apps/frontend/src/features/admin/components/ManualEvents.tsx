"use client";

import { useState } from "react";
import { Trash2 } from "lucide-react";
import type { ManualEvent } from "@/features/channels/types/channel";

const PLATFORMS = ["VRChat", "Altspace", "Somnium Space", "Resonite"];
const INPUT =
  "min-w-0 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white outline-none focus:border-white/30 [color-scheme:dark]";

/** ISO time -> the value a datetime-local input shows, in the viewer's own time. */
function toLocal(iso: string) {
  const date = new Date(iso);
  if (!iso || Number.isNaN(date.getTime())) return "";
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

export function ManualEvents({ value, onChange }: { value: ManualEvent[]; onChange: (events: ManualEvent[]) => void }) {
  // Rows where "Other" was picked, so the name box stays while it is empty.
  const [custom, setCustom] = useState<Set<number>>(new Set());
  const update = (i: number, patch: Partial<ManualEvent>) =>
    onChange(value.map((e, j) => (j === i ? { ...e, ...patch } : e)));

  return (
    <div className="flex flex-col gap-3">
      <p className="text-xs text-white/40">
        For platforms without a calendar we can read, or one-off events. They are listed with the group events and
        drop off after they end. Times are in your local time. Save to apply.
      </p>
      {value.map((e, i) => {
        const other = custom.has(i) || !PLATFORMS.includes(e.platform);
        return (
          <div key={i} className="flex flex-wrap items-center gap-2 rounded-lg border border-white/10 p-2">
            <input aria-label={`Event title ${i + 1}`} value={e.title} placeholder="Event title" onChange={(ev) => update(i, { title: ev.target.value })} className={`${INPUT} flex-[2_1_14rem]`} />
            <select
              aria-label={`Platform ${i + 1}`}
              value={other ? "Other" : e.platform}
              onChange={(ev) => {
                const next = new Set(custom);
                if (ev.target.value === "Other") next.add(i);
                else next.delete(i);
                setCustom(next);
                update(i, { platform: ev.target.value === "Other" ? "" : ev.target.value });
              }}
              className={INPUT}
            >
              {[...PLATFORMS, "Other"].map((p) => <option key={p}>{p}</option>)}
            </select>
            {other && (
              <input aria-label={`Platform name ${i + 1}`} value={e.platform} placeholder="Platform name" onChange={(ev) => update(i, { platform: ev.target.value })} className={`${INPUT} flex-[1_1_8rem]`} />
            )}
            <input aria-label={`Host or group ${i + 1}`} value={e.host} placeholder="Host or group (optional)" onChange={(ev) => update(i, { host: ev.target.value })} className={`${INPUT} flex-[1_1_10rem]`} />
            <input
              aria-label={`Start ${i + 1}`}
              type="datetime-local"
              value={toLocal(e.starts_at)}
              onChange={(ev) => update(i, { starts_at: ev.target.value ? new Date(ev.target.value).toISOString() : "" })}
              className={INPUT}
            />
            <label className="flex items-center gap-1.5 text-xs text-white/60">
              Hours
              <input type="number" min={0.5} max={24} step={0.5} value={e.hours} onChange={(ev) => update(i, { hours: Number(ev.target.value) })} className={`${INPUT} w-20`} />
            </label>
            <button type="button" aria-label={`Remove event ${i + 1}`} onClick={() => { setCustom(new Set()); onChange(value.filter((_, j) => j !== i)); }} className="p-2 text-white/40 hover:text-red-400">
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        );
      })}
      <button
        type="button"
        onClick={() => onChange([...value, { title: "", platform: "VRChat", host: "", starts_at: "", hours: 2 }])}
        className="self-start rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/70 hover:bg-white/10"
      >
        Add event
      </button>
    </div>
  );
}
