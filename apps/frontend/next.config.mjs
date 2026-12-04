/** @type {import('next').NextConfig} */
const nextConfig = {
  // Short endless-player link: the API counts the play, then passes the player on.
  async redirects() {
    return [
      {
        source: "/:slug([a-z0-9-]+).m3u8",
        destination: "https://api.wavepalace.live/api/vrchat/play/:slug.m3u8",
        permanent: false,
      },
    ];
  },
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "picsum.photos" },
      { protocol: "https", hostname: "**" },
    ],
  },
};

export default nextConfig;
