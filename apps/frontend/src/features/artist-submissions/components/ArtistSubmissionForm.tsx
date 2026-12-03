"use client";

import { ChangeEvent, FormEvent, useEffect, useState } from "react";
import { CheckCircle2, Loader2, Music, Plus, Trash2, UploadCloud } from "lucide-react";
import { MultiSelectChips } from "@/presentation/components/MultiSelectChips";
import { GlassPanel } from "@/presentation/components/GlassPanel";
import { getSubmissionOptions } from "@/features/submissions/lib/submissionApi";
import type { SubmissionOptionsResponse } from "@/features/submissions/types/submission";
import {
  ApiError,
  submitArtistSongs,
  uploadSongAudio,
} from "@/features/artist-submissions/lib/artistSubmissionApi";
import type { ArtistSubmissionResponse } from "@/features/artist-submissions/types/artistSubmission";

const MAX_AUDIO_BYTES = 50 * 1024 * 1024;
const ACCEPTED_AUDIO_TYPES = ["audio/mpeg", "audio/mp3"];
const MAX_SONGS = 10;

interface SongRow {
  _id: string;
  fileName: string | null;
  audioUrl: string | null;
  uploading: boolean;
  uploadError: string;
  title: string;
  genre: string[];
  mood: string[];
  note: string;
}

function emptySong(): SongRow {
  return {
    _id: `song-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    fileName: null,
    audioUrl: null,
    uploading: false,
    uploadError: "",
    title: "",
    genre: [],
    mood: [],
    note: "",
  };
}

const emptyOptions: SubmissionOptionsResponse = { genre: [], mood: [], energy: [], theme: [] };

export function ArtistSubmissionForm() {
  const [options, setOptions] = useState<SubmissionOptionsResponse>(emptyOptions);
  const [artistName, setArtistName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [artistLinks, setArtistLinks] = useState([""]);
  const [songs, setSongs] = useState<SongRow[]>([emptySong()]);
  const [rightsAttestation, setRightsAttestation] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [success, setSuccess] = useState<ArtistSubmissionResponse | null>(null);

  useEffect(() => {
    let mounted = true;
    getSubmissionOptions()
      .then((loaded) => mounted && setOptions(loaded))
      .catch(() => {
        if (mounted) setSubmitError("Couldn't load genre options — please refresh the page.");
      });
    return () => {
      mounted = false;
    };
  }, []);

  function updateSong(id: string, patch: Partial<SongRow>) {
    setSongs((current) => current.map((s) => (s._id === id ? { ...s, ...patch } : s)));
  }

  async function handleFileChange(id: string, event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;

    if (!ACCEPTED_AUDIO_TYPES.includes(file.type)) {
      updateSong(id, { uploadError: "MP3 files only.", audioUrl: null, fileName: null });
      event.target.value = "";
      return;
    }
    if (file.size > MAX_AUDIO_BYTES) {
      updateSong(id, { uploadError: "File is over the 50 MB limit.", audioUrl: null, fileName: null });
      event.target.value = "";
      return;
    }

    updateSong(id, {
      uploading: true,
      uploadError: "",
      fileName: file.name,
      audioUrl: null,
      // Prefill title from the file name if the artist hasn't typed one.
      ...(songs.find((s) => s._id === id)?.title
        ? {}
        : { title: file.name.replace(/\.mp3$/i, "").replace(/[-_]/g, " ") }),
    });

    try {
      const { url } = await uploadSongAudio(file);
      updateSong(id, { audioUrl: url, uploading: false });
    } catch (error) {
      updateSong(id, {
        uploading: false,
        uploadError:
          error instanceof ApiError && error.status === 429
            ? "Too many uploads — please try again in an hour."
            : "Upload failed — please try again.",
        fileName: null,
      });
    }
  }

  const readySongs = songs.filter((s) => s.audioUrl && s.title.trim() && s.genre.length > 0);
  const canSubmit =
    artistName.trim().length > 0 &&
    contactEmail.trim().length > 3 &&
    songs.length > 0 &&
    readySongs.length === songs.length &&
    rightsAttestation &&
    !submitting &&
    !songs.some((s) => s.uploading);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    setSubmitting(true);
    setSubmitError("");
    try {
      const response = await submitArtistSongs({
        artist_name: artistName.trim(),
        contact_email: contactEmail.trim(),
        artist_links: artistLinks.map((l) => l.trim()).filter(Boolean),
        songs: songs.map((s) => ({
          audio_url: s.audioUrl!,
          title: s.title.trim(),
          genre: s.genre,
          mood: s.mood,
          note: s.note.trim() || null,
        })),
        rights_attestation: rightsAttestation,
      });
      setSuccess(response);
    } catch (error) {
      setSubmitError(
        error instanceof Error ? error.message : "Submission failed — please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (success) {
    return (
      <GlassPanel className="flex flex-col items-center gap-4 p-10 text-center">
        <CheckCircle2 className="h-12 w-12 text-emerald-400" />
        <h3 className="text-xl font-semibold text-white">Your music is in review</h3>
        <p className="max-w-md text-sm leading-relaxed text-white/60">{success.message}</p>
        <p className="text-xs text-white/35">
          Every track is reviewed by a human — submission doesn&apos;t guarantee placement.
        </p>
      </GlassPanel>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-8">
      {/* Artist info */}
      <GlassPanel className="flex flex-col gap-5 p-6 sm:p-8">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-white/40">
          About you
        </h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-white/50">Artist / act name *</span>
            <input
              value={artistName}
              onChange={(e) => setArtistName(e.target.value)}
              required
              placeholder="e.g. Henny Tha Bizness"
              className="rounded-lg border border-white/10 bg-white/5 px-3 py-2.5 text-sm text-white placeholder-white/25 outline-none focus:border-white/30"
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-white/50">Contact email *</span>
            <input
              type="email"
              value={contactEmail}
              onChange={(e) => setContactEmail(e.target.value)}
              required
              placeholder="you@label.com"
              className="rounded-lg border border-white/10 bg-white/5 px-3 py-2.5 text-sm text-white placeholder-white/25 outline-none focus:border-white/30"
            />
          </label>
        </div>

        <div className="flex flex-col gap-2">
          <span className="text-xs font-medium text-white/50">
            Artist links <span className="text-white/30">(Spotify, SoundCloud, Instagram — for attribution only)</span>
          </span>
          {artistLinks.map((link, i) => (
            <div key={i} className="flex gap-2">
              <input
                value={link}
                onChange={(e) =>
                  setArtistLinks((cur) => cur.map((l, idx) => (idx === i ? e.target.value : l)))
                }
                placeholder="https://…"
                className="flex-1 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white placeholder-white/25 outline-none focus:border-white/30"
              />
              {artistLinks.length > 1 && (
                <button
                  type="button"
                  onClick={() => setArtistLinks((cur) => cur.filter((_, idx) => idx !== i))}
                  aria-label="Remove link"
                  className="flex h-9 w-9 items-center justify-center rounded-lg text-white/30 transition hover:text-white/70"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </div>
          ))}
          {artistLinks.length < 5 && (
            <button
              type="button"
              onClick={() => setArtistLinks((cur) => [...cur, ""])}
              className="flex w-fit items-center gap-1.5 text-xs text-wave-400 transition hover:text-wave-300"
            >
              <Plus className="h-3.5 w-3.5" /> Add another link
            </button>
          )}
        </div>
      </GlassPanel>

      {/* Songs */}
      <div className="flex flex-col gap-4">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-white/40">
          Your song{songs.length > 1 ? "s" : ""} ({songs.length}/{MAX_SONGS})
        </h3>
        {songs.map((song, index) => (
          <GlassPanel key={song._id} className="flex flex-col gap-4 p-6">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-sm font-medium text-white/70">
                <Music className="h-4 w-4 text-wave-400" /> Song {index + 1}
              </span>
              {songs.length > 1 && (
                <button
                  type="button"
                  onClick={() => setSongs((cur) => cur.filter((s) => s._id !== song._id))}
                  aria-label={`Remove song ${index + 1}`}
                  className="flex h-8 w-8 items-center justify-center rounded-lg text-white/30 transition hover:text-red-300"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </div>

            {/* MP3 upload */}
            <label
              className={`flex cursor-pointer items-center justify-center gap-3 rounded-xl border border-dashed px-4 py-5 text-sm transition ${
                song.audioUrl
                  ? "border-emerald-400/40 bg-emerald-400/5 text-emerald-300"
                  : "border-white/15 bg-white/[0.03] text-white/50 hover:border-white/30"
              }`}
            >
              <input
                type="file"
                accept="audio/mpeg,.mp3"
                onChange={(e) => handleFileChange(song._id, e)}
                className="hidden"
              />
              {song.uploading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Uploading {song.fileName}…
                </>
              ) : song.audioUrl ? (
                <>
                  <CheckCircle2 className="h-4 w-4" /> {song.fileName} — uploaded
                </>
              ) : (
                <>
                  <UploadCloud className="h-4 w-4" /> Upload MP3 (max 50 MB)
                </>
              )}
            </label>
            {song.uploadError && (
              <p className="text-xs text-red-300">{song.uploadError}</p>
            )}

            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-white/50">Song title *</span>
              <input
                value={song.title}
                onChange={(e) => updateSong(song._id, { title: e.target.value })}
                placeholder="Exact release title"
                className="rounded-lg border border-white/10 bg-white/5 px-3 py-2.5 text-sm text-white placeholder-white/25 outline-none focus:border-white/30"
              />
            </label>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <MultiSelectChips
                label="Genre"
                required
                options={options.genre}
                selected={song.genre}
                onChange={(vals) => updateSong(song._id, { genre: vals })}
              />
              <MultiSelectChips
                label="Mood"
                options={options.mood}
                selected={song.mood}
                onChange={(vals) => updateSong(song._id, { mood: vals })}
              />
            </div>

            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-white/50">Note (optional)</span>
              <input
                value={song.note}
                onChange={(e) => updateSong(song._id, { note: e.target.value })}
                placeholder="Anything the music director should know"
                className="rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white placeholder-white/25 outline-none focus:border-white/30"
              />
            </label>
          </GlassPanel>
        ))}

        {songs.length < MAX_SONGS && (
          <button
            type="button"
            onClick={() => setSongs((cur) => [...cur, emptySong()])}
            className="flex items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3.5 text-sm font-medium text-white/60 transition hover:border-wave-500/40 hover:text-white"
          >
            <Plus className="h-4 w-4" /> Add another song
          </button>
        )}
      </div>

      {/* Rights + submit */}
      <GlassPanel className="flex flex-col gap-5 p-6 sm:p-8">
        <label className="flex items-start gap-3 text-sm text-white/70">
          <input
            type="checkbox"
            checked={rightsAttestation}
            onChange={(e) => setRightsAttestation(e.target.checked)}
            className="mt-0.5 accent-cyan-400"
          />
          <span>
            I own or control all rights to the submitted music — master and composition —
            and I grant WavePalace permission to stream it on channel rotations. *
          </span>
        </label>

        {submitError && <p className="text-sm text-red-300">{submitError}</p>}

        <button
          type="submit"
          disabled={!canSubmit}
          className="flex items-center justify-center gap-2 rounded-full bg-wave-500 px-8 py-3.5 text-sm font-semibold text-white transition hover:bg-wave-400 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
          {submitting
            ? "Submitting…"
            : `Submit ${songs.length > 1 ? `${songs.length} songs` : "song"} for review`}
        </button>
        <p className="text-center text-xs text-white/35">
          Songs are not automatically added — every submission is reviewed by a human.
        </p>
      </GlassPanel>
    </form>
  );
}
