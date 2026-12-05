"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ChannelLinks } from "@/presentation/components/ChannelLinks";
import { Loader2 } from "lucide-react";
import { GlassPanel } from "@/presentation/components/GlassPanel";
import { CoverPicker } from "@/features/admin/components/CoverPicker";
import { HostImagePicker } from "@/features/admin/components/HostImagePicker";
import { hostApi, TAG_FIELDS, type HostChannel, type HostView, type TagField } from "@/features/host/hostApi";

const INPUT =
  "w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white outline-none focus:border-white/30";

export default function HostChannelPage() {
  const { slug } = useParams<{ slug: string }>();
  const api = useMemo(() => hostApi(slug), [slug]);
  const [view, setView] = useState<HostView | null>(null);
  const [form, setForm] = useState<HostChannel | null>(null);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .load()
      .then((v) => {
        setView(v);
        setForm(v.channel);
      })
      .catch((e: Error) => setError(e.message));
  }, [api]);

  const coverCalls = useMemo(
    () => ({ upload: api.uploadImage, frame: api.frame, fallback: async () => view?.defaultCover ?? "" }),
    [api, view?.defaultCover],
  );

  if (!view || !form) {
    return (
      <p className="mx-auto max-w-2xl px-4 py-16 text-sm text-white/60">{error || "Loading…"}</p>
    );
  }

  function set<K extends keyof HostChannel>(key: K, value: HostChannel[K]) {
    setForm((prev) => (prev ? { ...prev, [key]: value } : prev));
    setMessage("");
  }

  function toggle(field: TagField, value: string) {
    const current = form![field] ?? [];
    set(field, current.includes(value) ? current.filter((v) => v !== value) : [...current, value]);
  }

  async function run(label: string, task: () => Promise<void>) {
    setBusy(label);
    setError("");
    try {
      await task();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  const save = () =>
    run("save", async () => {
      const f = form!;
      const next = await api.save({
        title: f.title,
        description: f.description,
        genre: f.genre ?? [],
        mood: f.mood ?? [],
        energy: f.energy ?? [],
        theme: f.theme ?? [],
        coverImageUrl: f.coverImageUrl ?? "",
        visualLoopUrl: f.visualLoopUrl ?? "",
        hostImageUrl: f.hostImageUrl ?? "",
        hostImageStyle: f.hostImageStyle ?? undefined,
      });
      setView(next);
      setForm(next.channel);
      setMessage(
        next.channel.muxOutdated
          ? "Saved. The website is up to date; ask an admin to update the VR video."
          : "Saved.",
      );
    });

  const locked = !view.channel.canEdit;

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 px-4 py-10">
      <div>
        <Link href="/home" className="text-xs text-white/40 hover:text-white/70">← Home</Link>
        <h1 className="mt-1 text-xl font-semibold text-white">{view.channel.title}</h1>
        <p className="text-xs text-white/40">
          {view.channel.isPublished ? "Published" : "Not published yet"}
          {view.channel.isPublished && (
            <>
              {" · "}
              <Link href={`/channels/${slug}`} className="underline">View page</Link>
            </>
          )}
        </p>
        <div className="mt-2">
          <ChannelLinks slug={slug} published={view.channel.isPublished} vrchat={view.channel.streamLink} />
        </div>
      </div>

      {locked && (
        <p className="text-sm text-amber-300">Changes to this channel need an admin. Ask them to make it.</p>
      )}

      <fieldset disabled={locked} className="flex flex-col gap-6">
        <GlassPanel className="flex flex-col gap-4 p-5">
          <label className="flex flex-col gap-1.5 text-xs text-white/50">
            Title
            <input className={INPUT} value={form.title} maxLength={120} onChange={(e) => set("title", e.target.value)} />
          </label>
          <label className="flex flex-col gap-1.5 text-xs text-white/50">
            Description
            <textarea className={INPUT} rows={3} maxLength={2000} value={form.description ?? ""} onChange={(e) => set("description", e.target.value)} />
          </label>
          {TAG_FIELDS.map((field) => (
            <div key={field} className="flex flex-col gap-1.5">
              <span className="text-xs capitalize text-white/50">{field}</span>
              <div className="flex flex-wrap gap-2">
                {view.options[field].map((option) => {
                  const on = (form[field] ?? []).includes(option);
                  return (
                    <button
                      key={option}
                      type="button"
                      aria-pressed={on}
                      onClick={() => toggle(field, option)}
                      className={`rounded-full border px-3 py-1 text-xs transition ${
                        on ? "border-wave-400 bg-wave-500/20 text-white" : "border-white/10 text-white/60 hover:bg-white/5"
                      }`}
                    >
                      {option}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </GlassPanel>

        <GlassPanel className="p-5">
          <HostImagePicker
            value={form.hostImageUrl ?? ""}
            style={form.hostImageStyle ?? "waist"}
            upload={api.uploadHostImage}
            onChange={(url) => set("hostImageUrl", url)}
            onStyle={(style) => set("hostImageStyle", style)}
          />
        </GlassPanel>

        <GlassPanel className="flex flex-col gap-3 p-5">
          <h2 className="text-sm font-semibold text-white">Video loop</h2>
          {form.visualLoopUrl && (
            <video src={form.visualLoopUrl} muted loop autoPlay playsInline className="w-full max-w-sm rounded-lg" />
          )}
          <div className="flex items-center gap-3">
            <label className="w-fit cursor-pointer rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/70 hover:bg-white/10">
              {busy === "video" ? "Uploading…" : form.visualLoopUrl ? "Replace video (MP4)" : "Upload video (MP4)"}
              <input
                type="file"
                accept="video/mp4"
                className="sr-only"
                disabled={!!busy}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (f) run("video", async () => set("visualLoopUrl", (await api.uploadVideo(f)).url));
                }}
              />
            </label>
            {form.visualLoopUrl && (
              <button type="button" onClick={() => set("visualLoopUrl", "")} className="text-xs text-white/40 hover:text-red-400">
                Remove
              </button>
            )}
          </div>
          <p className="text-xs text-white/40">Up to 100 MB.</p>
        </GlassPanel>

        <GlassPanel className="flex flex-col gap-3 p-5">
          <h2 className="text-sm font-semibold text-white">Cover image</h2>
          <CoverPicker
            value={form.coverImageUrl ?? ""}
            videoUrl={form.visualLoopUrl ?? ""}
            onChange={(url) => set("coverImageUrl", url)}
            calls={coverCalls}
          />
        </GlassPanel>

        <button
          type="button"
          onClick={save}
          disabled={!!busy}
          className="flex w-fit items-center gap-2 rounded-lg bg-white/10 px-5 py-2.5 text-sm font-medium text-white hover:bg-white/20 disabled:opacity-50"
        >
          {busy === "save" && <Loader2 className="h-4 w-4 animate-spin" />}
          Save
        </button>
      </fieldset>

      {message && <p className="text-sm text-emerald-400">{message}</p>}
      {error && <p className="text-sm text-red-400">{error}</p>}
    </div>
  );
}
