import assert from "node:assert/strict";
import { parsePlaylist, livePlaylist } from "./worker.js";

const segments = parsePlaylist("#EXTM3U\n#EXTINF:6.0,\na.ts\n#EXTINF:6.0,\nb.ts\n#EXTINF:4.0,\nc.ts\n#EXT-X-ENDLIST\n");
assert.equal(segments.length, 3);

const at = (now) => livePlaylist(segments, "u/", now).trim().split("\n");
const sequence = (lines) => Number(lines.find((l) => l.startsWith("#EXT-X-MEDIA-SEQUENCE")).split(":")[1]);
const names = (lines) => lines.filter((l) => l.startsWith("u/"));

assert.equal(names(at(1000 * 16 + 13)).at(-1), "u/c.ts"); // clock picks the piece
assert.equal(names(at(1000 * 16 + 1)).at(-1), "u/a.ts");
assert.equal(names(at(1000 * 16)).length, 6);
assert.ok(!at(1000 * 16).includes("#EXT-X-ENDLIST"));

// Over time: numbers never go backwards, and a number always means the same piece.
const seen = new Map();
let last = -1;
for (let now = 5000; now < 5100; now += 1) {
  const lines = at(now);
  const first = sequence(lines);
  assert.ok(first >= last);
  last = first;
  names(lines).forEach((name, i) => {
    assert.equal(seen.get(first + i) ?? name, name);
    seen.set(first + i, name);
  });
}
console.log("ok");
