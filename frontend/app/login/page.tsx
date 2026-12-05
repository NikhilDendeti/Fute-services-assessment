"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Wordmark } from "@/components/Logo";
import { Button, ErrorBox, Eyebrow, Field, Spinner, inputClass } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { DemoAccount } from "@/lib/types";

const ROLE_NOTE: Record<string, string> = {
  designer: "Uploads briefs, runs AI",
  reviewer: "Approves or rejects",
  marketing: "Sees approved changes",
  sales: "Sees approved changes",
  org_admin: "Settings, roles, audit",
};

export default function LoginPage() {
  const { me, loading, login, loginDemo } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState<DemoAccount[]>([]);
  const [opening, setOpening] = useState<string | null>(null);

  useEffect(() => {
    // Only returns accounts when the server has demo sign-in switched on; failures just hide the cards.
    api
      .get<{ enabled: boolean; accounts: DemoAccount[] }>("/auth/demo-accounts")
      .then((r) => setDemo(r.enabled ? r.accounts : []))
      .catch(() => setDemo([]));
  }, []);

  async function openDemo(email: string) {
    setOpening(email);
    setError(null);
    try {
      await loginDemo(email);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setOpening(null);
    }
  }

  useEffect(() => {
    if (!loading && me?.current) router.replace("/dashboard");
  }, [loading, me, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="grid flex-1 md:grid-cols-2">
      <section className="flex flex-col justify-between bg-ink px-8 py-10 text-paper md:px-14 md:py-14">
        <div>
          <Link href="/" aria-label="Briefline home">
            <Wordmark size={28} variant="paper" />
          </Link>
          <h1 className="display mt-6 text-4xl text-paper md:text-6xl">
            One approved brief.
            <br />
            <span className="text-fute">Every team aligned.</span>
          </h1>
          <p className="mt-6 max-w-md text-base leading-relaxed text-sand">
            When a project brief changes, design, marketing and sales see exactly what moved and what it means for them. Only
            approved changes become current.
          </p>
        </div>
        <ol className="mt-12 grid max-w-md gap-3 text-sm text-sand">
          {["Design uploads the revised brief", "AI finds what changed, with evidence", "A reviewer approves each change", "Marketing and sales are alerted"].map(
            (step, i) => (
              <li key={step} className="flex gap-4 border-t border-white/15 pt-3">
                <span className="text-xs font-semibold tracking-[0.2em] text-fute">0{i + 1}</span>
                <span>{step}</span>
              </li>
            ),
          )}
        </ol>
      </section>

      <section className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <Link href="/" className="mb-8 inline-block text-[11px] font-semibold uppercase tracking-[0.16em] text-smoke hover:text-ink">
            ← Back to home
          </Link>
          <Eyebrow>Sign in</Eyebrow>
          <h2 className="display mb-6 mt-1 text-3xl">Welcome back</h2>
          <ErrorBox message={error} />
          <form onSubmit={onSubmit} className="space-y-4">
            <Field label="Email">
              <input type="email" required autoComplete="username" className={inputClass} value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Password">
              <input
                type="password"
                required
                autoComplete="current-password"
                className={inputClass}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </Field>
            <Button type="submit" disabled={busy} className="w-full py-3">
              {busy ? (
                <>
                  <Spinner /> Signing in
                </>
              ) : (
                "Sign in"
              )}
            </Button>
          </form>
          {demo.length > 0 && (
            <div className="mt-8" aria-label="Demo accounts">
              <p className="mb-3 border-t border-sand pt-4 text-[11px] font-semibold uppercase tracking-[0.16em] text-smoke">
                Or try a demo account: one click signs you in
              </p>
              {[...new Set(demo.map((d) => d.org))].map((org) => (
                <div key={org} className="mb-4">
                  <p className="mb-2 text-xs text-smoke">{demo.find((d) => d.org === org)?.org_name}</p>
                  <div className="grid grid-cols-2 gap-2">
                    {demo
                      .filter((d) => d.org === org)
                      .map((d) => (
                        <button
                          key={d.email}
                          type="button"
                          disabled={opening !== null || busy}
                          onClick={() => openDemo(d.email)}
                          aria-label={`Sign in as ${d.org_name} ${d.role_name}`}
                          className="border border-sand bg-white p-3 text-left hover:border-ink disabled:opacity-60"
                        >
                          <span className="flex items-center gap-2 text-sm font-semibold">
                            {opening === d.email && <Spinner />}
                            {d.role_name}
                          </span>
                          <span className="mt-0.5 block text-xs text-smoke">{ROLE_NOTE[d.role] ?? d.email}</span>
                        </button>
                      ))}
                  </div>
                </div>
              ))}
              <p className="text-xs text-smoke">Demo accounts hold synthetic data only.</p>
            </div>
          )}
          <p className="mt-6 text-xs leading-relaxed text-smoke">
            Access is limited to your organisation. You will only see your own projects.
          </p>
        </div>
      </section>
    </main>
  );
}
