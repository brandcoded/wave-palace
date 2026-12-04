# "Pretend live" test — Late Night House

One-channel trial of an endless link without a streaming server. It does not
touch the app or the current VR link.

Run from this folder:

1. `npx wrangler@4 login`
2. `./prepare.sh` — cuts the current video and uploads the pieces to R2
3. `npx wrangler@4 deploy` — prints a `…workers.dev` address
4. Play `<that address>/late-night-house.m3u8` in VRChat (AVPro player,
   "Allow Untrusted URLs" on)

Check: it starts; two people see the same moment; it survives the restart at
about 15 minutes; Quest works.

The pieces are a snapshot: rebuilding the channel video does not update them.
To refresh, change `v1` to `v2` in both `prepare.sh` and `wrangler.toml`, then
repeat steps 2 and 3.

Remove: `npx wrangler@4 delete`, then delete `hls-test/` in the R2 bucket.
