"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Music2, Users, Settings, LogOut, Menu, X, AlertTriangle, BarChart2, ExternalLink, Hash, Home, Inbox } from "lucide-react";
import { AdminAuthProvider, useAdminAuth } from "@/features/admin/lib/adminAuth";

// Five areas; related pages sit side by side as tabs instead of separate menu items.
const NAV: {
  label: string;
  icon: typeof Users;
  tabs: { href: string; label: string; adminOnly?: boolean }[];
}[] = [
  {
    label: "Review",
    icon: Inbox,
    tabs: [
      { href: "/admin/submissions", label: "Channel proposals" },
      { href: "/admin/artist-songs", label: "Artist songs" },
      { href: "/admin/takedowns", label: "Takedowns" },
    ],
  },
  { label: "Channels", icon: Music2, tabs: [{ href: "/admin/channels", label: "Channels" }] },
  { label: "Follow codes", icon: Hash, tabs: [{ href: "/admin/codes", label: "Follow codes" }] },
  {
    label: "Insights",
    icon: BarChart2,
    tabs: [
      { href: "/admin/analytics", label: "Overview" },
      { href: "/admin/reports", label: "Listening reports" },
    ],
  },
  {
    label: "Settings",
    icon: Settings,
    tabs: [
      { href: "/admin/options", label: "Options" },
      { href: "/admin/video-builds", label: "Video builds", adminOnly: true },
      { href: "/admin/users", label: "Users", adminOnly: true },
    ],
  },
];

function NavLinks({ pathname, onClick }: { pathname: string; onClick?: () => void }) {
  return (
    <>
      {NAV.map(({ label, icon: Icon, tabs }) => {
        const active = tabs.some((t) => pathname.startsWith(t.href));
        return (
          <Link
            key={label}
            href={tabs[0].href}
            onClick={onClick}
            aria-current={active ? "page" : undefined}
            className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
              active
                ? "bg-white/10 text-white"
                : "text-white/50 hover:bg-white/5 hover:text-white"
            }`}
          >
            <Icon className="h-4 w-4 shrink-0" />
            {label}
          </Link>
        );
      })}
    </>
  );
}

function SectionTabs({ pathname, userRoles }: { pathname: string; userRoles: string[] }) {
  const section = NAV.find((n) => n.tabs.some((t) => pathname.startsWith(t.href)));
  const tabs = section?.tabs.filter((t) => !t.adminOnly || userRoles.includes("admin")) ?? [];
  if (tabs.length < 2) return null;
  return (
    <nav aria-label={`${section!.label} pages`} className="mb-6 flex gap-1 overflow-x-auto border-b border-white/10">
      {tabs.map((t) => {
        const active = pathname.startsWith(t.href);
        return (
          <Link
            key={t.href}
            href={t.href}
            aria-current={active ? "page" : undefined}
            className={`-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition ${
              active ? "border-wave-400 text-white" : "border-transparent text-white/50 hover:text-white"
            }`}
          >
            {t.label}
          </Link>
        );
      })}
    </nav>
  );
}

function AdminShell({ children }: { children: React.ReactNode }) {
  const { checked, authed, seedMode, roles, displayName, logout } = useAdminAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Staff = admin or music director. Listeners (and channel owners with no staff
  // role) must not see the admin area — send them to their dashboard.
  const isStaff = roles.includes("admin") || roles.includes("music_director");
  const onLogin = pathname === "/admin/login";

  useEffect(() => { setDrawerOpen(false); }, [pathname]);

  // Redirect authed-but-non-staff users to their dashboard. The backend already
  // 403s every /api/admin/* call for them; this stops the admin UI from
  // rendering at all (no empty/broken shell via a direct link).
  useEffect(() => {
    if (checked && authed && !isStaff && !onLogin) {
      router.replace("/home");
    }
  }, [checked, authed, isStaff, onLogin, router]);

  if (!checked) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <span className="text-white/40 text-sm">Checking session…</span>
      </div>
    );
  }

  if (!authed && !onLogin) return null;
  if (!authed) return <>{children}</>;

  // Authed but not staff → render nothing while the redirect to /home runs.
  if (!isStaff && !onLogin) return null;

  return (
    <div className="flex min-h-screen">
      {/* Desktop sidebar */}
      <aside className="hidden lg:flex w-56 shrink-0 flex-col border-r border-white/10 bg-black/60 px-3 py-6">
        <p className="mb-6 px-3 text-xs font-bold uppercase tracking-widest text-white/30">
          WavePalace Admin
        </p>
        <nav className="flex flex-col gap-1">
          <NavLinks pathname={pathname} />
        </nav>
        <div className="mt-auto flex flex-col gap-1 px-3">
          {displayName && (
            <p className="text-xs text-white/30 truncate">{displayName}</p>
          )}
          <Link
            href="/"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 py-2 text-xs text-white/30 hover:text-white/60 transition"
          >
            <ExternalLink className="h-3.5 w-3.5" /> Back to site
          </Link>
          <button
            onClick={logout}
            className="flex items-center gap-2 py-2 text-xs text-white/30 hover:text-white/60 transition"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </button>
        </div>
      </aside>

      {/* Mobile top bar */}
      <div className="fixed inset-x-0 top-0 z-40 flex items-center justify-between border-b border-white/10 bg-black/80 px-4 pb-3 pt-[calc(0.75rem+env(safe-area-inset-top))] backdrop-blur-sm lg:hidden">
        <p className="text-xs font-bold uppercase tracking-widest text-white/40">
          WavePalace Admin
        </p>
        <div className="flex items-center gap-1">
          <Link
            href="/"
            target="_blank"
            rel="noopener noreferrer"
            aria-label="Back to site"
            className="flex h-9 w-9 items-center justify-center rounded-lg text-white/40 hover:bg-white/10 hover:text-white transition"
          >
            <Home className="h-4 w-4" />
          </Link>
          <button
            onClick={() => setDrawerOpen(true)}
            aria-label="Open navigation"
            className="flex h-9 w-9 items-center justify-center rounded-lg text-white/60 hover:bg-white/10 hover:text-white transition"
          >
            <Menu className="h-5 w-5" />
          </button>
        </div>
      </div>

      {/* Mobile drawer overlay */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-black/60"
            onClick={() => setDrawerOpen(false)}
          />
          <aside className="absolute inset-y-0 left-0 flex w-64 flex-col border-r border-white/10 bg-black/95 px-3 pb-6 pt-[calc(1.5rem+env(safe-area-inset-top))] backdrop-blur-xl">
            <div className="mb-6 flex items-center justify-between px-3">
              <p className="text-xs font-bold uppercase tracking-widest text-white/30">
                WavePalace Admin
              </p>
              <button
                onClick={() => setDrawerOpen(false)}
                className="text-white/40 hover:text-white transition"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <nav className="flex flex-col gap-1">
              <NavLinks pathname={pathname} onClick={() => setDrawerOpen(false)} />
            </nav>
            <div className="mt-auto flex flex-col gap-1 px-3">
              {displayName && (
                <p className="text-xs text-white/30 truncate">{displayName}</p>
              )}
              <Link
                href="/"
                onClick={() => setDrawerOpen(false)}
                className="flex items-center gap-2 py-2 text-xs text-white/30 hover:text-white/60 transition"
              >
                <ExternalLink className="h-3.5 w-3.5" /> Back to site
              </Link>
              <button
                onClick={() => { setDrawerOpen(false); logout(); }}
                className="flex items-center gap-2 py-2 text-xs text-white/30 hover:text-white/60 transition"
              >
                <LogOut className="h-3.5 w-3.5" /> Sign out
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main content */}
      <main className="min-w-0 flex-1 p-4 pt-[calc(4rem+env(safe-area-inset-top))] lg:p-8">
        {seedMode && (
          <div className="mb-6 flex items-start gap-3 rounded-xl border border-amber-400/30 bg-amber-400/10 p-4">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" />
            <div className="text-sm">
              <p className="font-semibold text-amber-200">
                No database connected — changes are temporary
              </p>
              <p className="mt-0.5 text-amber-100/80">
                The backend is running in seed mode (<code className="text-amber-200">MONGODB_URI</code> not set).
                Channels, codes, options, and follows live in memory and are <strong>lost on every
                restart or redeploy</strong>. Set <code className="text-amber-200">MONGODB_URI</code> on
                the backend to persist admin data.
              </p>
            </div>
          </div>
        )}
        <SectionTabs pathname={pathname} userRoles={roles} />
        {children}
      </main>
    </div>
  );
}

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <AdminAuthProvider>
      <AdminShell>{children}</AdminShell>
    </AdminAuthProvider>
  );
}
