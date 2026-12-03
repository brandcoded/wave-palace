import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 px-6 text-center">
      <h1 className="text-2xl font-semibold text-white">Page not found</h1>
      <p className="text-sm text-white/50">That page doesn’t exist or has moved.</p>
      <Link href="/" className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm text-white/80 hover:bg-white/10">
        Browse channels
      </Link>
    </main>
  );
}
