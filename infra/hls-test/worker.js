// "Pretend live" HLS: serves a sliding window over pre-cut segments, chosen by
// the clock, so everyone who opens the link lands at the same point.

const WINDOW = 6;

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

export function livePlaylist(segments, baseUrl, now) {
  const count = segments.length;
  const total = segments.reduce((sum, s) => sum + s.duration, 0);
  let offset = now % total;
  let index = 0;
  while (index < count - 1 && offset >= segments[index].duration) offset -= segments[index++].duration;

  // Sequence numbers only ever rise: whole loops played, plus the place in this one.
  const current = Math.floor(now / total) * count + index;
  const first = Math.max(0, current - WINDOW + 1);
  const lines = [
    "#EXTM3U",
    "#EXT-X-VERSION:3",
    `#EXT-X-TARGETDURATION:${Math.ceil(Math.max(...segments.map((s) => s.duration)))}`,
    `#EXT-X-MEDIA-SEQUENCE:${first}`,
    `#EXT-X-DISCONTINUITY-SEQUENCE:${Math.ceil(first / count)}`,
  ];
  for (let seq = first; seq <= current; seq++) {
    const segment = segments[seq % count];
    if (seq % count === 0) lines.push("#EXT-X-DISCONTINUITY"); // the loop restarts here
    lines.push(`#EXTINF:${segment.duration.toFixed(3)},`, baseUrl + segment.name);
  }
  return lines.join("\n") + "\n";
}

export default {
  async fetch(request, env) {
    if (!new URL(request.url).pathname.endsWith(".m3u8")) return new Response("Not found", { status: 404 });
    const source = await fetch(env.SEGMENTS_URL + "index.m3u8", { cf: { cacheTtl: 60, cacheEverything: true } });
    if (!source.ok) return new Response("Segments not uploaded yet", { status: 502 });
    const segments = parsePlaylist(await source.text());
    if (!segments.length) return new Response("Empty playlist", { status: 502 });
    return new Response(livePlaylist(segments, env.SEGMENTS_URL, Date.now() / 1000), {
      headers: {
        "content-type": "application/vnd.apple.mpegurl",
        "cache-control": "no-store",
        "access-control-allow-origin": "*",
      },
    });
  },
};
