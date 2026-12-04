import assert from "node:assert/strict";
import worker, { parsePlaylist, currentSequence } from "./worker.js";

const index = "#EXTM3U\n" + Array.from({ length: 20 }, (_, i) => `#EXTINF:6.0,\nr1/seg${i}.ts\n`).join("");
const env = {
  CHANNEL: "c",
  TOKEN_KEY: "k",
  LIVE: { get: async (key) => (key.endsWith("m3u8") ? { text: async () => index } : { body: key }) },
};
let clock = 1_000_000_000;
Date.now = () => clock;
const get = (path) => worker.fetch(new Request("https://x/" + path), env);

const playlist = await (await get("c.m3u8")).text();
const pieces = playlist.split("\n").filter((l) => l.startsWith("s/"));
assert.equal(pieces.length, 4);
assert.ok(!playlist.includes("r1/")); // real file names never leave the Worker

const newest = pieces.at(-1);
assert.equal((await get(newest)).status, 200);
const seq = currentSequence(parsePlaylist(index), clock / 1000);
assert.equal(await (await get(newest)).text(), `c/r1/seg${seq % 20}.ts`);
assert.equal((await get(newest.replace(/t=.*/, "t=00"))).status, 403); // forged
assert.equal((await get(newest.replace(/s\/\d+/, `s/${seq + 1}`))).status, 403); // reused token
assert.equal((await get(`s/${seq}.ts`)).status, 403); // unsigned
assert.equal((await get("c/index.m3u8")).status, 404);
clock += 40_000; // token still valid, but the piece has left the window
assert.equal((await get(newest)).status, 403);
clock += 60_000;
assert.equal((await get(newest)).status, 403);
console.log("ok");
