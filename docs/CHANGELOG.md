# Changelog — WavePalace

All notable changes to this project are documented here.

## VR video layout and host image

- Title, host, now playing and genre are now the heading at the top; upcoming events moved to the bottom strip.
- Hosts and admins can upload a see-through host image or group logo, shown on the right behind the text.
- VR video text uses the Figtree font; smaller title, larger "Hosted by". The host image sits over the top panel and under the bottom strip.
- Channel editor: a genre, mood, energy or theme that was renamed or removed from the options can now be unticked.
- The host picture on full-bleed VR videos now sits in front of both dark panels (top and bottom) and behind all the text.
- Channel editor → VRChat tab → Other events: type in events for any platform (Altspace, Somnium Space, Resonite, other). They join the group events on the channel page and VR video. Video cards are headed "VR EVENT · <platform>".
- New admin page Settings → Video builds: turn automatic rebuilds on or off, pause until a date, set up to 4 Eastern build times, and optionally include saved edits. Defaults: 12 PM and 6 PM, paused until January 1, 2027.
- Event cards on VR videos are headed "VRCHAT EVENT" (no "Upcoming").
- Automatic VR video rebuilds are paused until January 1, 2027 (Render bandwidth); the build buttons still work.
- VR videos check the group calendar once a day instead of hourly, and a reworded event title alone no longer rebuilds them (saves server bandwidth).
- Upcoming events on VR videos fade in and out again (12 s every 45 s, one after another) instead of staying on screen.

## Queued label and both copy links

- A video waiting its turn shows Queued; the one building shows In progress (channel list and editor).
- Copy buttons for both the web link and the VRChat link.
- Event text on VR videos sits a little lower, clear of the logo.

## Directory filters, copy stream link, overlay gap

- Home page filters now use the lists managed in Admin → Settings → Options.
- Copy link buttons on the admin channel list, channel editor and host page.
- The dark band on VR videos now meets the rule line (applies after Update VR Video).

## Fix: server restart during video updates

- Two long videos building together filled the 2 GB temporary disk and restarted the server. Builds now run one at a time; others wait their turn.
- A download that stalls for 2 minutes now fails instead of holding up later builds.

## [Unreleased]

- Safari/iOS: the endless link no longer freezes after about a minute (each piece keeps one address).
- Endless links are now `play.wavepalace.live/<channel>.m3u8`; old links keep working.
- Emoji in channel title and host name show on VR videos.
- Hosts can edit their own channel (title, description, tags, cover, video loop) from "Your channels".
- Cover images: upload one or pick a frame from the video loop on the channel page; a site-wide default under Settings → Options covers channels without one. The New Channel form no longer asks for a cover.

### Changed
- Long videos are capped in size (and use 128k audio over an hour) so they fit the server's 2 GB temporary disk
- Admin shows a VR video update as in progress (activity bar and time), also after a reload; pressing the button again follows the running update instead of showing "HTTP 409"
- Every channel gets an endless `.m3u8` link once its video is rebuilt (was Late Night House only); until then the MP4 link stays
- VRChat videos join the audio in a separate step and use fewer threads, to need less memory on long mixes

## [0.29.1] — Channel list outage and publishing rules

### Fixed
- A channel with a blank cover image no longer breaks the public channel pages; a channel with other bad data is left out of the list
- Commas and similar characters in channel text no longer break the VRChat video

### Changed
- New Channel has no Audio URL field and creates a draft; the first track fills `audioUrl`
- Publishing needs a cover image and a song (`POST`/`PATCH /api/admin/channels` return 422 otherwise)

## [0.29.0] — Endless link players, 10-second pieces

### Added
- The Worker reports audio served; the website's "listening now" includes endless-link players, and Admin → Reports shows playing now, peak and listening hours
- `POST /api/vrchat/stream-stats` (Worker only) and `GET /api/metrics/stream` (admin); needs `STATS_KEY` on both the Worker and the API

- Player limit on the endless link (`MAX_SEATS`, 100) with a "This listening room is full" card; "42 of 100" on the channel page and in Admin → Reports

- The WavePalace logo replaces the text wordmark on VRChat videos
- VRChat video event card: full title (two lines), group name, and a heading naming the platform ("UPCOMING VRCHAT EVENT"; a calendar source may set `platform`)
- Fixed: seat count stayed at 0

### Changed
- Pieces are 10 s (was 6 s), signed addresses last 130 s
- The Worker remembers the stream's files for 5 s and keeps playing if saving its position fails

## [0.28.0] — Endless link test (Late Night House)

### Added
- `wavepalace.live/late-night-house.m3u8` plays the clock-based endless stream (`infra/hls-test`) and counts the play
- `GET /api/vrchat/play/{slug}.m3u8`
- Endless link is live-only: private `wavepalace-live` bucket (`R2_LIVE_BUCKET_NAME`), 4-piece window, 60 s signed piece addresses, per-address rate limit, no CORS
- Each rebuild of that channel is encoded with a cut point every 6 s (capped at 2.5 Mbps video) and sliced without re-encoding; the endless link updates itself and old pieces are removed (the previous set is kept)

## [0.27.1] — Rotating events and clearer follow wording

### Changed
- Up to 4 timed events take turns on VRChat videos: one every 45 seconds, on screen for 12 with a fade in and out
- Follow line reads "Follow this channel · wavepalace.live/followme · code LNCOME"
- Each event appears as a two-line card headed "UPCOMING EVENT", both lines left-aligned
- Rebuild logs say which next-event line was used; `/api/mux/status` reports build `next-event-v2`

## [0.27.0] — Next group event on VRChat videos

### Added
- VRChat videos show "Next: <event> · Sat, Dec 5 · 10:00 PM ET" from the channel's group calendars; events of 12 hours or longer are skipped
- The API checks hourly and rebuilds a published video only when that line changes (one rebuild at a time; no rebuild if the calendars can't be read). Needs an always-on server
- A VRChat outage no longer clears the cached events

## [0.26.0] — Branded frame on VRChat videos

### Added
- Rebuilt VRChat videos get a thin violet/cyan edge glow and accent line; full-bleed videos also get a "Wave Palace" wordmark (split-screen already has one). Applies the next time a video is rebuilt
- All burned-in text and the wordmark sit inside a title-safe area (64px sides, 36px top and bottom); long names shrink or are trimmed with an ellipsis

## [0.25.0] — Live and upcoming events

### Added
- Channel pages list live and upcoming events from the channel's group calendars; sponsored calendars are labelled
- `GET /api/channels/{slug}/events`, `GET /api/admin/channels/{slug}/calendar`
- Uses `VRCHAT_USERNAME`, `VRCHAT_PASSWORD`, optional `VRCHAT_TOTP_SECRET`; cached 15 minutes

## [0.24.0] — VRChat play counting

### Added
- `GET /api/vrchat/play/{slug}.mp4` counts the request and redirects to the channel video; `GET /api/metrics/vrchat` and a table in Listening reports
- `VRCHAT_PLAY_COUNT_BASE_URL`: when set, public VRChat links use the counting link (off by default)

### Removed
- VRChat world-link headcounts and the VRChat sign-in (`VRCHAT_USERNAME`, `VRCHAT_PASSWORD`, `VRCHAT_TOTP_SECRET` are unused)

## [0.23.0] — VRChat headcounts and group calendar list

### Added
- Channels can list up to 5 VRChat worlds (admin channel editor, VRChat tab); the channel page shows "in N worlds" for those with people in them
- Staff see per-world headcounts and the VRChat sign-in state in the editor
- Channels can list group calendars in cycling order, with a name and sponsored flag (admin only; events not displayed yet)
- `GET /api/admin/channels/{slug}/vrchat`; `PATCH` accepts `calendarSources`
- Server settings: `VRCHAT_USERNAME`, `VRCHAT_PASSWORD`, optional `VRCHAT_TOTP_SECRET`

### Notes
- Uses VRChat's unofficial API; results cached 5 minutes, failed sign-in not retried for 1 hour
- World headcounts are not added to web listener counts

## [0.22.0] — Simpler admin, automatic VRChat rebuilds

### Changed
- Admin menu is five areas (Review, Channels, Follow codes, Insights, Settings); related pages are tabs. URLs are unchanged
- Channel editor is split into Content, Look & sponsor, VRChat and Hosts & access tabs, with Save pinned at the top
- Publishing a channel with an outdated VRChat video, or changing the sponsor on a live one, rebuilds the video automatically
- Saving a channel only marks its video outdated when something shown in the video actually changed
- Public header drops the duplicate "Browse channels" button and fits phone screens; music directors now see the Admin link
- Home page "How it works" goes to `/listeners` instead of repeating "Browse channels"

### Added
- Site-wide "page not found" and "something went wrong" screens

### Fixed
- New-track alerts include the channel's normal VRChat link when no fallback link is set

### Security
- `POST /api/channels/{slug}/mux` and `POST /api/mux/all` require a staff sign-in

## [0.21.1] — Wording and fixes

### Changed
- Radio-style wording ("station", "dial", "on air", "tune in") now matches "music player" in landing copy, emails, error messages and the brand brief; the Reports card reads "Listening hours" (API field names unchanged)
- Admin channel editor: "Live stream URL for VRChat" is now "VRChat fallback link", with a description of what it does

### Security
- `GET /api/me/recommendations` returns the public channel shape, so owner IDs and other admin-only fields are no longer sent

## [0.21.0] — Slice 8: Play Metrics + Artist Reporting

### Added
- Anonymous play events from the web player (`play_started`, `play_30s`, `heartbeat_15s`, `play_stopped`); no account or IP stored
- `POST /api/events`, admin report endpoints, daily rollup endpoint and usage-log CSV export
- `/admin/reports` page; optional ISRC field on playlist tracks

### Notes
- Web player only; figures are client-reported internal metrics, not certified royalty data
- The MongoDB aggregation has not been run against a live database; tests use the in-memory store
- Phase 5 overlay metrics and per-event reports wait for Slice 4

## [0.20.0] — External Stream Passthrough

### Added
- `liveStreamUrl` on Channel; admin editor section with Clear button and uptime warning
- While set, public `vrchatPlaybackUrl` and follower notifications use the external stream; the stored URL is untouched
- "Check URLs" includes the external stream
- Note on the channel page when the VRChat link is an external stream

### Fixed
- URL check no longer downloads the body when a host refuses `HEAD` (a live stream would never finish)
- Channel editor shows save errors instead of staying on "Saving…"

## [0.19.0] — Artist song submissions

### Added
- `/artists` landing page (pitch, criteria, submit form, FAQ); "For artists" links in the landing nav and footer
- `/admin/artist-songs` review queue with inline audio, approve/reject notes and add-to-playlist
- `artist_submissions` collection, public upload + submit endpoints, admin review + placement endpoints
- Backend tests in `test_artist_submissions.py`

### Changed
- WavePalace is described as a "visual music player" instead of "visual radio" in app copy, page titles, API description and project docs

### Security
- Submitted `audio_url` must point at our own R2 `submissions/audio/` uploads

## [0.18.0] — Media Session API for the persistent player

### Added
- **Media Session API integration** in `AudioPlayerContext` — registers WavePalace with the OS as an active media player so iOS Control Center / lock screen and Android notification-shade controls work
- **Lock-screen metadata** — track title, artist (as artist), channel name (as album), and 512/256 cover artwork pushed to the OS on play and on every track change
- **OS action handlers** — `play` → `resume()`, `pause`/`stop` → `pause()`, `nexttrack` → shared `advanceTrack()`; `previoustrack` disabled (single-direction playlist). Registered once on mount; never re-bound (no duplicate handlers)
- **`advanceTrack()`** — extracted from the `ended` handler so the lock-screen "next" button and natural track-end use the identical advance path; reads channel-level metadata from a ref so album/cover stay correct across unlimited track changes (no stale closures)
- **`playbackState` sync** — driven from the persistent `<audio>` element's `onPlay`/`onPause`, so the OS state always matches actual playback even when toggled from hardware/lock-screen controls
- All Media Session calls are feature-detected and `try/catch`-guarded — silent no-op on unsupported browsers

### Notes
- No backend changes; no new user-facing UI beyond the existing MiniPlayerBar
- Verified end-to-end in-browser: single persistent `<audio>` across navigation, metadata set on play, title advances "Come Thru" → "Day Trips" while album stays "Late Night House", `playbackState` tracks pause/resume, zero console errors

## [0.17.2] — Discord guild-join on OAuth callback

### Added
- **Auto-join guild on Discord OAuth** — `/api/auth/discord/callback` now PUTs the user into the WavePalace Discord server immediately after token exchange using the `guilds.join` scope + Discord Add Guild Member API; fixes `50278 "Cannot send messages to this user due to having no mutual guilds"` DM errors
- **New env var `DISCORD_GUILD_ID`** — Discord server snowflake ID; when set alongside `DISCORD_BOT_TOKEN`, the bot adds followers automatically; silently skipped when either is absent
- **Graceful degradation** — all guild-join failures (HTTP non-2×× or network error) are logged as warnings and never propagate to the user; the follow flow completes regardless
- **OAuth scope update** — `/initiate` now requests `"identify guilds.join"` (was `"identify"`)
- **9 backend tests** (`test_discord_guild_join.py`); 339 total passing

### Deployment
- Add `DISCORD_GUILD_ID=<server_snowflake>` to the backend env on Render
- The bot (`DISCORD_BOT_TOKEN`) must already be a member of that server with **Create Instant Invite** permission

## [0.17.1] — Slice 13 add-on: Public Metrics Display

### Added
- **Channel schema** — `follower_count`, `listener_count`, `worlds_count` (stub 0), `trending` (stub false) fields on `Channel` Pydantic model and TypeScript type
- **`active_listener_count(slug)`** — counts unique IPs in `_PLAY_CACHE` within a 15-minute window; module-level function in `channel_service.py`
- **Directory enrichment** — `GET /api/channels` uses `asyncio.gather` to fetch parallel follower counts and injects `listener_count` / `follower_count` into all returned channels; `GET /api/channels/{slug}` does the same for single-channel detail
- **`metrics.ts`** — threshold-based display utilities (`displayFollowerCount`, `displayPlayCount`, `displayListenerCount`, `displayWorldsCount`); returns `null` below credibility threshold so components never show zeros
- **ChannelCard metric row** — live green dot + listener count · play count · follower count; Trending badge in chip row (rendered when `trending: true`)
- **ChannelPlayer overlay metrics** — listener count, follower count, worlds count below host name line
- **ChannelGrid 60s polling** — `setInterval` updates `listener_count` and `follower_count` only while tab is visible; silent on error
- **Taste reflection on `/home`** — "Your sound: X · Y · Z" computed from listen history × channel genre/mood tags; requires ≥2 distinct tags
- **"Early listener" badge on `/follows`** — amber chip shown when the user followed within 90 days of the channel's creation (`channel_created_at` on `FollowPublicView`)
- **9 backend tests** (`test_public_metrics.py`); 330 total passing

## [0.17.0] — Slice 13: Notification System

### Added
- **Per-follow notification preferences** — `notify_new_tracks`, `notify_channel_live`, `notify_digest` fields on `FollowDocument` with `model_validator` backfill for pre-Slice-13 documents (defaults: new_tracks=True, channel_live=True, digest=False)
- **`PATCH /api/follows/{id}`** extended to accept `notify_new_tracks`, `notify_channel_live`, `notify_digest` fields alongside existing `notification_channel`
- **`GET /api/follows`** response now includes notify_* fields in `FollowPublicView`
- **`ThrottleRepository`** (`notification_throttle` collection) — `SeedThrottleRepository` + `MongoThrottleRepository` (TTL index 7 days); `is_throttled` / `record_sent`; windows: new_tracks=24h, channel_live=2h, digest=144h
- **`email_templates.py`** — `new_tracks_email`, `channel_live_email`, `weekly_digest_email` returning `(subject, html, text)` tuples
- **`NotificationDeliveryService`** — `notify_new_tracks` (email + Discord DM, throttle, inbox creation for registered users), `notify_channel_live` (stub + TODO for Slice 4), `send_weekly_digest` (email-only, groups by email, discord follows resolved via UserDocument)
- **New-track detection hook** in `PATCH /api/admin/channels/{slug}` — compares pre/post playlist URLs; fires `asyncio.create_task(notify_new_tracks(...))` for any added tracks
- **`POST /api/admin/channels/{slug}/notify`** — manual admin trigger; sends to all confirmed follows with notify_new_tracks=True; bypasses throttle (`ignore_throttle=True`)
- **`POST /api/admin/notifications/digest`** — cron endpoint for weekly digest (external cron job weekly)
- **`/follows` page** — expandable per-row notification preferences panel (toggle switches for new_tracks / channel_live / digest); `?unsubscribe={follow_id}` deep-link handling with banner confirmation
- **`.env.example`** — documents all environment variables including `DISCORD_BOT_TOKEN`
- **17 backend tests** in `test_slice13.py`; all prior tests green (321 total)

### Changed
- `FollowService.update_follow` signature changed from `notification_channel: str` to `updates: dict` (supports notify_* fields; allowlisted to safe fields only)

## [0.16.0] — Slice 12: Logged-In Dashboard

### Added
- **`listen_events` collection** — `ListenEventDocument` (user_id optional, session_key, channel_slug, track_title, track_artist, started_at) · `SeedListenEventRepository` + `MongoListenEventRepository` · `ListenHistoryService`
- **`channel_saves` collection** — `ChannelSaveDocument` · `SeedChannelSaveRepository` + `MongoChannelSaveRepository` (idempotent upsert)
- **`notifications` collection** — `NotificationDocument` (type, channel_slug, title, body, link, read) · `SeedNotificationRepository` + `MongoNotificationRepository`
- **`RecommendationService`** — tag-overlap scoring on genre + mood from Slice 9 follows; falls back to top play_count when no follows or no matches; excludes already-followed channels
- **`get_optional_user`** FastAPI dependency (returns `None` instead of 401 — used by `POST /api/me/history`)
- **`POST /api/me/history`** — record a listen event (anon via `session_key` or authenticated)
- **`GET  /api/me/history`** — recent events + top_channel + last_channel (30-day window for top)
- **`POST /api/me/history/merge`** — attribute anonymous events to the authenticated user
- **`POST/DELETE/GET /api/me/saves/{slug}` / `/api/me/saves`** — idempotent save/unsave, list of saved slugs
- **`GET /api/me/notifications`** — inbox with unread_count; unread-first ordering
- **`PATCH /api/me/notifications/{id}`** — mark one notification read
- **`POST /api/me/notifications/mark-all-read`** — bulk mark read
- **`GET /api/me/recommendations`** — up to 6 tag-matched or top-play_count channels with optional `_reason` field
- **`GET /api/me/follows`** — channel slugs from Slice 9 follow system bridged to me-namespace
- **`GET /api/me/channels`** — owned channels for the creator panel
- **`/home` page** — client-side authenticated dashboard: greeting + resume button, notifications with mark-all-read, followed channels, recently played, saved channels, recommendations, creator panel; redirects to `/` when unauthenticated
- **`UserMenuIsland`** — client component in `AppShell` header; shows avatar/display name + unread notification badge when signed in, "Sign in" link otherwise; dropdown with Dashboard, Notifications, Sign out
- **`ChannelCard`** — heart/save button with optimistic update; 401 redirects to sign-in; `initialSaved` prop for future server-side hydration
- **`ChannelPlayer`** — fires `POST /api/me/history` on each new track via `lastListenKeyRef` guard (no duplicate fires on pause/resume)
- **`SignInPanel`** — calls `mergeListenHistory(sessionKey)` after secret-based login success
- **`meApi.ts`** — full me/* API client including `getOrCreateSessionKey()` localStorage helper
- **20 backend tests** in `test_slice12.py`; all prior tests green (304 total)

### Notes
- Notification inbox is a stub — events are written by future services (Slice 8 artist reporting, admin broadcast). The inbox + badge plumbing is live.
- Recommendations use Slice 9 follows (Discord/email) not a separate user-follow concept. If user has no confirmed Slice 9 follows, falls back to top play_count.
- `ChannelCard` is now a client component (`"use client"`) for the save button.

## [0.15.0] — Slice 1C: Audio Visualizer

### Added
- **`Channel.visualizer_style`** — `"none" | "waveform" | "bars" | "circular" | "blob" | "terrain"` (default `"none"`)
- **`Channel.visualizer_theme`** — `"violet" | "teal" | "ember" | "rose" | "ice" | "frequency"` (default `"violet"`)
- **`Channel.visualizer_backdrop`** — `"overlay_video" | "overlay_image" | "replace"` (default `"overlay_video"`)
- **`useAudioVisualizer` hook** — Web Audio API canvas renderer with `AnalyserNode` (fftSize 2048, smoothingTimeConstant 0.88), gaussian spatial blur, log-frequency remapping, and `requestAnimationFrame` loop; 5 draw modes; silently no-ops if AudioContext unavailable
- **`ChannelPlayer` canvas layer** — z-index 2 canvas above backdrop; overlay modes render a 120 px bottom strip, replace mode fills the full frame; `crossOrigin="anonymous"` added to audio element
- **Admin channel edit — Visualizer section** — animated style picker (6 canvas thumbnails with simulated data), color theme swatches, backdrop mode pills; appears between VRChat and Sponsor sections
- **VRChat mux FFmpeg filter** — `showwaves`, `showfreqs`, and `avectorscope` filters via `asplit=2` + `overlay` on the final video track; all 3 command builders (`_build_image_mux_cmd`, `_build_video_mux_cmd`) updated
- **`_OVERLAY_FIELDS`** includes `visualizer_style`, `visualizer_theme`, `visualizer_backdrop` (changes flag `muxOutdated=True`)
- **`_normalize_taxonomy`** defaults new fields for pre-Slice-1C documents
- **`from __future__ import annotations`** added to `channel.py` for Python 3.9 compatibility
- **15 backend tests** in `test_visualizer.py`; all prior tests green (281 total)

### Notes
- Web player theme colors are full-fidelity RGB; VRChat mux always renders white at 70% opacity
- AudioContext created lazily on first `play` event (browser user-gesture requirement)

## [0.14.0] — Slice 11: Host Onboarding & Ownership

### Added
- **`Channel.owner_ids: list[str]`** and **`Channel.auto_publish: bool`** (default `True`) — admin-only fields, stripped from the public channel API via `response_model_exclude`
- **`ChannelInviteToken`** schema + **`InviteRepository`** (ABC + Seed + Mongo, `channel_invites` collection) — single-use, 7-day, SHA-256-hashed tokens (raw token never stored)
- **`InviteService`** — `generate_invite` (returns raw token once), `accept_invite` (adds caller to `owner_ids`, idempotent per user, 400 on expired/consumed), `list_invites`
- **`POST /api/admin/channels/{slug}/invites`** — admin/music-director generates an invite link
- **`GET /api/admin/channels/{slug}/invites`** — list a channel's invites (hashed metadata, never raw token)
- **`POST /api/host/invite/accept`** — authenticated user accepts an invite to become a channel owner
- **`GET /api/admin/channels/{slug}/owners`** — resolves `owner_ids` to `UserPublic` records
- **`require_channel_owner(slug_param)`** dependency factory in `core/auth.py` — 403 unless caller owns the channel; admin/music-director bypass
- **`ChannelRepository.get_channels_by_owner(user_id)`** — Seed + Mongo
- **Admin channel edit — Ownership panel**: host list with avatars, remove, "Generate Invite Link" (copyable, one-time-use warning), and the `auto_publish` approval toggle
- **`/host/join?token=`** page — resolves the invite, shows `SignInPanel` when logged out, accepts on login, success/expired states
- **19 backend tests** (`test_slice11.py`) — all prior tests still green (251 total, 2 skipped)

### Notes
- "Host" remains a derived capability (ownership), not a global role — no `roles: ["host"]` field
- Pre-Slice-11 channel documents default `owner_ids: []` / `auto_publish: true` on read (no migration)

## [0.13.0] — Slice 10: Identity & Roles

### Added
- **Opaque server-side sessions** — `wp_session` UUID cookie (30-day TTL), stored in `SessionRepository`; revocable on logout
- **`UserDocument` / `SessionDocument` / `EmailLoginTokenDocument`** Pydantic schemas in `schemas/user.py`
- **`UserRepository`** and **`SessionRepository`** — ABC + Seed (in-memory) + Mongo implementations
- **`AuthService`** — bootstrap admin upsert, session issue/revoke, Discord find-or-create, email magic link (Resend, silent fallback), bcrypt password hash/verify
- **`require_roles(*roles)`** factory returning a FastAPI `Depends` callable; **`get_current_admin`** shim unchanged (no lockout for existing sessions)
- **`get_current_user`** dependency — checks `wp_session` first, falls back to legacy `wp_admin_token` JWT during grace period
- **`POST /api/admin/login`** — secret login now issues `wp_session` instead of JWT cookie
- **`GET /api/auth/me`** — returns `{ id, display_name, roles, avatar_url, email, seedMode }`
- **`POST /api/auth/logout`** — revokes session, clears both cookies
- **`POST /api/auth/email/request`** — sends Resend magic link (always 200 — no email enumeration)
- **`GET /api/auth/email/verify`** — validates token, issues session, redirects to admin
- **`POST /api/auth/register`** / **`POST /api/auth/login`** — password auth with bcrypt
- **`GET /api/auth/discord/initiate?intent=login`** — Discord OAuth for identity (generalised from follow-only)
- **`GET /api/admin/users`** — admin-only user list
- **`PATCH /api/admin/users/{id}/roles`** — update stackable roles
- **`PATCH /api/admin/users/{id}/active`** — activate / deactivate user
- **`SignInPanel.tsx`** — three-tab login UI: Discord OAuth button, email magic-link, break-glass secret
- **Admin login page** updated to use `SignInPanel`
- **`/admin/users`** management page — user table with role editor, activate/deactivate toggle, last-login column
- **Users nav item** in admin sidebar (admin-only)
- **Display name** shown in sidebar footer
- **26 backend tests** — all existing 209 tests still pass (235 total, 2 skipped)

### Changed
- `adminAuth.tsx` context now exposes `roles: UserRole[]` and `displayName: string`
- `checkSession()` now calls `/api/auth/me` (was `/api/admin/me`)
- `logout()` now calls `/api/auth/logout`
- `bcrypt` added to `requirements.txt` (replaces `passlib` — cleaner bcrypt 4.x compat)

---

## [0.12.0] — Slice 7: Production Analytics Dashboard

### Added
- **`GET /api/admin/analytics`** — admin-auth required; aggregates total plays, total confirmed follows, channel count, published count, channels with active sponsor, follow breakdown by notification channel, and per-channel leaderboard sorted by playCount descending
- **`/admin/analytics`** — admin dashboard page with 4 summary stat cards, follow-channel breakdown pills (Discord / Email / Browser Push), full channel leaderboard table; unpublished channels shown muted at bottom; generated-at footer
- **"Analytics" nav link** in admin sidebar
- **`get_all_follows()`** added to `FollowRepository` ABC, `SeedFollowRepository`, and `MongoFollowRepository` for cross-channel follow aggregation
- **14 backend tests** covering totals, confirmed-only follows, breakdown accuracy, leaderboard order, PII exclusion, and 401 guard
- No new event collection — aggregates existing `playCount`, follows, and codes data only

---

## [0.11.0] — DMCA / Copyright Takedown Form

### Added
- **Public takedown form** at `/legal/takedown` — claimant name, org, email, role dropdown, infringing URL, description, proof, good-faith + accuracy checkboxes; client-side validation; redirects to `/legal/takedown/submitted` on success
- **Confirmation page** at `/legal/takedown/submitted`
- **Legal index** at `/legal` linking to takedown form, with placeholder links for Privacy Policy and Terms of Service
- **`POST /api/takedowns`** — saves claim, fires best-effort SMTP email to `ADMIN_EMAIL`, returns `{ id, submitted_at }`
- **`GET /api/takedowns`** / **`GET /api/takedowns/{id}`** — admin list and detail
- **`PATCH /api/takedowns/{id}/status`** — updates status (`pending → reviewed → actioned | dismissed`) + optional notes
- **Admin queue** at `/admin/takedowns` — table with date/claimant/URL/status; click-row drawer with full fields, status dropdown, notes textarea, save
- **"Takedowns" nav link** added to admin sidebar
- **SMTP email notification** on submission via `ADMIN_EMAIL` / `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` env vars (all optional, fails silently)
- **15 backend tests** covering submission, validation, list/get, status PATCH
- **MongoDB-backed** `TakedownRepository` with in-memory seed fallback

---

## [0.10.0] — Slice 9: Code Capture + Follow Intent + Notification Stack

### Added
- **Backend schemas**: `CodeDocument`, `CodeCreateRequest`, `CodePublicResponse` (`schemas/code.py`); `FollowDocument`, `FollowSubmitRequest`, `FollowResponse`, `FollowPublicView` (`schemas/follow.py`).
- **Repositories**: `CodeRepository` + `SeedCodeRepository` + `MongoCodeRepository` + `build_code_repository()` factory; `FollowRepository` + `SeedFollowRepository` + `MongoFollowRepository` + `build_follow_repository()` factory.
- **Services**: `CodeService` (generate 6-char alphanumeric code, retry 5× on collision, resolve with channel enrichment, deactivate, list); `FollowService` (submit follow, email double opt-in via Resend, confirm email, list/update/delete listener follows); `NotificationService` (Discord DM, browser push via pywebpush, email via Resend; `_send_sms` raises `NotImplementedError`).
- **Routes**:
  - `GET /api/codes/{code}` — public code resolution
  - `POST /api/codes/{code}/follow` — public follow submission (Discord or email; SMS blocked at route)
  - `POST /api/admin/codes` — admin: generate code
  - `GET /api/admin/codes` — admin: list all codes
  - `DELETE /api/admin/codes/{code}` — admin: deactivate code
  - `POST /api/follows/confirm?token=…` — email opt-in confirmation
  - `GET /api/follows` — listener: list my follows (identity via `wp_listener_discord_id` / `wp_listener_email` cookie)
  - `PATCH /api/follows/{follow_id}` — listener: update notification channel
  - `DELETE /api/follows/{follow_id}` — listener: unfollow
  - `GET /api/auth/discord/initiate?code=…` — begin Discord OAuth (state encoded as signed JWT)
  - `GET /api/auth/discord/callback` — Discord OAuth callback, creates follow + sets `wp_listener_discord_id` cookie
- **Config**: `DISCORD_BOT_TOKEN`, `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, `DISCORD_REDIRECT_URI`, `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `RESEND_API_KEY` added to `Settings`.
- **Dependencies**: `get_code_repository()`, `get_follow_repository()`, `get_code_service()`, `get_follow_service()` factories with `@lru_cache`.
- **Frontend**: `CodeInput` pill in site header; `/follow/[code]` landing page (server component + `FollowForm` client component — Discord or email); `/follow/confirm` confirmation page; `/follows` listener follows page (empty state + unfollow); `/admin/codes` admin codes page (generate + copy link + deactivate); Follow Codes panel on admin channel edit page.
- **Tests**: 19 new backend tests in `test_slice9.py` — all passing (146 total, 2 skipped).

### Security
- Discord OAuth `state` parameter encoded as short-lived signed JWT to prevent CSRF and carry `wp_code` through redirect.
- Email confirmation token is a signed JWT (`type: email_confirm`, 24h TTL) using existing `JWT_SECRET`.
- All external API calls (Resend, Discord bot, VAPID) are no-ops when env var not set — tests work without mocking.
- SMS delivery permanently blocked: route returns 400, `_send_sms` raises `NotImplementedError`.

## [0.9.1] — Slice 6 add-on: public API sponsor filtering

### Added
- `ChannelService._with_live_sponsor()` — strips `sponsor` from public API responses when `isActive` is false, before `startDate`, or after `endDate`. Applied to both `list_published` and `get_published_by_slug`. Upcoming/expired sponsor details are never exposed to unauthenticated callers.
- 6 new tests in `test_channels.py` covering: active sponsor included, inactive stripped, before-start stripped, after-end stripped, within-window included, included in list endpoint. Suite: 114 pass, 2 skip.

## [0.9.0] — Sponsor Primitive (Slice 6)

### Added
- `Sponsor` Pydantic model on `Channel` (`name`, `logoUrl`, `text`, `clickUrl`, `placement`, `startDate`/`endDate`, `isActive`, `isFeatured`, `impressionCount`, `clickCount`). `sponsor_is_live()` pure helper handles timezone-aware window checks.
- `PATCH /api/admin/channels/{slug}/sponsor` — admin-auth endpoint to set or clear the sponsor. Accepts `null` body to clear.
- `POST /api/channels/{slug}/sponsor/impression` — public, IP rate-limited (30-min TTL), silently no-ops when sponsor is inactive or outside window.
- `POST /api/channels/{slug}/sponsor/click` — public, no rate limit.
- `increment_sponsor_impression` / `increment_sponsor_click` on both Seed and Mongo channel repositories (`$inc` on nested fields for Mongo).
- VRChat mux: sponsor text burned into MP4 as Row 4 drawtext line at `y=676`.
- Admin channel edit page: **Sponsor panel** between VRChat mux and URL health — fields for name, logo URL, display text, click URL, placement select, start/end datetime, active/featured toggles; Save and Clear buttons; live impression/click counter display.
- `ChannelPlayer`: `sponsor` prop accepted. Logo bug (top-right, `placement="bug"`), lower-third line (`placement="lower_third"` / `"backdrop"`), and pause-screen takeover card (dismissible, shown when paused). `recordSponsorImpression` fires once per slug per session (`sessionStorage` gate). `recordSponsorClick` fires on any sponsor CTA/logo click and opens `clickUrl`.
- Directory (`ChannelGrid`): featured active sponsors sorted to top. `ChannelCard`: "Sponsored" badge overlay on cover art when `isFeatured && isActive`.
- 22 backend tests in `tests/test_sponsor.py` (20 pass, 2 skipped for missing font on CI).

## [Unreleased] — Pre-Slice 4 add-on: streaming readiness + mux/stream toggle

- `streamingActive: bool` (default `False`) and `vrchatFallbackUrl: str | None` added to Channel schema.
- `PATCH /api/admin/channels/{slug}` accepts both fields via `ChannelPatchRequest`. Neither field triggers `muxOutdated`.
- `POST /api/admin/channels/streaming/bulk` — admin-auth endpoint; flips `streamingActive` on all channels at once. Returns `{ updated: N, streamingActive: bool }`. Registered before `/{slug}` routes to avoid FastAPI slug capture.
- Admin channel edit page: new streaming sub-section in "VRChat — mux & streaming" — checkbox to toggle `streamingActive`, text field for `vrchatFallbackUrl`. Fields save via existing "Save" button.
- Admin channels list: "Activate Streaming" / "Deactivate Streaming" bulk-toggle button in the action bar; label reflects whether any channel is currently streaming-active.
- `Channel` TypeScript interface updated with `streamingActive?: boolean` and `vrchatFallbackUrl?: string | null`.
- Fixed genre/mood display in admin channels list table and mobile cards (join array with ", ").
- 7 new backend tests in `test_streaming_toggle.py`; 127 total pass.
- No VPS dependency — activation = flag flip after VPS smoke test.

## [Unreleased] — Multi-value taxonomy (genre / mood / energy / theme)

- `genre`, `mood`, `energy`, `theme` changed from `str` to `list[str]` throughout backend (Pydantic schema, seed data, admin request models) and frontend (TypeScript types, player, cards, admin forms).
- `ChannelService._matches()` now checks array membership (case-insensitive) instead of exact string equality — `GET /api/channels?genre=House` still returns channels where `"House"` is one element of the genre array.
- `MongoChannelRepository` and `SeedChannelRepository` normalize legacy string values to single-element lists on read (`_normalize_taxonomy`) — no destructive migration needed for existing Mongo documents.
- `mux_service._drawtext_overlay()` call site joins list values with `", "` before passing to FFmpeg drawtext.
- Admin create/edit pages: genre, mood, energy, theme inputs replaced with `MultiSelectChips` component. Options fetched from `GET /api/admin/options` on mount. Chips toggle selection; selected chips show cyan highlight. Free-text entry removed.
- `ChannelPlayer`, `ChannelCard`: render one tag per element in the array.
- All 120 backend tests pass; `npm run build` clean.

## [Unreleased] — VR video progress feedback

- **Single-channel elapsed timer**: Channel edit page consolidates `handleMux` and `handleMuxChannel` into one `handleMuxVideo()`. While muxing, both the warning-banner button and the VRChat mux section button show a live `M:SS` elapsed counter (e.g. "Updating VR Video… 1:24"). A `setInterval` drives the counter; it is cleared on success or error. Success clears the `muxOutdated` banner inline without a page reload.
- **Bulk update progress panel**: Channels list page replaces the static "Updates queued" message with a live per-channel progress panel. Clicking "Update All VR Videos" calls `POST /api/mux/all`, then polls `GET /api/mux/status` every 3 s. The panel shows a progress bar (`doneCount / totalCount`) and a per-channel row with state icons (pending / running / done / error). Polling stops when `running === false`; the channel list auto-refreshes to clear "VR outdated" badges.
- No backend changes — uses existing `POST /api/mux/all` → 202 + `GET /api/mux/status` contract.
- No new packages — `lucide-react` (Clock, CheckCircle, XCircle, Loader2) + Tailwind only.

## [Unreleased] — Mux dirty-flag system + cache TTL reduction

- **Mux outdated tracking**: `muxOutdated` and `muxLastAt` fields on Channel
- **Auto-dirty-flag**: PATCH `/api/admin/channels/{slug}` sets `muxOutdated: true` when overlay-affecting fields (title, hostName, genre, mood, visualLoopUrl, coverImageUrl, playlist) change
- **Sponsor triggers re-mux**: PATCH `/api/admin/channels/{slug}/sponsor` always sets `muxOutdated: true` (sponsor text in overlay)
- **Auto-clear after mux**: `POST /api/channels/{slug}/mux` clears `muxOutdated` and sets `muxLastAt` on success
- **Admin UI warning banner**: Channel detail page shows "VR video is out of date" banner with "Update VR Video" button when `muxOutdated: true`
- **Channel list badge**: "VR outdated" badge on each channel when `muxOutdated: true`
- **Bulk update button**: "Update All VR Videos" appears at top of channel list when at least one channel is outdated
- **Cache TTL reduction**: R2 muxed MP4 cache reduced from 5 min → 60 sec via `cache_control` parameter, so Cloudflare edge picks up updates within ~1 min without manual purge
- **5 new tests** in `test_mux_outdated.py` covering overlay-field detection, sponsor changes, mux-clear behavior. Suite: 120 pass, 2 skip.

## [Unreleased] — Image Auto-Resize on Upload

- **Image processing on admin upload** — `POST /api/admin/upload/image` now 
  auto-resizes images over 1920×1080 to 1920×1080 (aspect ratio preserved), 
  converts to WebP, and compresses if over 500 KB. All formats (JPEG/PNG/WebP) 
  input; WebP output. Upload limit raised from 10 MB to 20 MB. Transparent to 
  the client — API surface unchanged. Tests: 115 pass, 2 skip.
- Submission form upload endpoint and audio/video uploads untouched.

## [Planning / Status Cleanup]

- **Monetization re-sequenced** (Growth/Monetization PM). Added
  `docs/MONETIZATION_PLAN.md` — ad/sponsorship inventory (Tiers 1–4), the
  decision to ship a thin **Sponsor Primitive (Slice 6)** *before* Slice 4 so
  live events are sponsorable on day one, an **Event-Sponsorship add-on**
  (QR bridge + sponsor frame) for Slice 4, a **Full Ad Stack (Slice 6B)** after
  Slice 4, and copy-paste build prompts for each. Slice 6 supersedes the old
  "Featured / sponsored channels" (now the directory-slot surface). Updated
  STATUS.md, CLAUDE.md, HANDOFF.md, MVP_TO_LAUNCH_ROADMAP.md, and
  FEATURE_SLICES.md to make Slice 6 the next build. No code shipped — planning only.
- Marked Slice 9 as **Code Capture + Follow Intent + Notification Stack** in
  planning/status docs, with Discord as primary delivery, browser push as
  secondary, email fallback, VRChat username as attribution only, and SMS
  explicitly deferred.

## [0.8.0] — Media URL Validation (Slice 5)

### Added
- `POST /api/admin/channels/{slug}/validate-urls` — checks all playlist audio URLs
  and `visualLoopUrl` for HTTPS, reachability, content-type, and VRChat MP4 compat.
  Uses `asyncio.gather` so one timeout doesn't block others. R2 trusted host skips
  content-type sniffing. Returns `URLCheckResult[]`.
- "Check URLs" section in admin channel edit form — shows per-URL green/amber/red
  result rows with inline warning text. Mobile-friendly, tap target ≥ 40px.
- `respx>=0.22.0` added to backend dev deps (12 new tests, 88 total passing).

## [0.7.1] — Admin UI Mobile Responsive

- Hamburger nav drawer replaces sidebar below `lg` breakpoint
- Submissions and channels pages use card layout on mobile (table hidden below `lg`)
- Channel edit and new channel forms use single-column grid on mobile (`grid-cols-1 sm:grid-cols-2`)
- All tap targets ≥ 40px; main content clears sticky top bar via `pt-16`

## [0.7.0] — Music Director Admin Dashboard

### Added
- Password-protected admin UI at `/admin` — single ADMIN_SECRET, JWT (HS256,
  24h) stored in httpOnly cookie. Login, logout, and session-check endpoints.
- **Submission review queue** at `/admin/submissions` — pending/approved/rejected
  tabs with count badge, detail drawer, approve/reject with optional notes.
- **Channel management** at `/admin/channels` — list all channels (including
  unpublished), create, edit, publish-toggle, soft-delete.
- **Channel edit form** — inline track management with drag-to-reorder
  (`@dnd-kit/sortable`), per-track title/artist editing, MP3 upload → R2,
  cover image / visual loop upload, one-click VRChat re-mux.
- **Media upload endpoints** — `POST /api/admin/upload/{image,video,audio}`
  with MIME type + size validation; streamed to R2.
- **Submission options management** at `/admin/options` — edit genre/mood/
  energy/theme lists in place; changes immediately reflected on public form.
- **Play count add-on** — `POST /api/channels/{slug}/play` increments
  `playCount` in MongoDB; in-memory rate limit (1/IP/slug/30 min); web player
  fires once per slug per session via `sessionStorage`.
- `ADMIN_SECRET` and `JWT_SECRET` env vars added to `render.yaml`.
- 24 new pytest tests covering all admin routes (auth, submissions, channels,
  uploads, options, play count).

## [0.6.0] — DJ / Artist Submission Form

### Added
- Public `/submit` page for DJs, artists, and hosts to propose WavePalace
  channels without auth. The form supports API-backed multi-select chips,
  sample links, rights attestation, optional notes, and a success confirmation.
- `GET /api/submission-options` returns genre, mood, energy, and theme option
  lists from MongoDB with seed fallback.
- `POST /api/submissions/upload-image` validates optional JPEG/PNG/WebP profile
  images up to 5 MB and uploads them to R2 under `submissions/images/`.
- `POST /api/submissions` stores validated proposals as `pending`; no
  submission is auto-published.
- Backend submission repositories, service-layer validation, and pytest
  coverage for options, image upload, and submission validation cases.

## [0.5.0] — VRChat MP4 Text Overlay + Web Player Info in Overlay

### Added
- Channel title, "Hosted by {host}", and genre · mood are now **burned into
  the lower portion of every muxed VRChat MP4** via FFmpeg `drawtext`. A
  semi-transparent dark band (matching the web player's gradient) sits behind
  the text for legibility over any backdrop or video loop.
- `_drawtext_overlay()` helper in `mux_service.py` builds the filter chain.
  Returns an empty string when the font is absent so the mux still succeeds.
- `_escape_drawtext()` safely escapes `:`, `'`, `%`, `\` in channel strings so
  titles with apostrophes or colons don't break the FFmpeg filtergraph.
- **Still-image path:** overlay appended to the `[0:v]…[vout]` chain in
  `_build_image_mux_cmd` — text is burned into every frame.
- **Video-loop path:** overlay burned into the 30-second segment encode
  (`_build_segment_cmd`). The final `_build_video_mux_cmd` keeps `-c:v copy`
  — overlay repeats for free across all loops, no re-encode cost.
- `fonts-dejavu-core` added to `render.yaml` apt install; `FONT_PATH` env var
  (default `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`) wired through
  `Settings.font_path` in `app/core/config.py`.
- 8 new unit tests covering escape logic, overlay filter construction, and
  the guarantee that `_build_video_mux_cmd` never adds drawtext.
- **Web player overlay (Slice 1B):** channel title, "Hosted by {host}", and
  genre + mood chips moved into the `ChannelPlayer` gradient bar. The
  redundant title/host/tags block below the player was removed; description
  remains as a standalone paragraph. Player now accepts `hostName`, `genre`,
  `mood` props. Tags hidden on mobile (`hidden sm:flex`).
- **Now-playing metadata add-on:** playlist entries now use `TrackItem`
  objects (`url`, `title`, `artist`) instead of bare URL strings. The web player
  shows the current track metadata in the overlay, and the VRChat mux burns
  timed per-track now-playing text into the MP4 output.

### Upgrade note
Re-run `POST /api/mux/all` after deploying to regenerate all three MP4s with
burned-in overlays. Purge Cloudflare cache after the job completes.

## [0.4.0] — Looping Video Backdrops in VRChat MP4

### Added
- `visualLoopUrl` on each channel — a short looping MP4 used as the visual
  layer in the muxed VRChat file (falls back to `coverImageUrl` when unset).
- Mux service detects video vs image covers by extension and handles each:
  still images loop at 1 fps; video loops are encoded **once** to a normalized
  720p/15fps segment, then repeated via `-stream_loop` with `-c:v copy` (no
  re-encode) over the concatenated playlist audio.

### Why the encode-once + stream-copy approach
- A naive full-length re-encode of a 15-minute 720p video produced a 478 MB
  file and ~200s of CPU — far beyond Render's free tier (would time out) and
  too large to stream. Encoding only the 30s loop once (~450 frames) and
  stream-copying it keeps total CPU within budget; output is ~94 MB for a
  15-minute channel.
- `_FFMPEG_TIMEOUT_S` raised 300 → 600 for long multi-track video channels.

## [0.3.0] — Automatic VRChat MP4 Mux Service

### Added
- `POST /api/channels/{slug}/mux` — muxes a single channel's cover image +
  audio MP3 into a VRChat-compatible MP4 via FFmpeg (`-loop 1`, H.264/AAC,
  `-movflags +faststart`) and uploads to R2 at
  `muxed/{channel_id}/{slug}.mp4`.
- `POST /api/mux/all` — runs the mux job for every published channel in one
  call; per-channel errors are recorded without aborting the run.
- `app/services/mux_service.py` — orchestrates download → ffmpeg → upload.
- `app/repositories/r2_repository.py` — boto3 S3-compatible R2 client.
- R2 config in `app/core/config.py`: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`,
  `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_PUBLIC_BASE_URL`.
- `boto3` added to `requirements.txt`.
- FFmpeg installed on Render via `render.yaml` `apt-get install -y ffmpeg`.
- 9 tests in `app/tests/test_mux.py` (all mocked, no real I/O).

### Production notes (lessons from the first live run)
- Downloads send a browser `User-Agent` — Cloudflare returns 403 to default
  Python/library agents on `stream.wavepalace.live`.
- Cover is downscaled to a fixed 1280×720 before encoding: a 1536² source
  cover OOM-killed Render's free-tier worker mid-job. 720p bounds memory/CPU
  and is the most VRChat-compatible resolution. Encode is 1 fps, `ultrafast`,
  single-thread, with a 90s timeout.
- `/api/mux/all` runs as a background job with a pollable `GET /api/mux/status`
  endpoint — a synchronous full-batch request exceeded Render's HTTP timeout
  (502). All three seed channels now mux in ~44s total.
- `vrchatPlaybackUrl` in seed data now points to the muxed MP4s (was falling
  back to the raw MP3s).

## [0.2.0] — Playlist Cycling

### Added
- Playlist cycling: each channel now has a `playlist: string[]` field (ordered
  MP3 URLs). The web player auto-advances to the next track on `onEnded` and
  loops back to track 1 after the last — no user interaction required.
- Track counter overlay on the player: "Track 1 of 4" updates as tracks advance.
  Hidden for single-track channels.
- Backend: `playlist` field added to Pydantic `Channel` schema and all seed
  channels. `channel_abc123` (Late Night House) ships with 4 tracks; others have
  single-item playlists. `audioUrl` is kept for backwards compatibility.

## [0.1.0] — MVP

### Added
- Walking skeleton: Next.js frontend + FastAPI backend, `/health` endpoint.
- MVP slice **Public Visual Channel Playback**:
  - Home hero + channel directory grid with genre/mood/energy/theme filters.
  - Channel detail/player page with in-browser playback (`webPlaybackUrl`).
  - Copy Web Link and Copy VRChat Link with feedback + clipboard fallback.
  - Friendly error states (API down, media load failure, 404).
- Backend API: `/api/channels`, `/api/channels/{slug}` (published-only).
- Pydantic schemas, channel service (business rules), channel repository with
  seed fallback and a Mongo-ready implementation.
- Three published seed channels (+ one unpublished, for tests).
- Backend pytest suite (health, listing, published-only, slug lookup, 404,
  filtering).
- Documentation set + `AGENTS.md` + root `README.md`.
