/**
 * Anonymous play events for WavePalace reporting (Slice 8).
 *
 * Listening time is measured from the audio element's own clock on
 * `timeupdate`, which keeps firing in background tabs where timers are
 * throttled. A "qualified play" needs 30 continuous seconds, so a pause resets
 * the continuous count. Failures are ignored: metrics never affect playback.
 */

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

const QUALIFIED_SECONDS = 30;
const HEARTBEAT_SECONDS = 15;

export interface PlaySource {
  channelSlug: string | null;
  trackUrl: string | null;
}

interface Play {
  id: string;
  channelSlug: string;
  trackUrl: string;
  listened: number;
  continuous: number;
  heartbeats: number;
  qualified: boolean;
  active: boolean;
  lastPosition: number;
  lastClock: number;
}

function randomId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

// One id per browser tab session; not tied to any account.
let memorySessionId: string | null = null;

function sessionId(): string {
  if (memorySessionId) return memorySessionId;
  try {
    memorySessionId = sessionStorage.getItem("wp_metrics_session") ?? randomId();
    sessionStorage.setItem("wp_metrics_session", memorySessionId);
  } catch {
    memorySessionId = randomId();
  }
  return memorySessionId;
}

/** Start reporting for `audio`; returns a cleanup function. */
export function trackPlayMetrics(
  audio: HTMLAudioElement,
  getSource: () => PlaySource,
): () => void {
  let play: Play | null = null;

  function send(event: string, current: Play, seq = 0) {
    const duration = Number.isFinite(audio.duration) ? audio.duration : null;
    fetch(`${API_BASE_URL}/api/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      keepalive: true,
      body: JSON.stringify({
        event,
        seq,
        session_id: sessionId(),
        play_id: current.id,
        channel_slug: current.channelSlug,
        track_url: current.trackUrl,
        duration_seconds: duration,
      }),
    }).catch(() => {});
  }

  function stop() {
    if (!play?.active) return;
    play.active = false;
    play.continuous = 0;
    send("play_stopped", play);
  }

  function begin(channelSlug: string, trackUrl: string) {
    stop();
    play = {
      id: randomId(),
      channelSlug,
      trackUrl,
      listened: 0,
      continuous: 0,
      heartbeats: 0,
      qualified: false,
      active: true,
      lastPosition: audio.currentTime,
      lastClock: performance.now(),
    };
    send("play_started", play);
  }

  function isCurrent(channelSlug: string, trackUrl: string) {
    return play?.channelSlug === channelSlug && play.trackUrl === trackUrl;
  }

  function onPlaying() {
    const { channelSlug, trackUrl } = getSource();
    if (!channelSlug || !trackUrl) return;
    if (!play || !isCurrent(channelSlug, trackUrl)) {
      begin(channelSlug, trackUrl);
      return;
    }
    // Resumed or rebuffered: carry on with the same play.
    play.active = true;
    play.lastPosition = audio.currentTime;
    play.lastClock = performance.now();
  }

  function onTimeUpdate() {
    const { channelSlug, trackUrl } = getSource();
    if (audio.paused || !channelSlug || !trackUrl || !play?.active) return;

    // Same audio, different channel: no `playing` event fires for this switch.
    if (!isCurrent(channelSlug, trackUrl)) {
      begin(channelSlug, trackUrl);
      return;
    }

    const position = audio.currentTime;
    const clock = performance.now();
    const advanced = position - play.lastPosition;
    const elapsed = (clock - play.lastClock) / 1000;
    const looped = audio.loop && advanced < 0 && position < 2 &&
      play.lastPosition > audio.duration - 2;
    play.lastPosition = position;
    play.lastClock = clock;

    if (looped) {
      begin(channelSlug, trackUrl);
      return;
    }
    // A jump bigger than real time is a seek, not listening.
    if (advanced <= 0 || advanced > elapsed + 1) return;

    play.listened += advanced;
    play.continuous += advanced;
    if (!play.qualified && play.continuous >= QUALIFIED_SECONDS) {
      play.qualified = true;
      send("play_30s", play);
    }
    while (play.listened >= (play.heartbeats + 1) * HEARTBEAT_SECONDS) {
      play.heartbeats += 1;
      send("heartbeat_15s", play, play.heartbeats);
    }
  }

  // `emptied` fires when the source is swapped mid-track.
  const listeners: [string, () => void][] = [
    ["playing", onPlaying],
    ["timeupdate", onTimeUpdate],
    ["pause", stop],
    ["emptied", stop],
  ];
  listeners.forEach(([name, fn]) => audio.addEventListener(name, fn));
  return () => listeners.forEach(([name, fn]) => audio.removeEventListener(name, fn));
}
