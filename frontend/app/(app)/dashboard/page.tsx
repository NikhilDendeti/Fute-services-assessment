"use client";

import Link from "next/link";
import { Badge, Button, Card, Empty, Eyebrow, Loading, PageHeader, SectionTitle, fmtDate } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import type { Alert, Change, Paginated, Project } from "@/lib/types";
import { useOnNewAlerts } from "@/lib/useAlertEvents";
import { useFetch } from "@/lib/useFetch";

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

function ChangeRow({ c }: { c: Change }) {
  return (
    <li className="border-t border-sand py-3 first:border-t-0">
      <Link href={`/changes/${c.id}`} className="group block">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="purple">{c.project_code}</Badge>
          <span className="font-medium group-hover:underline">{c.field_label}</span>
          {c.is_inferred && <Badge tone="amber">check</Badge>}
        </div>
        <p className="mt-1 text-sm text-smoke">
          <span className="line-through">{c.old_value || "—"}</span> → <span className="font-medium text-ink">{c.new_value || "—"}</span>
        </p>
      </Link>
    </li>
  );
}

export default function DashboardPage() {
  const { me, can } = useAuth();
  const canReview = can("change.review");
  const pending = useFetch<Paginated<Change>>(can("change.view_pending") ? "/changes?status=pending&page_size=3" : null);
  const approved = useFetch<Paginated<Change>>(can("change.view_approved") ? "/feed?page_size=3" : null);
  const alerts = useFetch<Paginated<Alert>>(can("alert.view") ? "/alerts?unread=true&page_size=4" : null);
  const projects = useFetch<Paginated<Project>>(can("project.view") ? "/projects?page_size=6" : null);

  // refresh every card live when the bell reports a new alert (no manual reload needed)
  useOnNewAlerts(() => {
    pending.reload();
    approved.reload();
    alerts.reload();
    projects.reload();
  });

  const first = (me?.user.full_name || me?.user.email || "").split(" ")[0].split("@")[0];
  const pendingCount = pending.data?.count ?? 0;

  let lead = "Here is what changed and what it means for your team.";
  if (canReview) lead = pending.data ? (pendingCount > 0 ? `${pendingCount} change${pendingCount === 1 ? " is" : "s are"} waiting for your decision.` : "Nothing is waiting for your decision.") : "Checking the review queue…";
  else if (can("version.upload")) lead = "When a brief changes, upload the new version and let the AI find what moved.";

  return (
    <>
      <PageHeader
        eyebrow={`${me?.current?.org.display_name} · ${me?.current?.role.name}`}
        title={`${greeting()}, ${first}.`}
        subtitle={lead}
        actions={
          canReview && pendingCount > 0 ? (
            <Link href="/review">
              <Button>Review {pendingCount} now</Button>
            </Link>
          ) : can("version.upload") ? (
            <Link href="/projects">
              <Button>Upload a new brief</Button>
            </Link>
          ) : undefined
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {can("change.view_pending") && (
          <Card>
            <SectionTitle eyebrow={canReview ? "Needs your decision" : "In review"}>Waiting for review</SectionTitle>
            {!pending.data ? (
              <Loading />
            ) : pending.data.results.length === 0 ? (
              <Empty>All caught up. New changes appear here after a comparison.</Empty>
            ) : (
              <>
                <ul>{pending.data.results.map((c) => <ChangeRow key={c.id} c={c} />)}</ul>
                <Link href="/review" className="mt-2 inline-block text-xs font-semibold uppercase tracking-[0.14em] text-brand hover:underline">
                  See all {pendingCount} →
                </Link>
              </>
            )}
          </Card>
        )}

        {can("alert.view") && (
          <Card>
            <SectionTitle eyebrow="For your team">New for you</SectionTitle>
            {!alerts.data ? (
              <Loading />
            ) : alerts.data.results.length === 0 ? (
              <Empty>No unread alerts. You will be notified when a change affects your department.</Empty>
            ) : (
              <ul>
                {alerts.data.results.map((a) => (
                  <li key={a.id} className="border-t border-sand py-3 first:border-t-0">
                    <div className="flex flex-wrap items-center gap-2">
                      {a.project_code && <Badge tone="purple">{a.project_code}</Badge>}
                      <Link href={a.href} className="font-medium hover:underline">
                        {a.title}
                      </Link>
                      <span className="ml-auto text-xs text-smoke">{fmtDate(a.created_at)}</span>
                    </div>
                    <p className="mt-1 text-sm text-smoke">{a.message}</p>
                  </li>
                ))}
              </ul>
            )}
            <Link href="/alerts" className="mt-2 inline-block text-xs font-semibold uppercase tracking-[0.14em] text-brand hover:underline">
              All alerts →
            </Link>
          </Card>
        )}

        {can("change.view_approved") && (
          <Card>
            <SectionTitle eyebrow="Now current">Recently approved</SectionTitle>
            {!approved.data ? (
              <Loading />
            ) : approved.data.results.length === 0 ? (
              <Empty>Nothing approved yet.</Empty>
            ) : (
              <ul>{approved.data.results.map((c) => <ChangeRow key={c.id} c={c} />)}</ul>
            )}
            <Link href="/feed" className="mt-2 inline-block text-xs font-semibold uppercase tracking-[0.14em] text-brand hover:underline">
              Approved changes →
            </Link>
          </Card>
        )}

        {can("project.view") && (
          <Card>
            <SectionTitle eyebrow="Your portfolio">Projects</SectionTitle>
            {!projects.data ? (
              <Loading />
            ) : projects.data.results.length === 0 ? (
              <Empty>No projects yet.</Empty>
            ) : (
              <ul>
                {projects.data.results.map((p) => (
                  <li key={p.id} className="border-t border-sand py-3 first:border-t-0">
                    <Link href={`/projects/${p.id}`} className="group flex items-center gap-2">
                      <Badge tone="purple">{p.code}</Badge>
                      <span className="font-medium group-hover:underline">{p.name}</span>
                      <span className="ml-auto text-xs text-smoke">{p.latest_version ? `v${p.latest_version}` : "no brief yet"}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}
      </div>

      <section className="mt-12">
        <Eyebrow>How it works</Eyebrow>
        <ol className="mt-3 grid gap-px bg-sand sm:grid-cols-2 lg:grid-cols-4">
          {/* Only the steps this role takes part in: Marketing and Sales just see the outcome. */}
          {[
            can("version.upload") && ["Upload", "Design uploads the revised project brief as a new version. Nothing is overwritten."],
            can("comparison.run") && ["Compare", "AI lists every change with evidence from both versions. Uncertain items are flagged."],
            canReview && ["Review", "An authorised reviewer approves or rejects each change, with a comment."],
            ["Align", "Approved changes become current. Affected departments are alerted."],
          ]
            .filter((step): step is string[] => Array.isArray(step))
            .map(([t, d], i) => [String(i + 1).padStart(2, "0"), t, d])
            .map(([n, t, d]) => (
            <li key={n} className="bg-paper p-4">
              <span className="text-xs font-semibold tracking-[0.2em] text-fute">{n}</span>
              <h3 className="display mt-1 text-lg">{t}</h3>
              <p className="mt-1 text-xs leading-relaxed text-smoke">{d}</p>
            </li>
          ))}
        </ol>
      </section>
    </>
  );
}
