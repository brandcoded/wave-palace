export function LandingFooter() {
  return (
    <footer
      className="border-t py-10"
      style={{ borderColor: "var(--wp-border)" }}
    >
      <div className="mx-auto flex max-w-6xl flex-col items-center gap-6 px-6 sm:flex-row sm:justify-between">
        <p className="text-sm font-medium text-wp-white">
          Wave<span className="text-wp-violet">Palace</span>
        </p>
        <p className="text-center text-sm text-wp-muted">
          Creator-owned channels for VRChat and the web.
        </p>
        <div className="flex items-center gap-5">
          <a href="/artists" className="text-sm text-wp-muted transition hover:text-wp-white">
            For artists
          </a>
          <a href="/" className="text-sm text-wp-violet transition hover:text-wp-white">
            wavepalace.live
          </a>
        </div>
      </div>
    </footer>
  );
}
