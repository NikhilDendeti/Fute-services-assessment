import Link from "next/link";
import type { ReactNode } from "react";
import { LogoMark } from "@/components/Logo";
import { CtaLink } from "./CtaLink";
import { FAQ, PROBLEMS, REPO_URL, ROLES, STEPS, TENANT_POINTS, TRUST } from "./content";
import { Reveal } from "./Reveal";

function SectionHead({ eyebrow, title, children, light = false }: { eyebrow: string; title: string; children?: ReactNode; light?: boolean }) {
  return (
    <div className="mb-10 max-w-2xl">
      <p className="eyebrow">{eyebrow}</p>
      <h2 className={`display mt-2 text-3xl md:text-4xl ${light ? "text-paper" : ""}`}>{title}</h2>
      {children && <p className={`mt-3 text-base leading-relaxed ${light ? "text-sand" : "text-smoke"}`}>{children}</p>}
    </div>
  );
}

export function ProblemStrip() {
  return (
    <section className="border-b border-sand">
      <div className="mx-auto max-w-6xl px-4 py-16 md:py-20">
        <SectionHead eyebrow="The problem" title="Briefs change. Teams find out late." />
        <div className="grid gap-px bg-sand md:grid-cols-3">
          {PROBLEMS.map((p, i) => (
            <Reveal key={p.title} delay={i * 80} className="bg-paper p-6">
              <h3 className="display text-xl">{p.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-smoke">{p.body}</p>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Steps() {
  return (
    <section id="how" className="scroll-mt-16 border-b border-sand">
      <div className="mx-auto max-w-6xl px-4 py-16 md:py-24">
        <SectionHead eyebrow="How it works" title="Four steps from a revised brief to an aligned team." />
        <ol className="grid gap-px bg-sand sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s, i) => (
            <li key={s.n} className="bg-paper">
              <Reveal delay={i * 90} className="flex h-full flex-col p-6">
                <span className="text-xs font-semibold tracking-[0.2em] text-fute">{s.n}</span>
                <h3 className="display mt-2 text-2xl">{s.title}</h3>
                <p className="mt-2 flex-1 text-sm leading-relaxed text-smoke">{s.body}</p>
                <p className="mt-5 border-t border-sand pt-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink">{s.detail}</p>
              </Reveal>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

export function TrustGrid() {
  return (
    <section id="trust" className="scroll-mt-16 bg-ink text-paper">
      <div className="mx-auto max-w-6xl px-4 py-16 md:py-24">
        <SectionHead eyebrow="Trust" title="AI proposes. People approve." light>
          The AI is a fast first reader, not the decision-maker. Every output is checked, and nothing changes the approved project until a person says so.
        </SectionHead>
        <ul className="grid gap-px bg-white/15 sm:grid-cols-2 lg:grid-cols-3">
          {TRUST.map((t, i) => (
            <li key={t.title} className="bg-ink">
              <Reveal delay={i * 70} className="h-full p-6">
                <span aria-hidden className="text-fute">
                  ✓
                </span>
                <h3 className="display mt-2 text-xl text-paper">{t.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-sand">{t.body}</p>
              </Reveal>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function RolesGrid() {
  return (
    <section className="border-b border-sand">
      <div className="mx-auto max-w-6xl px-4 py-16 md:py-24">
        <SectionHead eyebrow="Who sees what" title="Everyone gets the part that matters to them." />
        <div className="grid gap-px bg-sand sm:grid-cols-2 lg:grid-cols-4">
          {ROLES.map((r, i) => (
            <Reveal key={r.role} delay={i * 80} className="bg-paper p-6">
              <p className="eyebrow">{r.role}</p>
              <p className="mt-3 text-sm leading-relaxed">{r.sees}</p>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

export function TenantsSection() {
  return (
    <section className="border-b border-sand bg-surface">
      <div className="mx-auto grid max-w-6xl gap-12 px-4 py-16 md:py-24 lg:grid-cols-[1fr_1.4fr]">
        <SectionHead eyebrow="Built for many organisations" title="One product. Each client fully separate.">
          Alpha and Beta share the same code and never share data. Adding the next client takes a file, not a project.
        </SectionHead>
        <dl className="grid gap-x-8 gap-y-6 sm:grid-cols-2">
          {TENANT_POINTS.map((t, i) => (
            <Reveal key={t.title} delay={i * 70}>
              <dt className="display text-lg">{t.title}</dt>
              <dd className="mt-1 text-sm leading-relaxed text-smoke">{t.body}</dd>
            </Reveal>
          ))}
        </dl>
      </div>
    </section>
  );
}

export function Faq() {
  return (
    <section id="faq" className="scroll-mt-16 border-b border-sand">
      <div className="mx-auto max-w-3xl px-4 py-16 md:py-24">
        <SectionHead eyebrow="Questions" title="Plain answers." />
        <div className="divide-y divide-sand border-y border-sand">
          {FAQ.map((f) => (
            <details key={f.q} className="group py-4">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-base font-medium">
                {f.q}
                <span aria-hidden className="text-fute transition group-open:rotate-45">
                  ＋
                </span>
              </summary>
              <p className="mt-3 text-sm leading-relaxed text-smoke">{f.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  );
}

export function CtaBand() {
  return (
    <section className="bg-ink text-paper">
      <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-4 py-16 md:flex-row md:items-center md:justify-between md:py-20">
        <div>
          <p className="eyebrow">Ready when you are</p>
          <h2 className="display mt-2 text-3xl text-paper md:text-5xl">Keep one approved vision.</h2>
          <p className="mt-3 max-w-lg text-sand">Sign in to the sample organisations and run the whole flow yourself.</p>
        </div>
        <CtaLink variant="light" />
      </div>
    </section>
  );
}

// Submission: FUTÉ Project Change Desk practical assessment, built and submitted by Nikhil Dendeti.
const SUBMITTED_BY = "Nikhil Dendeti";

export function LandingFooter() {
  return (
    <footer className="border-t border-white/15 bg-ink text-sand">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-[11px] uppercase tracking-[0.16em]">
        <span className="flex items-center gap-3">
          <LogoMark size={20} variant="paper" /> Briefline · assessment build · synthetic data only
        </span>
        <span>
          Submission by <strong className="font-semibold text-white">{SUBMITTED_BY}</strong>
        </span>
        <span className="flex gap-6">
          <Link href="/login" className="hover:text-white">
            Sign in
          </Link>
          <a href={REPO_URL} target="_blank" rel="noreferrer" className="hover:text-white">
            Source on GitHub
          </a>
        </span>
      </div>
    </footer>
  );
}
