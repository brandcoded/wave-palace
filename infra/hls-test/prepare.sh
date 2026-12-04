#!/bin/sh
# Cut the channel's current video into ~10 s pieces and upload them to R2.
# Needs ffmpeg, Node, and `npx wrangler login` done once.
set -eu
SOURCE="https://stream.wavepalace.live/muxed/channel_late_night_house/late-night-house.mp4"
BUCKET="wavepalace-live"  # private
PREFIX="late-night-house"

OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT

echo "Cutting (downloads about 500 MB; takes a few minutes)..."
ffmpeg -hide_banner -loglevel warning -stats -i "${1:-$SOURCE}" \
  -c:v libx264 -preset veryfast -b:v 2M -maxrate 2.5M -bufsize 5M \
  -force_key_frames "expr:gte(t,n_forced*10)" -sc_threshold 0 \
  -c:a aac -b:a 192k \
  -f hls -hls_time 10 -hls_playlist_type vod -hls_segment_filename "$OUT/seg%04d.ts" "$OUT/index.m3u8"

if [ -n "${DRY_RUN:-}" ]; then
  echo "Dry run: $(ls "$OUT"/seg*.ts | wc -l | tr -d ' ') pieces, not uploaded."
  exit 0
fi

put() { npx --yes wrangler@4 r2 object put "$BUCKET/$PREFIX/$1" --file "$OUT/$1" --content-type "$2" --remote >/dev/null; }
for f in "$OUT"/seg*.ts; do
  name="$(basename "$f")"
  echo "Uploading $name"
  put "$name" video/mp2t
done
put index.m3u8 application/vnd.apple.mpegurl  # last, so it never lists a missing piece
echo "Done."
