import { buttonClass } from "@/lib/buttonClass";
import { CtaLink } from "./CtaLink";

function FacadeLines() {
  // Original abstract facade drawing: a quiet architectural backdrop, no stock imagery.
  const rows = Array.from({ length: 9 });
  const cols = Array.from({ length: 5 });
  return (
    <svg aria-hidden viewBox="0 0 400 520" className="pointer-events-none absolute -right-10 top-0 hidden h-full w-auto text-sand opacity-70 lg:block" fill="none" stroke="currentColor" strokeWidth="1">
      <rect x="40" y="40" width="320" height="460" />
      <path d="M40 120h320M40 40l160-30 160 30" />
      {rows.map((_, r) =>
        cols.map((__, c) => (
          <rect key={`${r}-${c}`} x={60 + c * 62} y={140 + r * 38} width="42" height="24" strokeOpacity={0.55 + ((r + c) % 3) * 0.15} />
        )),
      )}
      <path d="M170 500v-60h60v60" />
    </svg>
  );
}

function HeroCard() {
  return (
    <div className="relative border border-sand bg-surface shadow-[12px_12px_0_0_var(--sand)]" aria-label="Example of a detected change">
      <div className="p-5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="border border-ink bg-sand/40 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.14em]">A</span>
          <span className="border border-sand px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-smoke">modified</span>
          <span className="border border-amber-600/50 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-amber-900">pending</span>
        </div>
        <p className="display mt-3 text-2xl">Entrance facade</p>
        <div className="mt-2 flex flex-wrap items-baseline gap-3">
          <span className="text-base text-smoke line-through decoration-fute/50">limestone</span>
          <span aria-hidden className="text-fute">
            →
          </span>
          <span className="display text-2xl">terracotta</span>
        </div>
        <p className="mt-3 flex items-center gap-2 text-xs text-green-800">
          <span aria-hidden>✓</span> Verified against both versions of the brief
        </p>
        <p className="eyebrow mb-1 mt-5" style={{ color: "var(--smoke)" }}>
          Who needs to act
        </p>
        <ul className="divide-y divide-sand border-y border-sand text-sm">
          <li className="flex gap-4 py-2">
            <span className="w-24 shrink-0 text-[11px] font-semibold uppercase tracking-[0.14em]">Design</span>
            <span>Update elevations and material boards.</span>
          </li>
          <li className="flex gap-4 py-2">
            <span className="w-24 shrink-0 text-[11px] font-semibold uppercase tracking-[0.14em]">Marketing</span>
            <span>Replace facade renders in the brochure.</span>
          </li>
        </ul>
      </div>
      <div className="flex gap-2 border-t border-sand bg-paper px-5 py-3">
        <span className="bg-ink px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-white">Approve</span>
        <span className="border border-fute px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-fute">Reject</span>
      </div>
    </div>
  );
}

export function Hero() {
  return (
    <section className="relative overflow-hidden border-b border-sand">
      <FacadeLines />
      <div className="relative mx-auto grid max-w-6xl items-center gap-14 px-4 py-16 md:py-24 lg:grid-cols-[1.15fr_1fr]">
        <div>
          <p className="eyebrow">Project Change Desk</p>
          <h1 className="display mt-4 text-[clamp(2.5rem,6vw,4.75rem)]">
            When the brief changes, every team knows.
            <br />
            <span className="text-fute">Once it’s approved.</span>
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-smoke">
            Upload the revised project brief. AI finds exactly what changed, with evidence. A reviewer approves. Design, marketing and sales
            see what it means for them.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <CtaLink />
            <a href="#try" className={buttonClass("secondary", "px-5 py-3")}>
              Try the demo ↓
            </a>
          </div>
          <p className="mt-4 text-xs text-smoke">Sample project: Cedar Heights (fictional). No sign-in needed for the demo.</p>
        </div>
        <HeroCard />
      </div>
    </section>
  );
}
