import assert from "node:assert/strict";
import worker, { position, Seats, sequenceAt } from "./worker.js";

const makeIndex = (n, v) => "#EXTM3U\n" + Array.from({ length: n }, (_, i) => `#EXTINF:${i === n - 1 ? 5.333 : 10},\n${v}/seg${i}.ts\n`).join("");
let index = makeIndex(20, "r1");
let uploaded = new Date(999_000_000);
let state = null;
const env = {
  CHANNEL: "c",
  TOKEN_KEY: "k",
  LIVE: {
    get: async (key) => {
      if (key.endsWith("state.json")) return state && { text: async () => state };
      return key.endsWith("m3u8") ? { text: async () => index, uploaded } : { body: key };
    },
    put: async (key, value) => { state = value; },
  },
};
let clock = 1_000_000_000;
Date.now = () => clock;
const get = (path) => worker.fetch(new Request("https://x/" + path), env);

const playlist = await (await get("c.m3u8")).text();
const pieces = playlist.split("\n").filter((l) => l.startsWith("s/"));
assert.equal(pieces.length, 6);
assert.ok(!playlist.includes("r1/")); // real file names never leave the Worker

const newest = pieces.at(-1);
assert.equal((await get(newest)).status, 200);
const set = JSON.parse(state);
const seq = sequenceAt(set, clock / 1000);
const at = seq - set.base + position(set.durations, set.uploaded);
assert.equal(await (await get(newest)).text(), `c/r1/seg${at % 20}.ts`);
assert.equal((await get(newest.replace(/t=.*/, "t=00"))).status, 403); // forged
assert.equal((await get(newest.replace(/s\/\d+/, `s/${seq + 1}`))).status, 403); // reused token
assert.equal((await get(`s/${seq}.ts`)).status, 403); // unsigned
assert.equal((await get("c/index.m3u8")).status, 404);
clock += 70_000; // left the list, still inside the grace period
assert.equal((await get(newest)).status, 200);
clock += 50_000; // token still valid, but the piece has left the window
assert.equal((await get(newest)).status, 403);
clock += 20_000;
assert.equal((await get(newest)).status, 403);

// Pieces advance by their real lengths: one loop of 195.333 s is exactly 20 pieces.
const loop = [...Array(19).fill(10), 5.333];
assert.equal(position(loop, 195.333 * 7 + 0.001), 140);
assert.equal(position(loop, 195.333 * 7 + 10.001), 141);

// Rebuilds with longer and shorter loops: numbering carries straight on.
const read = async () => {
  const text = await (await get("c.m3u8")).text();
  const number = (name) => Number(text.match(new RegExp(`${name}:(\\d+)`))[1]);
  const first = number("X-MEDIA-SEQUENCE");
  const entries = text.split("#EXTINF").slice(0, -1);
  let resets = number("X-DISCONTINUITY-SEQUENCE");
  const ids = new Map(entries.map((before, i) => [first + i, (resets += before.includes("#EXT-X-DISCONTINUITY\n") ? 1 : 0)]));
  return { first, newest: first + entries.length - 1, resets: number("X-DISCONTINUITY-SEQUENCE"), ids };
};
let last = await read();
for (const [count, version] of [[20, "r1"], [11, "r2"], [31, "r3"]]) {
  let swapped = false;
  if (version !== "r1") {
    index = makeIndex(count, version);
    uploaded = new Date(clock);
    swapped = true;
    env.LIVE = { ...env.LIVE }; // drop the remembered index
  }
  for (let step = 0; step < 200; step++) {
    clock += 2_000;
    const next = await read();
    assert.ok(next.first >= last.first && next.first - last.first <= (swapped ? 2 : 1), `jump at ${version} ${step}`);
    assert.ok(next.resets >= last.resets && next.resets - last.resets <= 1, `resets at ${version} ${step}`);
    // a piece keeps its reset number from one refresh to the next, rebuilds included
    for (const [seq, id] of next.ids) if (last.ids.has(seq) && !(swapped && seq > last.newest)) assert.equal(id, last.ids.get(seq));
    if (swapped) assert.equal(JSON.parse(state).base <= last.newest + 2, true);
    swapped = false;
    last = next;
  }
}
// A failed save must not stop the music.
env.LIVE.put = async () => { throw new Error("storage down"); };
console.error = () => {};
index = makeIndex(12, "r4");
uploaded = new Date(clock);
clock += 6_000;
assert.equal((await get("c.m3u8")).status, 200);
// Audio served is reported to the app.
const posts = [];
const waits = [];
globalThis.fetch = async (url, options) => { posts.push({ url, ...options }); };
Object.assign(env, { STATS_URL: "https://app/stats", STATS_KEY: "s" });
const piece = (await (await get("c.m3u8")).text()).split("\n").filter((l) => l.startsWith("s/")).at(-1);
const served = await worker.fetch(new Request("https://x/" + piece), env, { waitUntil: (p) => waits.push(p) });
assert.equal(served.status, 200);
await Promise.all(waits);
assert.equal(posts.length, 1);
assert.equal(posts[0].headers["x-stats-key"], "s");
assert.ok(JSON.parse(posts[0].body).seconds > 0);
// Seats: the shared link gives each player its own address, up to the limit.
const list = new Seats();
Object.assign(env, { MAX_SEATS: "2", SEATS: { idFromName: (n) => n, get: () => ({ fetch: (url, options) => list.fetch(new Request(url, options)) }) } });
const join = async () => (await (await get("c.m3u8")).text()).split("\n").find((l) => l.startsWith("live.m3u8"));
const [one, two, three] = [await join(), await join(), await join()];
const open = async (link) => (await get(link)).text();
assert.ok((await open(one)).includes("s/"));
assert.ok((await open(two)).includes("s/"));
assert.ok((await open(three)).includes("full.ts"));
assert.ok((await open(one)).includes("s/")); // a seat is kept
assert.equal((await get("live.m3u8?seat=made-up&k=00")).status, 403);
clock += 61_000; // everyone left
assert.ok((await open(three)).includes("s/"));
// The report carries the seat count even if this copy seated nobody itself.
clock += 30_000;
await open(one);
const later = (await open(one)).split("\n").filter((l) => l.startsWith("s/")).at(-1);
await worker.fetch(new Request("https://x/" + later), env, { waitUntil: (p) => waits.push(p) });
await Promise.all(waits);
assert.ok(JSON.parse(posts.at(-1).body).seats_taken >= 1);
// A second channel: its own pieces, and its tokens do not open the first one.
Object.assign(env, { MAX_SEATS: "0" });
const other = (await (await get("d.m3u8")).text()).split("\n").filter((l) => l.startsWith("s/")).at(-1);
assert.ok(other.includes("&c=d"));
assert.match(await (await get(other)).text(), /^d\//);
assert.equal((await get(other.replace("&c=d", ""))).status, 403);
console.log("ok");

// A listed piece keeps the same address on every refresh (Safari needs this).
{
  const { livePlaylist, nextSet } = await import("./worker.js");
  const assert = (await import("node:assert")).strict;
  const segments = Array.from({ length: 20 }, (_, i) => ({ name: `s${i}.ts`, duration: 10 }));
  const set = nextSet(null, segments.map((s) => s.duration), 1000);
  const uris = async (t) => (await livePlaylist(segments, set, "k", t)).split("\n").filter((l) => l.startsWith("s/"));
  const before = await uris(2003);
  for (const later of [2004.5, 2011, 2033]) {
    for (const uri of await uris(later)) {
      const same = before.find((u) => u.split("?")[0] === uri.split("?")[0]);
      if (same) assert.equal(uri, same);
    }
  }
  const expiry = Number(new URL(before.at(-1), "https://x/").searchParams.get("e"));
  assert.ok(expiry >= 2003 + 100 && expiry <= 2003 + 130);
  console.log("stable addresses ok");
}
