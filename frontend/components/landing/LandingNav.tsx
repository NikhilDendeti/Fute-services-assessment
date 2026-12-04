import Link from "next/link";
import { CtaLink } from "./CtaLink";

const LINKS = [
  { href: "#how", label: "How it works" },
  { href: "#try", label: "Try it" },
  { href: "#trust", label: "Trust" },
  { href: "#faq", label: "FAQ" },
];

export function LandingNav() {
  return (
    <header className="sticky top-0 z-40 border-b border-sand bg-paper/90 backdrop-blur">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:bg-ink focus:px-3 focus:py-2 focus:text-white"
      >
        Skip to content
      </a>
      <div className="mx-auto flex max-w-6xl items-center gap-8 px-4 py-3">
        <Link href="/" className="flex items-center gap-3">
          <span aria-hidden className="h-8 w-1 bg-fute" />
          <span className="leading-tight">
            <span className="eyebrow block" style={{ color: "var(--smoke)" }}>
              Project
            </span>
            <span className="display text-xl">Change Desk</span>
          </span>
        </Link>
        <nav aria-label="Primary" className="hidden flex-1 gap-7 md:flex">
          {LINKS.map((l) => (
            <a
              key={l.href}
              href={l.href}
              className="border-b-2 border-transparent py-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-smoke transition hover:border-fute hover:text-ink"
            >
              {l.label}
            </a>
          ))}
        </nav>
        <div className="ml-auto">
          <CtaLink className="!px-4 !py-2" />
        </div>
      </div>
    </header>
  );
}
