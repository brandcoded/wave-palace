import type { MetricsReport } from "@/features/admin/types/metrics";
import type { AdminArtistSubmission } from "@/features/artist-submissions/types/artistSubmission";
import type { AdminChannel, AdminSubmission, AdminTakedown, AdminUser, AnalyticsSummary, CurrentUser, Sponsor, SubmissionOptions, URLCheckResult, UserRole } from "@/features/admin/types/admin";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  return res;
}

// ------------------------------------------------------------------
// Auth
// ------------------------------------------------------------------

export async function login(secret: string): Promise<{ ok: boolean }> {
  const res = await apiFetch("/api/admin/login", {
    method: "POST",
    body: JSON.stringify({ secret }),
  });
  if (!res.ok) throw new Error("Incorrect secret");
  return res.json();
}

export async function logout(): Promise<void> {
  await apiFetch("/api/auth/logout", { method: "POST" });
}

export async function checkSession(): Promise<CurrentUser> {
  const res = await apiFetch("/api/auth/me");
  if (!res.ok) throw new Error("Not authenticated");
  return res.json();
}

export async function requestEmailLink(email: string): Promise<void> {
  const res = await apiFetch("/api/auth/email/request", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
  if (!res.ok) throw new Error("Failed to send magic link");
}

export function discordLoginUrl(): string {
  return `${API_BASE}/api/auth/discord/initiate?intent=login`;
}

// ------------------------------------------------------------------
// User management (admin-only)
// ------------------------------------------------------------------

export async function listUsers(): Promise<AdminUser[]> {
  const res = await apiFetch("/api/admin/users");
  if (!res.ok) throw new Error("Failed to list users");
  return res.json();
}

export async function updateUserRoles(id: string, roles: UserRole[]): Promise<AdminUser> {
  const res = await apiFetch(`/api/admin/users/${id}/roles`, {
    method: "PATCH",
    body: JSON.stringify({ roles }),
  });
  if (!res.ok) throw new Error("Failed to update roles");
  return res.json();
}

export async function updateUserActive(id: string, is_active: boolean): Promise<AdminUser> {
  const res = await apiFetch(`/api/admin/users/${id}/active`, {
    method: "PATCH",
    body: JSON.stringify({ is_active }),
  });
  if (!res.ok) throw new Error("Failed to update user");
  return res.json();
}

// ------------------------------------------------------------------
// Submissions
// ------------------------------------------------------------------

export async function listSubmissions(status = "pending"): Promise<AdminSubmission[]> {
  const res = await apiFetch(`/api/admin/submissions?status=${status}`);
  if (!res.ok) throw new Error("Failed to load submissions");
  return res.json();
}

export async function reviewSubmission(
  id: string,
  status: string,
  reviewer_notes?: string
): Promise<AdminSubmission> {
  const res = await apiFetch(`/api/admin/submissions/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ status, reviewer_notes: reviewer_notes ?? null }),
  });
  if (!res.ok) throw new Error("Failed to update submission");
  return res.json();
}

// ------------------------------------------------------------------
// Artist song submissions
// ------------------------------------------------------------------

export async function listArtistSubmissions(status = "pending"): Promise<AdminArtistSubmission[]> {
  const res = await apiFetch(`/api/admin/artist-submissions?status=${status}`);
  if (!res.ok) throw new Error("Failed to load artist submissions");
  return res.json();
}

export async function reviewArtistSubmission(
  id: string,
  status: "approved" | "rejected",
  reviewer_notes?: string
): Promise<AdminArtistSubmission> {
  const res = await apiFetch(`/api/admin/artist-submissions/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ status, reviewer_notes: reviewer_notes ?? null }),
  });
  if (!res.ok) throw new Error("Failed to update submission");
  return res.json();
}

export async function addArtistSongToChannel(
  id: string,
  songIndex: number,
  channelSlug: string
): Promise<AdminArtistSubmission> {
  const res = await apiFetch(
    `/api/admin/artist-submissions/${id}/songs/${songIndex}/add-to-channel`,
    { method: "POST", body: JSON.stringify({ channel_slug: channelSlug }) }
  );
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? "Failed to add song");
  }
  return res.json();
}

// ------------------------------------------------------------------
// Channels
// ------------------------------------------------------------------

export async function listAdminChannels(): Promise<AdminChannel[]> {
  const res = await apiFetch("/api/admin/channels");
  if (!res.ok) throw new Error("Failed to load channels");
  return res.json();
}

export async function createChannel(data: Partial<AdminChannel>): Promise<AdminChannel> {
  const res = await apiFetch("/api/admin/channels", {
    method: "POST",
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to create channel");
  return res.json();
}

export async function updateChannel(
  slug: string,
  data: Partial<AdminChannel>
): Promise<AdminChannel> {
  const res = await apiFetch(`/api/admin/channels/${slug}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const detail = (err as { detail?: unknown }).detail;
    throw new Error(typeof detail === "string" ? detail : "Failed to update channel");
  }
  return res.json();
}

export async function deleteChannel(slug: string): Promise<void> {
  const res = await apiFetch(`/api/admin/channels/${slug}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete channel");
}

export type MuxQueue = { building: string[]; waiting: string[] };

export async function getMuxQueue(): Promise<MuxQueue> {
  const res = await apiFetch(`/api/mux/queue`);
  if (!res.ok) throw new Error("Failed to read the video queue");
  return res.json();
}

/** When the running or queued update for a channel started (ms), or null if there is none. */
export async function runningMuxStart(slug: string): Promise<number | null> {
  const res = await apiFetch(`/api/channels/${slug}/mux/status`);
  if (!res.ok) return null;
  const data = await res.json();
  return data.state === "running" || data.state === "queued" ? data.started_at * 1000 : null;
}

export type OnMuxProgress = (queued: boolean, startedAt: number) => void;

/** Wait for the channel's running video update to finish. */
export async function followMux(
  slug: string,
  onProgress?: OnMuxProgress,
): Promise<{ slug: string; vrchatPlaybackUrl: string }> {
  let misses = 0;
  // A mix of a few hours can take hours; the server stops FFmpeg after two.
  for (let attempt = 0; attempt < 2000; attempt++) {
    await new Promise((r) => setTimeout(r, 5000));
    const st = await apiFetch(`/api/channels/${slug}/mux/status`).catch(() => null);
    if (st?.status === 404) throw new Error("The server restarted and the update stopped. Please try again.");
    if (!st?.ok) {
      if (++misses < 12) continue; // ride out a busy minute
      throw new Error("Can't reach the server. The update may still be running; reload to check.");
    }
    misses = 0;
    const data = await st.json();
    if (data.state === "running" || data.state === "queued") {
      onProgress?.(data.state === "queued", data.started_at * 1000);
    }
    if (data.state === "done") return { slug, vrchatPlaybackUrl: data.url };
    if (data.state === "error") throw new Error(data.error ?? "Update failed");
  }
  throw new Error("Still working. Reload this page to check again.");
}

export async function muxChannel(
  slug: string,
  onProgress?: OnMuxProgress,
): Promise<{ slug: string; vrchatPlaybackUrl: string }> {
  const res = await apiFetch(`/api/channels/${slug}/mux`, { method: "POST" });

  // 200 = old sync backend (transitional compat during Render deploy window)
  if (res.status === 200) return res.json();
  // 409: an update is already running, so follow that one.
  if (res.status !== 202 && res.status !== 409) {
    throw new Error(`The update couldn't start (HTTP ${res.status}).`);
  }
  return followMux(slug, onProgress);
}

export async function updateChannelSponsor(
  slug: string,
  sponsor: Sponsor | null
): Promise<AdminChannel> {
  const res = await apiFetch(`/api/admin/channels/${slug}/sponsor`, {
    method: "PATCH",
    body: JSON.stringify(sponsor),
  });
  if (!res.ok) throw new Error("Failed to update sponsor");
  return res.json();
}

export async function validateChannelUrls(slug: string): Promise<URLCheckResult[]> {
  const res = await apiFetch(`/api/admin/channels/${slug}/validate-urls`, { method: "POST" });
  if (!res.ok) throw new Error("Validation failed");
  return res.json();
}

// ------------------------------------------------------------------
// Uploads
// ------------------------------------------------------------------

async function uploadFile(endpoint: string, file: File): Promise<{ url: string }> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}${endpoint}`, {
    method: "POST",
    credentials: "include",
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? "Upload failed");
  }
  return res.json();
}

export const uploadImage = (file: File) => uploadFile("/api/admin/upload/image", file);
export const uploadHostImage = (file: File) => uploadFile("/api/admin/upload/host-image", file);
export const uploadVideo = (file: File) => uploadFile("/api/admin/upload/video", file);
export const uploadAudio = (file: File) => uploadFile("/api/admin/upload/audio", file);

// ------------------------------------------------------------------
// Submission options
// ------------------------------------------------------------------

export async function getOptions(): Promise<SubmissionOptions> {
  const res = await apiFetch("/api/admin/options");
  if (!res.ok) throw new Error("Failed to load options");
  return res.json();
}

export async function updateOptions(field: string, options: string[]): Promise<void> {
  const res = await apiFetch(`/api/admin/options/${field}`, {
    method: "PATCH",
    body: JSON.stringify({ options }),
  });
  if (!res.ok) throw new Error("Failed to update options");
}

// ------------------------------------------------------------------
// Streaming toggle
// ------------------------------------------------------------------

export async function bulkSetStreaming(streamingActive: boolean): Promise<{ updated: number; streamingActive: boolean }> {
  const res = await apiFetch("/api/admin/channels/streaming/bulk", {
    method: "POST",
    body: JSON.stringify({ streamingActive }),
  });
  if (!res.ok) throw new Error("Bulk streaming toggle failed");
  return res.json();
}

// ------------------------------------------------------------------
// Follow codes (Slice 9)
// ------------------------------------------------------------------

export interface AdminCode {
  code: string;
  channel_slug: string;
  entity_type: string;
  entity_id: string;
  created_at: string;
  expires_at?: string | null;
  active: boolean;
}

export async function createCode(channelSlug: string, entityId: string): Promise<AdminCode> {
  const res = await apiFetch("/api/admin/codes", {
    method: "POST",
    body: JSON.stringify({ channel_slug: channelSlug, entity_type: "channel", entity_id: entityId }),
  });
  if (!res.ok) throw new Error("Failed to create code");
  return res.json();
}

export async function listCodes(): Promise<AdminCode[]> {
  const res = await apiFetch("/api/admin/codes");
  if (!res.ok) throw new Error("Failed to list codes");
  return res.json();
}

export async function deactivateCode(code: string): Promise<void> {
  await apiFetch(`/api/admin/codes/${code}`, { method: "DELETE" });
}

// ------------------------------------------------------------------
// Takedowns
// ------------------------------------------------------------------

export async function listTakedowns(): Promise<AdminTakedown[]> {
  const res = await apiFetch("/api/takedowns");
  if (!res.ok) throw new Error("Failed to list takedowns");
  return res.json();
}

export async function getTakedown(id: string): Promise<AdminTakedown> {
  const res = await apiFetch(`/api/takedowns/${id}`);
  if (!res.ok) throw new Error("Failed to fetch takedown");
  return res.json();
}

export async function updateTakedownStatus(
  id: string,
  status: AdminTakedown["status"],
  notes?: string,
): Promise<AdminTakedown> {
  const res = await apiFetch(`/api/takedowns/${id}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status, notes: notes ?? null }),
  });
  if (!res.ok) throw new Error("Failed to update status");
  return res.json();
}

// ------------------------------------------------------------------
// Analytics
// ------------------------------------------------------------------

export async function getAnalytics(): Promise<AnalyticsSummary> {
  const res = await apiFetch("/api/admin/analytics");
  if (!res.ok) throw new Error("Failed to load analytics");
  return res.json();
}

// ------------------------------------------------------------------
// Play metrics + usage log (Slice 8)
// ------------------------------------------------------------------

export async function getMetricsReport(start: string, end: string): Promise<MetricsReport> {
  const res = await apiFetch(`/api/metrics/summary?start=${start}&end=${end}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const detail = (err as { detail?: unknown }).detail;
    throw new Error(typeof detail === "string" ? detail : "Failed to load report");
  }
  return res.json();
}

export async function downloadUsageLog(start: string, end: string): Promise<Blob> {
  const res = await apiFetch(`/api/usage-logs/export.csv?start=${start}&end=${end}`);
  if (!res.ok) throw new Error("Failed to export usage log");
  return res.blob();
}

// ------------------------------------------------------------------
// Host ownership + invites (Slice 11)
// ------------------------------------------------------------------

export interface ChannelOwner {
  id: string;
  display_name: string;
  email?: string | null;
  avatar_url?: string | null;
  roles: UserRole[];
}

export interface ChannelInvite {
  invite_url: string;
  expires_at: string;
  channel_slug: string;
}

export async function listChannelOwners(slug: string): Promise<ChannelOwner[]> {
  const res = await apiFetch(`/api/admin/channels/${slug}/owners`);
  if (!res.ok) throw new Error("Failed to load channel owners");
  return res.json();
}

export async function generateChannelInvite(slug: string): Promise<ChannelInvite> {
  const res = await apiFetch(`/api/admin/channels/${slug}/invites`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to generate invite link");
  return res.json();
}

export async function removeChannelOwner(
  slug: string,
  ownerIds: string[],
): Promise<AdminChannel> {
  return updateChannel(slug, { owner_ids: ownerIds });
}

export async function moveChannelOwner(
  fromSlug: string,
  userId: string,
  toSlug: string,
): Promise<void> {
  const res = await apiFetch(`/api/admin/channels/${fromSlug}/owners/${userId}/move`, {
    method: "POST",
    body: JSON.stringify({ to_slug: toSlug }),
  });
  if (!res.ok) throw new Error("Failed to move owner");
}

export async function acceptHostInvite(
  token: string,
): Promise<{ channel_slug: string; channel_title: string; message: string }> {
  const res = await apiFetch("/api/host/invite/accept", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? "Failed to accept invite");
  }
  return res.json();
}

export interface VRChatPlays {
  channel_slug: string;
  channel_title: string;
  opens: number;
  connections: number;
}

export async function getVRChatPlays(start: string, end: string): Promise<VRChatPlays[]> {
  const res = await apiFetch(`/api/metrics/vrchat?start=${start}&end=${end}`);
  if (!res.ok) throw new Error("Failed to load VRChat plays");
  return res.json();
}

export interface StreamPlayers {
  channel_slug: string;
  players_now: number;
  peak_players: number;
  listening_hours: number;
  seats_taken: number;
  capacity: number;
}

export async function getStreamPlayers(start: string, end: string): Promise<StreamPlayers[]> {
  const res = await apiFetch(`/api/metrics/stream?start=${start}&end=${end}`);
  if (!res.ok) throw new Error("Failed to load stream players");
  return res.json();
}

export interface CalendarStatus {
  state: "not_configured" | "not_checked" | "connected" | "needs_two_factor" | "sign_in_failed" | "unavailable";
  found: number;
}

export async function getCalendarStatus(slug: string): Promise<CalendarStatus> {
  const res = await apiFetch(`/api/admin/channels/${slug}/calendar`);
  if (!res.ok) throw new Error("Failed to check calendars");
  return res.json();
}

export async function getDefaultCover(): Promise<string> {
  const res = await apiFetch("/api/admin/options/default-cover");
  if (!res.ok) throw new Error("Failed to load the default cover");
  return (await res.json()).url;
}

export async function setDefaultCover(url: string): Promise<void> {
  const res = await apiFetch("/api/admin/options/default-cover", {
    method: "PUT",
    body: JSON.stringify({ url }),
  });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? "Failed to save");
}

export async function coverFromVideo(videoUrl: string, seconds: number): Promise<{ url: string }> {
  const res = await apiFetch("/api/admin/upload/video-frame", {
    method: "POST",
    body: JSON.stringify({ videoUrl, seconds }),
  });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? "Could not use that frame");
  return res.json();
}

// ------------------------------------------------------------------
// VR video builds
// ------------------------------------------------------------------

export interface VideoBuildSettings {
  enabled: boolean;
  pausedUntil: string; // YYYY-MM-DD, "" when not paused
  times: string[]; // HH:MM, Eastern
  includeEdits: boolean;
}

export interface VideoBuilds extends VideoBuildSettings {
  nextRunAt: string | null;
  lastRunAt: string | null;
  lastBuilt: string[];
}

export async function getVideoBuilds(): Promise<VideoBuilds> {
  const res = await apiFetch("/api/admin/video-builds");
  if (!res.ok) throw new Error("Failed to load video build settings");
  return res.json();
}

export async function saveVideoBuilds(settings: VideoBuildSettings): Promise<VideoBuilds> {
  const res = await apiFetch("/api/admin/video-builds", { method: "PUT", body: JSON.stringify(settings) });
  if (!res.ok) throw new Error("Failed to save");
  return res.json();
}
