"use client";

import { useState } from "react";

export type HostImageStyle = "waist" | "full" | "logo";

const STYLES: [HostImageStyle, string][] = [
  ["waist", "Waist up"],
  ["full", "Full body"],
  ["logo", "Group logo"],
];

interface Props {
  value: string;
  style: HostImageStyle;
  upload: (file: File) => Promise<{ url: string }>;
  onChange: (url: string) => void;
  onStyle: (style: HostImageStyle) => void;
}

/** The picture of the host (or group logo) shown on the VR video. */
export function HostImagePicker({ value, style, upload, onChange, onStyle }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function pick(file: File) {
    setBusy(true);
    setError("");
    try {
      onChange((await upload(file)).url);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <span className="text-xs font-medium text-white/50">Host image on the VR video</span>
      {value && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={value} alt="Host" className="h-40 w-fit max-w-full rounded-lg bg-white/10 object-contain" />
      )}
      <div className="flex flex-wrap items-center gap-2">
        <label className="w-fit cursor-pointer rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/70 hover:bg-white/10">
          {busy ? "Uploading…" : value ? "Replace image" : "Upload image"}
          <input
            type="file"
            accept="image/png,image/webp"
            className="sr-only"
            disabled={busy}
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) pick(file);
            }}
          />
        </label>
        {value &&
          STYLES.map(([key, label]) => (
            <button
              key={key}
              type="button"
              aria-pressed={style === key}
              onClick={() => onStyle(key)}
              className={`rounded-full border px-3 py-1 text-xs transition ${
                style === key ? "border-wave-400 bg-wave-500/20 text-white" : "border-white/10 text-white/60 hover:bg-white/5"
              }`}
            >
              {label}
            </button>
          ))}
        {value && (
          <button type="button" onClick={() => onChange("")} className="text-xs text-white/40 hover:text-red-400">
            Remove
          </button>
        )}
      </div>
      <p className="text-xs text-white/40">PNG or WebP with a see-through background.</p>
      {error && <p className="text-xs text-red-400">{error}</p>}
    </div>
  );
}
