// Live-only "pretend live" HLS. The pieces sit in a private R2 bucket; this
// Worker lists only the current few, under short-lived signed addresses, and
// refuses everything else. It deters bulk download; it cannot stop someone
// recording what they are allowed to hear.

export const WINDOW = 6; // pieces listed
export const GRACE = 5; // pieces still served after leaving the list
export const START_BACK = 30; // seconds of cushion players are asked to keep
export const TOKEN_SECONDS = 130; // longer than WINDOW + GRACE pieces of 10 s
export const REMEMBER = 5; // seconds the index and state are kept in memory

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

// Pieces played from time zero to time t, using each piece's real length, so a
// short last piece takes only its own time. Everyone gets the same answer.
export function position(durations, t) {
  const total = durations.reduce((sum, d) => sum + d, 0);
  let offset = t % total;
  let index = 0;
  while (index < durations.length - 1 && offset >= durations[index]) offset -= durations[index++];
  return Math.floor(t / total) * durations.length + index;
}

// A "set" is one build's pieces: when it arrived (uploaded, seconds), the number
// its first piece was given (base) and the player resets counted before it.
export const sequenceAt = (set, t) => set.base + position(set.durations, t) - position(set.durations, set.uploaded);

// Which piece of the loop a sequence number stands for, counted from time zero.
const place = (set, seq) => seq - set.base + position(set.durations, set.uploaded);

// When a sequence number first becomes current.
export function startsAt(set, seq) {
  const count = set.durations.length;
  const p = place(set, seq);
  const total = set.durations.reduce((sum, d) => sum + d, 0);
  return Math.floor(p / count) * total + set.durations.slice(0, p % count).reduce((sum, d) => sum + d, 0);
}

// A player resets its timing at the first piece of a set and at each loop restart.
const isReset = (set, seq) => seq === set.base || (seq > set.base && place(set, seq) % set.durations.length === 0);

export function resetsBefore(set, first) {
  if (first <= set.base) return set.resets;
  const count = set.durations.length;
  return set.resets + 1 + Math.floor(place(set, first - 1) / count) - Math.floor(place(set, set.base) / count);
}

// The set after a rebuild carries on from the numbers the previous one reached.
// It depends only on its inputs, so two requests working it out agree.
export function nextSet(previous, durations, uploaded) {
  // First ever set: number by 6 s slots, as the script did before it kept state.
  if (!previous) return { uploaded, durations, base: Math.floor(uploaded / 6) + 1, resets: Math.floor(uploaded) };
  const base = sequenceAt(previous, uploaded) + 1;
  return { uploaded, durations, base, resets: resetsBefore(previous, base) };
}

// A piece may be fetched only while listed, or shortly after for a slow player.
export function inWindow(set, seq, now) {
  const current = sequenceAt(set, now);
  return seq <= current && seq > current - WINDOW - GRACE;
}

async function currentSet(env, segments, uploaded) {
  const key = `${env.CHANNEL}/state.json`;
  const stored = await env.LIVE.get(key);
  const previous = stored ? JSON.parse(await stored.text()) : null;
  if (previous && previous.uploaded === uploaded) return previous;
  const set = nextSet(previous, segments.map((s) => s.duration), uploaded);
  try {
    await env.LIVE.put(key, JSON.stringify(set));
  } catch (error) {
    // Keep playing: the next read works out the same set and saves it again.
    console.error("Could not save state", error);
  }
  return set;
}

// Spares two storage reads on most requests.
const memory = new WeakMap();

async function currentBuild(env) {
  const now = Date.now() / 1000;
  if (!memory.has(env.LIVE)) memory.set(env.LIVE, new Map());
  const channels = memory.get(env.LIVE);
  const kept = channels.get(env.CHANNEL);
  if (kept && now - kept.at < REMEMBER) return kept;
  const index = await env.LIVE.get(`${env.CHANNEL}/index.m3u8`);
  const segments = index ? parsePlaylist(await index.text()) : [];
  if (!segments.length) return null;
  const build = { at: now, segments, set: await currentSet(env, segments, index.uploaded.getTime() / 1000) };
  channels.set(env.CHANNEL, build);
  return build;
}

export async function sign(key, seq, expires) {
  const encoder = new TextEncoder();
  const hmac = await crypto.subtle.importKey("raw", encoder.encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const bytes = await crypto.subtle.sign("HMAC", hmac, encoder.encode(`${seq}.${expires}`));
  return [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 32);
}

export async function livePlaylist(segments, set, key, now, scope = "", query = "") {
  const current = sequenceAt(set, now);
  const first = Math.max(0, current - WINDOW + 1);
  const lines = [
    "#EXTM3U",
    "#EXT-X-VERSION:3",
    `#EXT-X-START:TIME-OFFSET=-${START_BACK}`,
    `#EXT-X-TARGETDURATION:${Math.ceil(Math.max(...set.durations))}`,
    `#EXT-X-MEDIA-SEQUENCE:${first}`,
    `#EXT-X-DISCONTINUITY-SEQUENCE:${resetsBefore(set, first)}`,
  ];
  for (let seq = first; seq <= current; seq++) {
    if (isReset(set, seq)) lines.push("#EXT-X-DISCONTINUITY");
    // A piece keeps one address for as long as it is listed: Apple players
    // (Safari, iOS) stall if the address changes between refreshes.
    const expires = Math.ceil(startsAt(set, seq)) + TOKEN_SECONDS;
    const token = await sign(key, `${scope}${seq}`, expires);
    lines.push(`#EXTINF:${segments[place(set, seq) % segments.length].duration.toFixed(3)},`, `s/${seq}.ts?e=${expires}${query}&t=${token}`);
  }
  return lines.join("\n") + "\n";
}

// Seats cap how many players can listen at once. One object per channel keeps
// the list in memory; a seat frees after a minute without a refresh. If the
// list is lost (restart, deploy), players already listening sit down again.
export const SEAT_SECONDS = 60;

export class Seats {
  seen = new Map();

  async fetch(request) {
    const { id, max } = await request.json();
    const now = Date.now() / 1000;
    for (const [seat, at] of this.seen) if (now - at > SEAT_SECONDS) this.seen.delete(seat);
    const ok = this.seen.has(id) || this.seen.size < max;
    if (id && ok) this.seen.set(id, now);
    return Response.json({ ok, taken: this.seen.size });
  }
}

const capacity = (env) => (env.SEATS ? Number(env.MAX_SEATS) || 0 : 0); // 0: no limit
const askSeats = async (env, id) => {
  const list = env.SEATS.get(env.SEATS.idFromName(env.CHANNEL));
  return (await list.fetch("https://seats/", { method: "POST", body: JSON.stringify({ id, max: capacity(env) }) })).json();
};

async function takeSeat(env, id) {
  try {
    return (await askSeats(env, id)).ok;
  } catch (error) {
    console.error("Seat list unavailable", error);
    return true; // never silence the room over a count
  }
}

// What a player gets when every seat is taken: a short card that ends.
const fullPlaylist = "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:10\n#EXT-X-PLAYLIST-TYPE:VOD\n" +
  "#EXTINF:10.000,\nfull.ts\n".concat("#EXT-X-DISCONTINUITY\n#EXTINF:10.000,\nfull.ts\n".repeat(2), "#EXT-X-ENDLIST\n");

// The shared link hands each player its own address, which is its seat.
async function seatLink(env, scope, query) {
  const id = crypto.randomUUID();
  const token = await sign(env.TOKEN_KEY, `seat.${scope}${id}`, 0);
  return `#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-STREAM-INF:BANDWIDTH=3000000\nlive.m3u8?seat=${id}${query}&k=${token}\n`;
}

const noStore = { "cache-control": "no-store" };
const refuse = (status, text) => new Response(text, { status, headers: noStore });

// Audio sent since the last report. Every 20 s it goes to the app, which works
// out how many players that is. A count must never stop the music.
export const REPORT_SECONDS = 20;
const tallies = new Map();

function tally(env, ctx, seconds, now) {
  if (!env.STATS_URL || !env.STATS_KEY || !ctx) return;
  const count = tallies.get(env.CHANNEL) || { sent: 0, reported: 0 };
  tallies.set(env.CHANNEL, count);
  count.sent += seconds;
  if (now - count.reported < REPORT_SECONDS) return;
  const total = count.sent;
  count.sent = 0;
  count.reported = now;
  ctx.waitUntil(report(env, total).catch((error) => console.error("Could not report", error)));
}

// The seat list is asked here: this copy of the Worker may not have seated anyone.
async function report(env, seconds) {
  const seats = capacity(env) ? { seats_taken: (await askSeats(env, null)).taken, capacity: capacity(env) } : {};
  const answer = await fetch(env.STATS_URL, {
    method: "POST",
    headers: { "content-type": "application/json", "x-stats-key": env.STATS_KEY },
    body: JSON.stringify({ channel: env.CHANNEL, seconds, ...seats }),
  });
  if (answer && !answer.ok) console.error("Report refused", answer.status);
}

// Players given the play. address never pass through the app, so say they came.
// (Older links go through the app, which counts them and sends them elsewhere.)
export const PUBLIC_HOST = "play.wavepalace.live";

function reportOpen(env, ctx, url, ip) {
  if (url.hostname !== PUBLIC_HOST || !env.STATS_URL || !env.STATS_KEY || !ctx) return;
  ctx.waitUntil(
    fetch(env.STATS_URL.replace(/stream-stats$/, "stream-open"), {
      method: "POST",
      headers: { "content-type": "application/json", "x-stats-key": env.STATS_KEY },
      body: JSON.stringify({ channel: env.CHANNEL, ip }),
    }).catch((error) => console.error("Could not report an open", error)),
  );
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const piece = url.pathname.match(/^\/s\/(\d+)\.ts$/);
    const seated = url.pathname === "/live.m3u8";
    const card = url.pathname === "/full.ts";
    const entry = url.pathname.match(/^\/([a-z0-9-]+)\.m3u8$/);
    if (!piece && !seated && !card && !entry) return refuse(404, "Not found");
    // env.CHANNEL is the first channel: its addresses carry no name.
    const home = env.CHANNEL;
    const channel = (entry && !seated ? entry[1] : url.searchParams.get("c")) || home;
    if (!/^[a-z0-9-]+$/.test(channel)) return refuse(404, "Not found");
    const scope = channel === home ? "" : `${channel}.`;
    const query = channel === home ? "" : `&c=${channel}`;
    env = { ...env, CHANNEL: channel };

    // Generous: a household of headsets shares one address.
    const ip = request.headers.get("cf-connecting-ip") || "unknown";
    if (env.LIMIT && !(await env.LIMIT.limit({ key: ip })).success) return refuse(429, "Slow down");
    if (!env.TOKEN_KEY) return refuse(500, "TOKEN_KEY is not set");

    const playlist = (text) => new Response(text, { headers: { ...noStore, "content-type": "application/vnd.apple.mpegurl" } });
    if (card) {
      const object = await env.LIVE.get(`${home}/full.ts`);
      return object ? new Response(object.body, { headers: { "content-type": "video/mp2t" } }) : refuse(404, "Not found");
    }
    // No seat list for a name with nothing behind it.
    if (entry && !seated && channel !== home && !(await currentBuild(env))) return refuse(404, "Not found");
    if (entry && !seated && request.method === "GET") reportOpen(env, ctx, url, ip);
    if (!piece && capacity(env)) {
      if (!seated) return playlist(await seatLink(env, scope, query));
      const id = url.searchParams.get("seat");
      if (url.searchParams.get("k") !== (await sign(env.TOKEN_KEY, `seat.${scope}${id}`, 0))) return refuse(403, "Open the channel link");
      if (!(await takeSeat(env, id))) return playlist(fullPlaylist);
    } else if (seated) {
      return refuse(404, "Not found");
    }

    const build = await currentBuild(env);
    if (!build) return refuse(502, "Pieces not uploaded yet");
    const { segments, set } = build;
    const now = Date.now() / 1000;

    if (!piece) return playlist(await livePlaylist(segments, set, env.TOKEN_KEY, now, scope, query));

    const seq = Number(piece[1]);
    const expires = Number(url.searchParams.get("e"));
    if (!(expires >= now) || url.searchParams.get("t") !== (await sign(env.TOKEN_KEY, `${scope}${seq}`, expires))) {
      return refuse(403, "Expired or invalid");
    }
    if (!inWindow(set, seq, now)) return refuse(403, "Not playing now");
    const segment = segments[place(set, seq) % segments.length];
    const object = await env.LIVE.get(`${env.CHANNEL}/${segment.name}`);
    if (!object) return refuse(404, "Not found");
    tally(env, ctx, segment.duration, now);
    return new Response(object.body, { headers: { ...noStore, "content-type": "video/mp2t" } });
  },
};
