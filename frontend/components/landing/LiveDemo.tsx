"use client";

import { useEffect, useRef, useState } from "react";
import { Badge, Button, Spinner } from "@/components/ui";
import { DEMO_CHANGES, DEMO_FIELDS, type DemoChange } from "./content";

type Decision = "pending" | "approved" | "rejected";
type Stage = "idle" | "reading" | "done";
type DemoAlert = { id: string; department: string; text: string };

const field = (key: string) => DEMO_FIELDS.find((f) => f.key === key)!;

function Brief({ version, highlight }: { version: "v1" | "v2"; highlight: boolean }) {
  return (
    <div className="border border-sand bg-surface p-4">
      <p className="eyebrow" style={{ color: "var(--smoke)" }}>
        Version {version === "v1" ? "1" : "2"} · alpha_project_a_{version}.txt
      </p>
      <dl className="mt-3 space-y-1.5 text-sm">
        {DEMO_FIELDS.map((f) => {
          const changed = f.v1 !== f.v2;
          return (
            <div key={f.key} className="flex gap-3">
              <dt className="w-40 shrink-0 text-smoke">{f.label}</dt>
              <dd className={highlight && changed ? "bg-amber-100 px-1 font-medium" : ""}>{version === "v1" ? f.v1 : f.v2}</dd>
            </div>
          );
        })}
      </dl>
    </div>
  );
}

export function LiveDemo() {
  const [stage, setStage] = useState<Stage>("idle");
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [alerts, setAlerts] = useState<DemoAlert[]>([]);
  const [announce, setAnnounce] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  function compare() {
    setStage("reading");
    setAnnounce("Reading both briefs.");
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    timer.current = setTimeout(() => {
      setDecisions(Object.fromEntries(DEMO_CHANGES.map((c) => [c.id, "pending" as Decision])));
      setStage("done");
      setAnnounce("3 changes found. Apartment mix is unchanged and was not reported.");
    }, reduce ? 0 : 1400);
  }

  function decide(change: DemoChange, decision: Decision) {
    const f = field(change.fieldKey);
    setDecisions((d) => ({ ...d, [change.id]: decision }));
    if (decision === "approved") {
      setAlerts((a) => [
        ...change.departments.map((d) => ({ id: `${change.id}-${d.name}`, department: d.name, text: `${f.label}: ${f.v1} → ${f.v2}. ${d.action}` })),
        ...a,
      ]);
      setAnnounce(`${f.label} approved. ${change.departments.map((d) => d.name).join(" and ")} alerted.`);
    } else {
      setAnnounce(`${f.label} rejected. It will not become current.`);
    }
  }

  function reset() {
    if (timer.current) clearTimeout(timer.current);
    setStage("idle");
    setDecisions({});
    setAlerts([]);
    setAnnounce("Demo reset.");
  }

  const approved = (key: string) => decisions[DEMO_CHANGES.find((c) => c.fieldKey === key)?.id ?? ""] === "approved";
  const decidedCount = Object.values(decisions).filter((d) => d !== "pending").length;

  return (
    <div>
      <div className="grid gap-4 md:grid-cols-2">
        <Brief version="v1" highlight={false} />
        <Brief version="v2" highlight={stage === "done"} />
      </div>

      <div className="my-5 flex flex-wrap items-center gap-3">
        <Button onClick={compare} disabled={stage !== "idle"} className="px-5 py-3">
          {stage === "reading" ? (
            <>
              <Spinner /> Reading both briefs
            </>
          ) : (
            "Compare v1 → v2"
          )}
        </Button>
        {stage !== "idle" && (
          <Button variant="ghost" onClick={reset}>
            Reset demo
          </Button>
        )}
        <span className="text-xs text-smoke">Scripted demo using the sample briefs. The real app runs the same flow with a live AI.</span>
      </div>

      <p className="sr-only" role="status" aria-live="polite">
        {announce}
      </p>

      {stage === "done" && (
        <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
          <div className="space-y-4">
            {DEMO_CHANGES.map((c) => {
              const f = field(c.fieldKey);
              const d = decisions[c.id];
              return (
                <article key={c.id} className="slide-in border border-sand bg-surface p-5">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="purple">A</Badge>
                    <Badge tone={d === "approved" ? "green" : d === "rejected" ? "red" : "amber"}>{d}</Badge>
                  </div>
                  <h3 className="display mt-2 text-xl">{f.label}</h3>
                  <div className="mt-1 flex flex-wrap items-baseline gap-3">
                    <span className="text-smoke line-through decoration-fute/50">{f.v1}</span>
                    <span aria-hidden className="text-fute">
                      →
                    </span>
                    <span className="display text-xl">{f.v2}</span>
                  </div>
                  <p className="mt-2 text-xs text-green-800">✓ Verified against both versions of the brief</p>
                  <details className="mt-2 text-xs">
                    <summary className="cursor-pointer font-semibold uppercase tracking-[0.14em] text-smoke hover:text-ink">Show evidence ＋</summary>
                    <div className="mt-2 grid gap-2 sm:grid-cols-2">
                      <div className="border-l-2 border-sand bg-paper px-3 py-2">
                        <b className="block uppercase tracking-[0.14em] text-smoke">Previous version</b>
                        <q>
                          {f.label}: {f.v1}
                        </q>
                      </div>
                      <div className="border-l-2 border-sand bg-paper px-3 py-2">
                        <b className="block uppercase tracking-[0.14em] text-smoke">New version</b>
                        <q>
                          {f.label}: {f.v2}
                        </q>
                      </div>
                    </div>
                  </details>
                  <ul className="mt-3 divide-y divide-sand border-y border-sand text-sm">
                    {c.departments.map((dep) => (
                      <li key={dep.name} className="flex gap-4 py-1.5">
                        <span className="w-24 shrink-0 text-[11px] font-semibold uppercase tracking-[0.14em]">{dep.name}</span>
                        <span>{dep.action}</span>
                      </li>
                    ))}
                  </ul>
                  {d === "pending" && (
                    <div className="mt-3 flex gap-2">
                      <Button onClick={() => decide(c, "approved")}>Approve</Button>
                      <Button variant="danger" onClick={() => decide(c, "rejected")}>
                        Reject
                      </Button>
                    </div>
                  )}
                </article>
              );
            })}
            <p className="border border-dashed border-sand px-4 py-3 text-sm text-smoke">
              <b className="text-ink">Apartment mix</b> is unchanged (“2 and 3 BHK” in both versions), so it is not reported. The AI doesn’t invent changes.
            </p>
          </div>

          <aside className="space-y-4">
            <div className="slide-in border border-sand bg-surface p-5">
              <p className="eyebrow">Approved vision</p>
              <dl className="mt-3 divide-y divide-sand text-sm">
                {DEMO_FIELDS.map((f) => {
                  const live = approved(f.key);
                  return (
                    <div key={f.key} className="flex items-baseline gap-3 py-2">
                      <dt className="w-32 shrink-0 text-smoke">{f.label}</dt>
                      <dd className={`flex-1 font-medium ${live ? "text-green-800" : ""}`}>{live ? f.v2 : f.v1}</dd>
                      {live && <Badge tone="green">updated</Badge>}
                    </div>
                  );
                })}
              </dl>
              <p className="mt-3 text-xs text-smoke">Only approved changes update this view.</p>
            </div>

            <div className="border border-sand bg-surface p-5">
              <p className="eyebrow">Team alerts</p>
              {alerts.length === 0 ? (
                <p className="mt-3 text-sm text-smoke">Approve a change to alert the teams it affects.</p>
              ) : (
                <ul className="mt-3 space-y-3">
                  {alerts.map((a) => (
                    <li key={a.id} className="slide-in border-l-4 border-fute bg-paper px-3 py-2 text-sm">
                      <b className="text-[11px] uppercase tracking-[0.14em]">{a.department}</b>
                      <p className="mt-0.5 text-smoke">{a.text}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            {decidedCount === DEMO_CHANGES.length && (
              <p className="slide-in text-sm text-smoke">All changes decided. That’s the whole loop. Reset to try a different outcome.</p>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
