"use client";

import { useEffect, useState } from "react";
import { getChannelWorlds, type ChannelWorlds } from "@/features/admin/lib/adminApi";

const STATE_TEXT: Record<ChannelWorlds["state"], string> = {
  connected: "Connected to VRChat.",
  not_checked: "Not checked yet.",
  not_configured: "Headcounts are off: the VRChat sign-in is not set on the server.",
  needs_two_factor:
    "VRChat asked for a second sign-in step. Turn on authenticator-app 2FA and set VRCHAT_TOTP_SECRET on the server.",
  sign_in_failed: "VRChat rejected the sign-in. Check the username and password on the server. Next try in an hour.",
  unavailable: "VRChat could not be reached. Try again in a few minutes.",
};

export function VRChatWorlds({
  slug,
  value,
  onChange,
}: {
  slug: string;
  value: string[];
  onChange: (ids: string[]) => void;
}) {
  const [info, setInfo] = useState<ChannelWorlds | null>(null);

  useEffect(() => {
    getChannelWorlds(slug).then(setInfo).catch(() => setInfo(null));
  }, [slug]);

  return (
    <div className="flex flex-col gap-2">
      <label htmlFor="vrchatWorlds" className="text-xs text-white/40">
        Worlds that play this channel, one link or ID per line (up to 5). The channel page shows how
        many of them have people in them.
      </label>
      <textarea
        id="vrchatWorlds"
        rows={3}
        value={value.join("\n")}
        onChange={(e) => onChange(e.target.value.split("\n"))}
        placeholder="https://vrchat.com/home/world/wrld_..."
        className="rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white outline-none focus:border-white/30"
      />
      {info && <p className="text-xs text-white/50">{STATE_TEXT[info.state]}</p>}
      {info?.worlds.map((w) => (
        <p key={w.id} className="text-xs text-white/70">
          {w.name ?? w.id}
          {w.occupants !== null && ` — ${w.occupants} in world now`}
        </p>
      ))}
    </div>
  );
}
