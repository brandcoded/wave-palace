"use client";

import { useEffect, useState } from "react";
import { ArrowUp, Trash2 } from "lucide-react";
import { getCalendarStatus, type CalendarStatus } from "@/features/admin/lib/adminApi";
import type { CalendarSource } from "@/features/channels/types/channel";

const STATE_TEXT: Record<CalendarStatus["state"], string> = {
  connected: "Connected to VRChat.",
  not_checked: "Not checked yet.",
  not_configured: "Events are off: the VRChat sign-in is not set on the server.",
  needs_two_factor:
    "VRChat asked for a second sign-in step. Turn on authenticator-app 2FA and set VRCHAT_TOTP_SECRET on the server.",
  sign_in_failed: "VRChat rejected the sign-in. Check the username and password on the server. Next try in an hour.",
  unavailable: "VRChat could not be reached. Try again in a few minutes.",
};

const input =
  "rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white outline-none focus:border-white/30";

export function CalendarSources({
  slug,
  value,
  onChange,
}: {
  slug: string;
  value: CalendarSource[];
  onChange: (sources: CalendarSource[]) => void;
}) {
  const [status, setStatus] = useState<CalendarStatus | null>(null);

  useEffect(() => {
    getCalendarStatus(slug).then(setStatus).catch(() => setStatus(null));
  }, [slug]);

  const update = (i: number, patch: Partial<CalendarSource>) =>
    onChange(value.map((s, j) => (j === i ? { ...s, ...patch } : s)));

  const moveUp = (i: number) => {
    const next = [...value];
    [next[i - 1], next[i]] = [next[i], next[i - 1]];
    onChange(next);
  };

  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs text-white/40">
        VRChat groups whose live and upcoming events appear on the channel page. The next timed event also appears
        on the VRChat video, which updates itself within a day. Automatic updates are paused until January 1, 2027: use Re-mux for VRChat. Save to apply.
      </p>
      {status && (
        <p className="text-xs text-white/50">
          {STATE_TEXT[status.state]}
          {status.state === "connected" && ` ${status.found} live or upcoming events found.`}
        </p>
      )}
      {value.map((s, i) => (
        <div key={i} className="flex flex-wrap items-center gap-2">
          <input
            aria-label={`Group link ${i + 1}`}
            value={s.group_id}
            onChange={(e) => update(i, { group_id: e.target.value })}
            placeholder="Group link or ID"
            className={`${input} min-w-0 flex-[2_1_12rem]`}
          />
          <input
            aria-label={`Group name ${i + 1}`}
            value={s.label}
            onChange={(e) => update(i, { label: e.target.value })}
            placeholder="Name"
            className={`${input} min-w-0 flex-[1_1_8rem]`}
          />
          <label className="flex items-center gap-1.5 text-xs text-white/60">
            <input type="checkbox" checked={s.sponsored} onChange={(e) => update(i, { sponsored: e.target.checked })} />
            Sponsored
          </label>
          <button type="button" aria-label="Move up" disabled={i === 0} onClick={() => moveUp(i)} className="p-2 text-white/40 hover:text-white disabled:opacity-20">
            <ArrowUp className="h-4 w-4" />
          </button>
          <button type="button" aria-label="Remove" onClick={() => onChange(value.filter((_, j) => j !== i))} className="p-2 text-white/40 hover:text-red-400">
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ))}
      <button
        type="button"
        onClick={() => onChange([...value, { group_id: "", label: "", sponsored: false }])}
        className="self-start rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/70 hover:bg-white/10"
      >
        Add group calendar
      </button>
    </div>
  );
}
