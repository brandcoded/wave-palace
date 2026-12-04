// Live-only "pretend live" HLS. The pieces sit in a private R2 bucket; this
// Worker lists only the current few, under short-lived signed addresses, and
// refuses everything else. It deters bulk download; it cannot stop someone
// recording what they are allowed to hear.

export const WINDOW = 4;
export const TOKEN_SECONDS = 60;

export function parsePlaylist(text) {
  const segments = [];
  let duration = null;
  for (const line of text.split("\n").map((l) => l.trim())) {
    if (line.startsWith("#EXTINF:")) duration = parseFloat(line.slice(8));
    else if (line && !line.startsWith("#") && duration !== null) {
      segments.push({ name: line, duration });
      duration = null;
    }
  }
  return segments;
}

// Sequence number of the piece playing now: whole loops played, plus the place in this one.
export function currentSequence(segments, now) {
  const total = segments.reduce((sum, s) => sum + s.duration, 0);
  let offset = now % total;
  let index = 0;
  while (index < segments.length - 1 && offset >= segments[index].duration) offset -= segments[index++].duration;
  return Math.floor(now / total) * segments.length + index;
}

// A piece may be fetched only while listed, plus one behind for a slow player.
export function inWindow(segments, seq, now) {
  const current = currentSequence(segments, now);
  return seq <= current && seq >= current - WINDOW;
}

export async function sign(key, seq, expires) {
  const encoder = new TextEncoder();
  const hmac = await crypto.subtle.importKey("raw", encoder.encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const bytes = await crypto.subtle.sign("HMAC", hmac, encoder.encode(`${seq}.${expires}`));
  return [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 32);
}

export async function livePlaylist(segments, key, now) {
  const count = segments.length;
  const current = currentSequence(segments, now);
  const first = Math.max(0, current - WINDOW + 1);
  const expires = Math.floor(now) + TOKEN_SECONDS;
  const lines = [
    "#EXTM3U",
    "#EXT-X-VERSION:3",
    `#EXT-X-TARGETDURATION:${Math.ceil(Math.max(...segments.map((s) => s.duration)))}`,
    `#EXT-X-MEDIA-SEQUENCE:${first}`,
    `#EXT-X-DISCONTINUITY-SEQUENCE:${Math.ceil(first / count)}`,
  ];
  for (let seq = first; seq <= current; seq++) {
    if (seq % count === 0) lines.push("#EXT-X-DISCONTINUITY"); // the loop restarts here
    const token = await sign(key, seq, expires);
    lines.push(`#EXTINF:${segments[seq % count].duration.toFixed(3)},`, `s/${seq}.ts?e=${expires}&t=${token}`);
  }
  return lines.join("\n") + "\n";
}

const noStore = { "cache-control": "no-store" };
const refuse = (status, text) => new Response(text, { status, headers: noStore });

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const piece = url.pathname.match(/^\/s\/(\d+)\.ts$/);
    if (!piece && url.pathname !== `/${env.CHANNEL}.m3u8`) return refuse(404, "Not found");

    // Generous: a household of headsets shares one address.
    const ip = request.headers.get("cf-connecting-ip") || "unknown";
    if (env.LIMIT && !(await env.LIMIT.limit({ key: ip })).success) return refuse(429, "Slow down");
    if (!env.TOKEN_KEY) return refuse(500, "TOKEN_KEY is not set");

    const index = await env.LIVE.get(`${env.CHANNEL}/index.m3u8`);
    const segments = index ? parsePlaylist(await index.text()) : [];
    if (!segments.length) return refuse(502, "Pieces not uploaded yet");
    const now = Date.now() / 1000;

    if (!piece) {
      return new Response(await livePlaylist(segments, env.TOKEN_KEY, now), {
        headers: { ...noStore, "content-type": "application/vnd.apple.mpegurl" },
      });
    }

    const seq = Number(piece[1]);
    const expires = Number(url.searchParams.get("e"));
    if (!(expires >= now) || url.searchParams.get("t") !== (await sign(env.TOKEN_KEY, seq, expires))) {
      return refuse(403, "Expired or invalid");
    }
    if (!inWindow(segments, seq, now)) return refuse(403, "Not playing now");
    const object = await env.LIVE.get(`${env.CHANNEL}/${segments[seq % segments.length].name}`);
    if (!object) return refuse(404, "Not found");
    return new Response(object.body, { headers: { ...noStore, "content-type": "video/mp2t" } });
  },
};
