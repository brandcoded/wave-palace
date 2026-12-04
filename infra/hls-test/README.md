# "Pretend live" test — Late Night House

An endless link without a streaming server. Live-only: the pieces are in a
private bucket, and the Worker serves just the few playing now under signed
addresses that expire. This deters bulk download; it cannot stop recording.

Setup, from this folder:

1. `npx wrangler@4 r2 bucket create wavepalace-live` — leave public access off
2. `npx wrangler@4 deploy`
3. `openssl rand -hex 32 | npx wrangler@4 secret put TOKEN_KEY`
4. `./prepare.sh` — first set of pieces
5. On the API server set `R2_LIVE_BUCKET_NAME=wavepalace-live`, and give its R2
   token access to that bucket, so rebuilds update the pieces
6. Delete the old public `hls-test/` folder in `wavepalace-media`

7. Player counts: set one long random value as `STATS_KEY` in both places —
   `npx wrangler@4 secret put STATS_KEY` and the API server's environment

8. "Room full" card: `npx wrangler@4 r2 object put wavepalace-live/late-night-house/full.ts --file full.ts --content-type video/mp2t --remote`.
   The limit is `MAX_SEATS` in `wrangler.toml`.

Link: `wavepalace.live/late-night-house.m3u8`

Not covered: the MP4 link and the track files are still public downloads.
