import type { Metadata } from "next";
import { Hero } from "@/components/landing/Hero";
import { LandingNav } from "@/components/landing/LandingNav";
import { LiveDemo } from "@/components/landing/LiveDemo";
import { Reveal } from "@/components/landing/Reveal";
import { CtaBand, Faq, LandingFooter, ProblemStrip, RolesGrid, Steps, TenantsSection, TrustGrid } from "@/components/landing/Sections";
import { StickyCta } from "@/components/landing/StickyCta";

/**
 * Briefline landing page.
 * Submission for the FUTÉ Project Change Desk practical assessment by Nikhil Dendeti.
 */
export const metadata: Metadata = {
  authors: [{ name: "Nikhil Dendeti" }],
  title: { absolute: "Briefline — one approved brief, every team aligned" },
  description:
    "Upload a revised project brief. AI finds exactly what changed, with evidence. A reviewer approves, and design, marketing and sales see what it means for them.",
  openGraph: {
    title: "Briefline",
    description: "When the brief changes, every team knows. Once it’s approved.",
    type: "website",
  },
};

export default function LandingPage() {
  return (
    <>
      <LandingNav />
      <main id="main" className="flex-1">
        <Hero />
        <ProblemStrip />
        <Steps />
        <section id="try" className="scroll-mt-16 border-b border-sand bg-paper">
          <div className="mx-auto max-w-6xl px-4 py-16 md:py-24">
            <div className="mb-10 max-w-2xl">
              <p className="eyebrow">Try it</p>
              <h2 className="display mt-2 text-3xl md:text-4xl">Compare two briefs. Decide. Watch the teams get told.</h2>
              <p className="mt-3 text-base leading-relaxed text-smoke">
                This runs in your browser with the sample project, Cedar Heights. Nothing is sent anywhere.
              </p>
            </div>
            <Reveal>
              <LiveDemo />
            </Reveal>
          </div>
        </section>
        <TrustGrid />
        <RolesGrid />
        <TenantsSection />
        <Faq />
        <CtaBand />
      </main>
      <LandingFooter />
      <StickyCta />
    </>
  );
}
