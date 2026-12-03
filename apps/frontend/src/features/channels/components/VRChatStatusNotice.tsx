"use client";

import { useEffect, useState } from "react";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

/** Shown only while VRChat itself reports a major problem. */
export function VRChatStatusNotice() {
  const [problem, setProblem] = useState("");

  useEffect(() => {
    fetch(`${API_BASE}/api/vrchat/status`)
      .then((r) => (r.ok ? r.json() : null))
      .then((s) => {
        if (s && (s.indicator === "major" || s.indicator === "critical")) setProblem(s.description);
      })
      .catch(() => {});
  }, []);

  if (!problem) return null;
  return (
    <p role="status" className="rounded-xl border border-amber-400/30 bg-amber-400/10 px-4 py-2 text-sm text-amber-200">
      VRChat is reporting problems ({problem}). In-world playback may not work right now.{" "}
      <a href="https://status.vrchat.com" target="_blank" rel="noopener noreferrer" className="underline">
        VRChat status
      </a>
    </p>
  );
}
