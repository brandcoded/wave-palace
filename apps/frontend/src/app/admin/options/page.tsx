"use client";

import { useEffect, useState } from "react";
import {
  getDefaultCover,
  getOptions,
  setDefaultCover,
  updateOptions,
  uploadImage,
} from "@/features/admin/lib/adminApi";
import type { SubmissionOptions } from "@/features/admin/types/admin";
import { X, Plus, Loader2 } from "lucide-react";

const FIELDS = ["genre", "mood", "energy", "theme"] as const;
type Field = (typeof FIELDS)[number];

function OptionList({
  field,
  options: initial,
}: {
  field: Field;
  options: string[];
}) {
  const [options, setOptions] = useState(initial);
  const [input, setInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  function add() {
    const v = input.trim();
    if (!v || options.includes(v)) return;
    setOptions((prev) => [...prev, v]);
    setInput("");
  }

  function remove(opt: string) {
    setOptions((prev) => prev.filter((o) => o !== opt));
  }

  async function save() {
    setSaving(true);
    setError("");
    try {
      await updateOptions(field, options);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch {
      setError("Couldn't save. Check your connection and try again.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-white/10 bg-white/5 p-5">
      <h2 className="text-sm font-semibold capitalize text-white">{field}</h2>
      <div className="flex flex-wrap gap-2">
        {options.map((opt) => (
          <span
            key={opt}
            className="flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-white/80"
          >
            {opt}
            <button onClick={() => remove(opt)} className="text-white/30 hover:text-red-400 transition">
              <X className="h-3 w-3" />
            </button>
          </span>
        ))}
      </div>
      <div className="flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), add())}
          placeholder={`Add ${field}…`}
          className="flex-1 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-sm text-white placeholder-white/30 outline-none focus:border-white/30"
        />
        <button
          onClick={add}
          className="flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-sm text-white/70 hover:bg-white/10 transition"
        >
          <Plus className="h-4 w-4" /> Add
        </button>
      </div>
      <div className="flex items-center gap-3">
        <button
          onClick={save}
          disabled={saving}
          className="flex w-fit items-center gap-2 rounded-lg bg-white/10 px-4 py-1.5 text-sm font-medium text-white transition hover:bg-white/20 disabled:opacity-50"
        >
          {saving && <Loader2 className="h-4 w-4 animate-spin" />}
          {saving ? "Saving…" : saved ? "Saved ✓" : "Save"}
        </button>
        {error && <span className="text-xs text-red-400">{error}</span>}
      </div>
    </div>
  );
}

function DefaultCover() {
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getDefaultCover().then(setUrl).catch(() => {});
  }, []);

  async function save(next: () => Promise<string>) {
    setBusy(true);
    setError("");
    try {
      const value = await next();
      await setDefaultCover(value);
      setUrl(value);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mb-5 flex flex-col gap-3 rounded-xl border border-white/10 bg-white/5 p-5">
      <h2 className="text-sm font-semibold text-white">Default cover image</h2>
      <p className="text-xs text-white/40">Shown on any channel that has no cover of its own.</p>
      {url && <img src={url} alt="Default cover" className="h-24 w-40 rounded-lg object-cover ring-1 ring-white/10" />}
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex w-fit cursor-pointer items-center gap-2 rounded-lg bg-white/10 px-4 py-1.5 text-sm font-medium text-white transition hover:bg-white/20">
          {busy && <Loader2 className="h-4 w-4 animate-spin" />}
          {url ? "Replace image" : "Upload image"}
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="sr-only"
            disabled={busy}
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) save(async () => (await uploadImage(file)).url);
            }}
          />
        </label>
        {url && (
          <button onClick={() => save(async () => "")} disabled={busy} className="text-xs text-white/40 hover:text-red-400">
            Remove
          </button>
        )}
        {error && <span className="text-xs text-red-400">{error}</span>}
      </div>
    </div>
  );
}

export default function OptionsPage() {
  const [opts, setOpts] = useState<SubmissionOptions | null>(null);

  useEffect(() => {
    getOptions().then(setOpts);
  }, []);

  if (!opts) return <p className="text-sm text-white/40">Loading…</p>;

  return (
    <div>
      <h1 className="sr-only">Submission Options</h1>
      <DefaultCover />
      <div className="grid gap-5 sm:grid-cols-2">
        {FIELDS.map((f) => (
          <OptionList key={f} field={f} options={opts[f]} />
        ))}
      </div>
    </div>
  );
}
