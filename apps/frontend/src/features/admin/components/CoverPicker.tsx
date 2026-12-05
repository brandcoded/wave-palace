"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2 } from "lucide-react";
import { coverFromVideo, getDefaultCover, uploadImage } from "@/features/admin/lib/adminApi";

const ADMIN_CALLS = { upload: uploadImage, frame: coverFromVideo, fallback: getDefaultCover };

const BUTTON =
  "flex w-fit cursor-pointer items-center gap-2 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/70 transition hover:bg-white/10 disabled:opacity-50";

/** A channel's cover: upload one, take a frame from its video loop, or use the site default. */
export function CoverPicker({
  value,
  videoUrl,
  onChange,
  calls = ADMIN_CALLS,
}: {
  value: string;
  videoUrl: string;
  onChange: (url: string) => void;
  calls?: typeof ADMIN_CALLS;
}) {
  const [fallback, setFallback] = useState("");
  const [picking, setPicking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    calls.fallback().then(setFallback).catch(() => {});
  }, [calls]);

  async function run(task: () => Promise<{ url: string }>) {
    setBusy(true);
    setError("");
    try {
      onChange((await task()).url);
      setPicking(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const shown = value || fallback;

  return (
    <div className="flex flex-col gap-3">
      {shown ? (
        <img src={shown} alt="Cover" className="h-24 w-40 rounded-lg object-cover ring-1 ring-white/10" />
      ) : (
        <p className="text-xs text-white/40">No cover yet.</p>
      )}
      {!value && fallback && <p className="text-xs text-white/40">Using the site default.</p>}

      <div className="flex flex-wrap gap-2">
        <label className={BUTTON}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" />}
          Upload image
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="sr-only"
            disabled={busy}
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) run(() => calls.upload(file));
            }}
          />
        </label>
        {videoUrl && (
          <button type="button" className={BUTTON} onClick={() => setPicking((p) => !p)}>
            {picking ? "Cancel" : "Pick from video"}
          </button>
        )}
        {value && fallback && (
          <button type="button" className={BUTTON} onClick={() => onChange("")}>
            Use site default
          </button>
        )}
      </div>

      {picking && videoUrl && (
        <div className="flex flex-col gap-2">
          <p className="text-xs text-white/40">Pause on the picture you want.</p>
          <video ref={video} src={videoUrl} controls muted playsInline className="w-full max-w-sm rounded-lg" />
          <button
            type="button"
            className={BUTTON}
            disabled={busy}
            onClick={() => run(() => calls.frame(videoUrl, video.current?.currentTime ?? 0))}
          >
            {busy && <Loader2 className="h-4 w-4 animate-spin" />}
            Use this frame
          </button>
        </div>
      )}
      {error && <p className="text-xs text-red-400">{error}</p>}
    </div>
  );
}
