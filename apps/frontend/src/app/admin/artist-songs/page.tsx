"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle, Loader2, Plus, XCircle } from "lucide-react";
import {
  addArtistSongToChannel,
  listAdminChannels,
  listArtistSubmissions,
  reviewArtistSubmission,
} from "@/features/admin/lib/adminApi";
import type { AdminChannel } from "@/features/admin/types/admin";
import type {
  AdminArtistSong,
  AdminArtistSubmission,
} from "@/features/artist-submissions/types/artistSubmission";

const TABS = ["pending", "approved", "rejected"] as const;
type Tab = (typeof TABS)[number];

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short", day: "numeric", year: "numeric",
  });
}

function SongRow({
  submission,
  song,
  index,
  channels,
  onUpdated,
}: {
  submission: AdminArtistSubmission;
  song: AdminArtistSong;
  index: number;
  channels: AdminChannel[];
  onUpdated: (s: AdminArtistSubmission) => void;
}) {
  const [channelSlug, setChannelSlug] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function add() {
    setBusy(true);
    setError("");
    try {
      onUpdated(await addArtistSongToChannel(submission.id, index, channelSlug));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to add song");
    } finally {
      setBusy(false);
    }
  }

  const placedTitle =
    channels.find((c) => c.slug === song.added_to_channel)?.title ?? song.added_to_channel;

  return (
    <li className="flex flex-col gap-2 rounded-lg border border-white/10 bg-black/30 p-4">
      <div>
        <p className="text-sm font-medium text-white">{song.title}</p>
        <p className="text-xs text-white/40">
          {[...song.genre, ...song.mood].join(" · ")}
        </p>
        {song.note && <p className="mt-1 text-xs text-white/60">“{song.note}”</p>}
      </div>
      <audio controls preload="none" src={song.audio_url} className="h-9 w-full" />

      {submission.status === "approved" && (
        <>
          <div className="flex flex-col gap-2 sm:flex-row">
            <select
              value={channelSlug}
              onChange={(e) => setChannelSlug(e.target.value)}
              aria-label={`Channel for ${song.title}`}
              className="flex-1 rounded-lg border border-white/10 bg-black px-3 py-2 text-sm text-white outline-none focus:border-white/30"
            >
              <option value="">Choose a channel…</option>
              {channels.map((c) => (
                <option key={c.slug} value={c.slug}>
                  {c.title}
                  {c.isPublished ? "" : " (unpublished)"}
                </option>
              ))}
            </select>
            <button
              onClick={add}
              disabled={!channelSlug || busy}
              className="flex items-center justify-center gap-2 rounded-lg bg-emerald-500/20 px-4 py-2 text-sm font-medium text-emerald-300 transition hover:bg-emerald-500/30 disabled:opacity-40"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              Add to playlist
            </button>
          </div>
          {song.added_to_channel && (
            <p className="text-xs text-emerald-300">
              Added to {placedTitle}. Re-mux that channel to update its VRChat video.
            </p>
          )}
          {error && <p className="text-xs text-red-300">{error}</p>}
        </>
      )}
    </li>
  );
}

function SubmissionCard({
  submission,
  channels,
  onReviewed,
  onUpdated,
}: {
  submission: AdminArtistSubmission;
  channels: AdminChannel[];
  onReviewed: (id: string) => void;
  onUpdated: (s: AdminArtistSubmission) => void;
}) {
  const [notes, setNotes] = useState(submission.reviewer_notes ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function review(status: "approved" | "rejected") {
    setBusy(true);
    setError("");
    try {
      await reviewArtistSubmission(submission.id, status, notes || undefined);
      onReviewed(submission.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update submission");
      setBusy(false);
    }
  }

  return (
    <article className="flex flex-col gap-4 rounded-xl border border-white/10 bg-white/5 p-4 sm:p-5">
      <header className="flex flex-col gap-1">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-base font-semibold text-white">{submission.artist_name}</h2>
          <span className="text-xs text-white/40">{formatDate(submission.submitted_at)}</span>
        </div>
        <a href={`mailto:${submission.contact_email}`} className="w-fit text-xs text-cyan-400 hover:underline">
          {submission.contact_email}
        </a>
        {submission.artist_links.map((link) => (
          <a
            key={link}
            href={link}
            target="_blank"
            rel="noopener noreferrer"
            className="truncate text-xs text-white/50 hover:underline"
          >
            {link}
          </a>
        ))}
        <p className="text-xs text-white/40">
          Rights attestation: {submission.rights_attestation ? "confirmed" : "missing"}
        </p>
      </header>

      <ul className="flex flex-col gap-3">
        {submission.songs.map((song, i) => (
          <SongRow
            key={song.audio_url + i}
            submission={submission}
            song={song}
            index={i}
            channels={channels}
            onUpdated={onUpdated}
          />
        ))}
      </ul>

      {submission.status === "pending" ? (
        <div className="flex flex-col gap-3">
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            rows={2}
            aria-label="Reviewer notes"
            placeholder="Internal reviewer notes (optional)"
            className="resize-none rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white placeholder-white/30 outline-none focus:border-white/30"
          />
          <div className="flex gap-3">
            <button
              onClick={() => review("approved")}
              disabled={busy}
              className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-emerald-500/20 px-4 py-2.5 text-sm font-medium text-emerald-300 transition hover:bg-emerald-500/30 disabled:opacity-50"
            >
              <CheckCircle className="h-4 w-4" /> Approve
            </button>
            <button
              onClick={() => review("rejected")}
              disabled={busy}
              className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-red-500/20 px-4 py-2.5 text-sm font-medium text-red-300 transition hover:bg-red-500/30 disabled:opacity-50"
            >
              <XCircle className="h-4 w-4" /> Reject
            </button>
          </div>
          {error && <p className="text-xs text-red-300">{error}</p>}
        </div>
      ) : (
        submission.reviewer_notes && (
          <p className="text-xs text-white/50">Notes: {submission.reviewer_notes}</p>
        )
      )}
    </article>
  );
}

export default function ArtistSongsPage() {
  const [tab, setTab] = useState<Tab>("pending");
  const [subs, setSubs] = useState<AdminArtistSubmission[]>([]);
  const [channels, setChannels] = useState<AdminChannel[]>([]);
  const [pendingCount, setPendingCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const load = useCallback(async (t: Tab) => {
    setLoading(true);
    setLoadError("");
    try {
      const data = await listArtistSubmissions(t);
      setSubs(data);
      const pending = t === "pending" ? data : await listArtistSubmissions("pending");
      setPendingCount(pending.length);
    } catch (e) {
      setSubs([]);
      setLoadError(e instanceof Error ? e.message : "Failed to load");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(tab);
  }, [tab, load]);

  useEffect(() => {
    listAdminChannels().then(setChannels).catch(() => {});
  }, []);

  function handleReviewed(id: string) {
    setSubs((prev) => prev.filter((s) => s.id !== id));
    setPendingCount((c) => Math.max(0, c - 1));
  }

  function handleUpdated(updated: AdminArtistSubmission) {
    setSubs((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
  }

  return (
    <div className="max-w-3xl">
      <h1 className="mb-6 text-xl font-semibold text-white">Artist songs</h1>

      <div className="mb-6 flex gap-1 border-b border-white/10">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm font-medium capitalize transition ${
              tab === t ? "border-b-2 border-white text-white" : "text-white/40 hover:text-white/70"
            }`}
          >
            {t}
            {t === "pending" && pendingCount > 0 && (
              <span className="ml-1.5 rounded-full bg-amber-400/20 px-1.5 py-0.5 text-xs text-amber-300">
                {pendingCount}
              </span>
            )}
          </button>
        ))}
      </div>

      {loading ? (
        <p className="text-sm text-white/40">Loading…</p>
      ) : loadError ? (
        <p className="text-sm text-red-300">{loadError}</p>
      ) : subs.length === 0 ? (
        <p className="text-sm text-white/40">No {tab} submissions.</p>
      ) : (
        <div className="flex flex-col gap-4">
          {subs.map((s) => (
            <SubmissionCard
              key={s.id}
              submission={s}
              channels={channels}
              onReviewed={handleReviewed}
              onUpdated={handleUpdated}
            />
          ))}
        </div>
      )}
    </div>
  );
}
