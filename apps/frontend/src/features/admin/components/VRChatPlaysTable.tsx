"use client";

import { useEffect, useState } from "react";
import { getVRChatPlays, type VRChatPlays } from "@/features/admin/lib/adminApi";

export function VRChatPlaysTable({ start, end }: { start: string; end: string }) {
  const [rows, setRows] = useState<VRChatPlays[] | null>(null);

  useEffect(() => {
    if (start && end) getVRChatPlays(start, end).then(setRows).catch(() => setRows(null));
  }, [start, end]);

  return (
    <section className="mt-8">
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
