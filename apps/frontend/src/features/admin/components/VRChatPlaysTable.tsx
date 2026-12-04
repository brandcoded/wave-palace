"use client";

import { useEffect, useState } from "react";
import { getStreamPlayers, getVRChatPlays, type StreamPlayers, type VRChatPlays } from "@/features/admin/lib/adminApi";

export function VRChatPlaysTable({ start, end }: { start: string; end: string }) {
  const [rows, setRows] = useState<VRChatPlays[] | null>(null);

  const [players, setPlayers] = useState<StreamPlayers[]>([]);

  useEffect(() => {
    if (start && end) getStreamPlayers(start, end).then(setPlayers).catch(() => setPlayers([]));
    if (start && end) getVRChatPlays(start, end).then(setRows).catch(() => setRows(null));
  }, [start, end]);

  return (
    <section className="mt-8">
      {players.length > 0 && (
        <div className="mb-8">
          <h2 className="mb-1 text-xs font-bold uppercase tracking-widest text-white/30">Endless link players</h2>
          <p className="mb-3 text-xs text-white/40">
            Estimated from audio served. A player is one headset, PC or tab, not a confirmed person.
          </p>
          <table className="w-full rounded-xl border border-white/10 text-sm">
            <thead>
              <tr className="border-b border-white/10 text-left text-xs text-white/40">
                <th className="px-3 py-2">Channel</th>
                <th className="px-3 py-2 text-right">Playing now</th>
                <th className="px-3 py-2 text-right">Seats taken</th>
                <th className="px-3 py-2 text-right">Peak</th>
                <th className="px-3 py-2 text-right">Listening hours</th>
              </tr>
            </thead>
            <tbody>
              {players.map((p) => (
                <tr key={p.channel_slug} className="border-b border-white/5">
                  <td className="px-3 py-2 text-white/90">{p.channel_slug}</td>
                  <td className="px-3 py-2 text-right text-white/70">{p.players_now}</td>
                  <td className="px-3 py-2 text-right text-white/70">{p.capacity ? `${p.seats_taken} of ${p.capacity}` : "—"}</td>
                  <td className="px-3 py-2 text-right text-white/70">{p.peak_players}</td>
                  <td className="px-3 py-2 text-right text-white/70">{p.listening_hours}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <h2 className="mb-1 text-xs font-bold uppercase tracking-widest text-white/30">VRChat link opens</h2>
      <p className="mb-3 text-xs text-white/40">
        How often each VRChat link was opened. It cannot show the world or how long anyone stayed.
      </p>
      {!rows?.length ? (
        <p className="text-sm text-white/40">Nothing recorded in this range.</p>
      ) : (
        <table className="w-full rounded-xl border border-white/10 text-sm">
          <thead>
            <tr className="border-b border-white/10 text-left text-xs text-white/40">
              <th className="px-3 py-2">Channel</th>
              <th className="px-3 py-2 text-right">Opens</th>
              <th className="px-3 py-2 text-right">Connections (daily, added up)</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.channel_slug} className="border-b border-white/5">
                <td className="px-3 py-2 text-white/90">{r.channel_title}</td>
                <td className="px-3 py-2 text-right text-white/70">{r.opens}</td>
                <td className="px-3 py-2 text-right text-white/70">{r.connections}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
