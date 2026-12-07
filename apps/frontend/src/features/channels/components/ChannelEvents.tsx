"use client";

import { useEffect, useState } from "react";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

type ChannelEvent = { title: string; starts_at: string; group: string; sponsored: boolean; platform?: string };
type Events = { live: ChannelEvent[]; upcoming: ChannelEvent[] };

const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

/** Live and upcoming group events. Renders nothing when there are none. */
export function ChannelEvents({ slug }: { slug: string }) {
  const [events, setEvents] = useState<Events | null>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    // The first answer can be empty while the server fetches, so check again soon.
    const load = (next: number) =>
      fetch(`${API_BASE}/api/channels/${slug}/events`)
        .then((r) => (r.ok ? r.json() : null))
        .then((data) => !stopped && data && setEvents(data))
        .catch(() => {})
        .finally(() => {
          if (!stopped) timer = setTimeout(() => load(60_000), next);
        });
    load(5_000);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [slug]);

  const items = events ? [...events.live.map((e) => ({ ...e, live: true })), ...events.upcoming.slice(0, 3).map((e) => ({ ...e, live: false }))] : [];
  if (!items.length) return null;

  return (
    <section aria-label="Events" className="rounded-2xl border border-white/10 bg-white/5 p-4">
      <h2 className="mb-3 text-xs font-bold uppercase tracking-widest text-white/40">Events</h2>
      <ul className="flex flex-col gap-3">
        {items.map((e) => (
          <li key={`${e.title}-${e.starts_at}`}>
            <p className="text-sm text-white">{e.title}</p>
            <p className="text-xs text-white/50">
              {e.live ? <span className="font-semibold text-emerald-400">● Live now</span> : when(e.starts_at)}
              {e.platform && ` · ${e.platform}`}
              {e.group && ` · ${e.group}`}
              {e.sponsored && " · Sponsored"}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
