"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { LogoMark } from "./Logo";
import { Button } from "./ui";

type NavItem = { href: string; label: string; show: boolean };

function BellIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
      <path d="M6 9a6 6 0 1 1 12 0c0 6 2 7 2 7H4s2-1 2-7Z" />
      <path d="M10 20a2 2 0 0 0 4 0" />
    </svg>
  );
}

function AlertsBell() {
  const [unread, setUnread] = useState(0);
  const previous = useRef(0);
  const pathname = usePathname();
  useEffect(() => {
    let cancelled = false;
    const load = () =>
      api
        .get<{ unread: number }>("/alerts/unread-count")
        .then((r) => {
          if (cancelled) return;
          setUnread(r.unread);
          // tell open pages (dashboard, alerts, review) to refresh their own data when something new arrives
          if (r.unread > previous.current) window.dispatchEvent(new Event("alerts:new"));
          previous.current = r.unread;
        })
        .catch(() => {});
    load();
    // Near-real-time: poll every 10 s while the tab is visible (pausing in background tabs saves requests),
    // and refresh immediately when the user returns to the tab or the window regains focus.
    const id = setInterval(() => {
      if (document.visibilityState === "visible") load();
    }, 10000);
    const onVisible = () => document.visibilityState === "visible" && load();
    window.addEventListener("alerts:changed", load); // fired when alerts are marked read
    window.addEventListener("focus", load);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      clearInterval(id);
      window.removeEventListener("alerts:changed", load);
      window.removeEventListener("focus", load);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [pathname]);
  return (
    <Link href="/alerts" className="relative p-1.5 text-ink hover:text-brand" aria-label={`Alerts (${unread} unread)`}>
      <BellIcon />
      {unread > 0 && (
        <span className="absolute -right-0.5 -top-0.5 min-w-4 bg-fute px-1 text-center text-[10px] font-semibold leading-4 text-white">
          {unread}
        </span>
      )}
    </Link>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const { me, can, logout, switchOrg } = useAuth();
  const pathname = usePathname();
  const current = me?.current;
  if (!me || !current) return null;

  const nav: NavItem[] = [
    { href: "/dashboard", label: "Home", show: true },
    { href: "/projects", label: "Projects", show: can("project.view") },
    { href: "/review", label: "Review", show: can("change.view_pending") },
    { href: "/feed", label: "Approved", show: can("change.view_approved") },
    { href: "/alerts", label: "Alerts", show: can("alert.view") },
    { href: "/admin", label: "Admin", show: can("org.manage") || can("member.manage") || can("audit.view") },
  ];

  return (
    <div className="flex min-h-screen flex-col" style={{ ["--brand" as string]: current.org.primary_color }}>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:bg-ink focus:px-3 focus:py-2 focus:text-white"
      >
        Skip to content
      </a>
      <header className="border-b border-sand bg-paper">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 gap-y-2 px-4 py-3">
          <Link href="/dashboard" className="flex items-center gap-3">
            {current.org.logo_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={current.org.logo_url} alt="" className="h-8 w-8 object-contain" />
            ) : (
              <span aria-hidden className="h-9 w-1 bg-brand" />
            )}
            <span className="leading-tight">
              <span className="eyebrow flex items-center gap-1.5" style={{ color: "var(--smoke)" }}>
                <LogoMark size={14} /> Briefline
              </span>
              <span className="display text-xl">{current.org.display_name}</span>
            </span>
          </Link>

          <nav aria-label="Primary" className="no-scrollbar order-3 flex w-full gap-6 overflow-x-auto md:order-none md:w-auto md:flex-1">
            {nav
              .filter((n) => n.show)
              .map((n) => {
                const active = pathname === n.href || pathname.startsWith(`${n.href}/`);
                return (
                  <Link
                    key={n.href}
                    href={n.href}
                    aria-current={active ? "page" : undefined}
                    className={`whitespace-nowrap border-b-2 py-1 text-[11px] font-semibold uppercase tracking-[0.16em] transition ${
                      active ? "border-brand text-ink" : "border-transparent text-smoke hover:text-ink"
                    }`}
                  >
                    {n.label}
                  </Link>
                );
              })}
          </nav>

          <div className="ml-auto flex items-center gap-3 text-sm">
            {me.memberships.length > 1 && (
              <select
                aria-label="Organisation"
                className="border border-sand bg-white px-1.5 py-1 text-xs"
                value={current.org.slug}
                onChange={(e) => switchOrg(e.target.value)}
              >
                {me.memberships.map((m) => (
                  <option key={m.org.slug} value={m.org.slug}>
                    {m.org.name}
                  </option>
                ))}
              </select>
            )}
            {can("alert.view") && <AlertsBell />}
            <div className="hidden text-right leading-tight sm:block">
              <div className="text-sm font-medium">{me.user.full_name || me.user.email}</div>
              <div className="text-[10px] font-semibold uppercase tracking-[0.14em] text-smoke">{current.role.name}</div>
            </div>
            <Button variant="secondary" onClick={() => logout()}>
              Log out
            </Button>
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-10">
        {children}
      </main>
      <footer className="border-t border-sand py-4 text-center text-[10px] uppercase tracking-[0.18em] text-smoke">
        One approved vision · only approved changes become current
      </footer>
    </div>
  );
}
