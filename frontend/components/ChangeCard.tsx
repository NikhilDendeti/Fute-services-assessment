"use client";

import Link from "next/link";
import { useState } from "react";
import { api, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Change } from "@/lib/types";
import { useToast } from "./Toast";
import { Badge, Button, ErrorBox, Spinner, StatusBadge, fmtDate } from "./ui";

const SOURCE_MARK = {
  ai: { label: "AI", tone: "gray", title: "Suggested by the AI." },
  rule: { label: "Rule", tone: "blue", title: "Added by one of your organisation's routing rules: this department always acts on changes like this." },
  both: { label: "AI + rule", tone: "green", title: "Suggested by the AI and confirmed by a routing rule." },
} as const;

const REJECT_REASONS = ["Not final yet", "Source unclear", "Needs design confirmation", "Incorrect change"];

function Quote({ title, text }: { title: string; text: string }) {
  return (
    <div className="border-l-2 border-sand bg-paper px-3 py-2 text-xs">
      <div className="mb-1 font-semibold uppercase tracking-[0.14em] text-smoke">{title}</div>
      {text ? <q className="text-ink">{text}</q> : <span className="text-smoke">—</span>}
    </div>
  );
}

export function ChangeCard({ change, onDecided, linkToDetail = true }: { change: Change; onDecided?: () => void; linkToDetail?: boolean }) {
  const { can, me } = useAuth();
  const commentRequired = !!me?.current?.policy.require_review_comment;
  const toast = useToast();
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState<null | "approve" | "reject">(null);
  const [error, setError] = useState<string | null>(null);
  const canReview = change.status === "pending" && can("change.review");
  const needsCheck = change.is_inferred || !change.evidence_verified;

  async function decide(kind: "approve" | "reject") {
    if (!comment.trim() && (kind === "reject" || commentRequired)) {
      setError(
        kind === "reject"
          ? "Add a short reason so the designer knows what to fix. You can pick one below."
          : "Your organisation requires a comment on every decision. Add a short note.",
      );
      return;
    }
    setBusy(kind);
    setError(null);
    try {
      await api.post(`/changes/${change.id}/${kind}`, { comment });
      setComment("");
      const teams = change.impacts.map((i) => i.department_name).join(" and ");
      toast.push(
        kind === "approve"
          ? `Approved “${change.field_label}”.${teams ? ` ${teams} will be alerted.` : ""}`
          : `Rejected “${change.field_label}”. It will not become current.`,
      );
      onDecided?.();
    } catch (e) {
      setError(errorText(e));
      onDecided?.();
    } finally {
      setBusy(null);
    }
  }

  return (
    <article className={`border bg-surface ${needsCheck && change.status === "pending" ? "border-amber-600/50" : "border-sand"}`}>
      <div className="p-5">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="purple">{change.project_code}</Badge>
          <Badge>{change.change_type}</Badge>
          <StatusBadge status={change.status} />
          <span className="ml-auto text-xs text-smoke">{fmtDate(change.decided_at ?? change.created_at)}</span>
        </div>

        <h3 className="display mt-3 text-2xl">
          {linkToDetail ? (
            <Link href={`/changes/${change.id}`} className="hover:underline">
              {change.field_label}
            </Link>
          ) : (
            change.field_label
          )}
        </h3>

        <div className="mt-3 flex flex-wrap items-baseline gap-3">
          <span className="text-base text-smoke line-through decoration-fute/50">{change.old_value || "—"}</span>
          <span aria-hidden className="text-fute">
            →
          </span>
          <span className="display text-2xl">{change.new_value || "—"}</span>
        </div>

        {needsCheck ? (
          <div className="mt-4 border-l-4 border-amber-600 bg-amber-50 px-3 py-2 text-sm text-amber-950">
            <strong className="font-semibold">Check before approving.</strong>{" "}
            {!change.evidence_verified
              ? "A quoted passage could not be found in the brief, so this may be the AI’s interpretation."
              : "Part of this change was inferred by the AI rather than stated in the brief."}
          </div>
        ) : (
          <p className="mt-4 flex items-center gap-2 text-xs text-green-800">
            <span aria-hidden>✓</span> Verified against both versions of the brief
          </p>
        )}

        {change.impacts.length > 0 && (
          <div className="mt-5">
            <p className="eyebrow mb-2" style={{ color: "var(--smoke)" }}>
              Who needs to act
            </p>
            <ul className="divide-y divide-sand border-y border-sand">
              {change.impacts.map((i) => (
                <li key={i.department} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2 text-sm">
                  <span className="w-24 shrink-0 text-[11px] font-semibold uppercase tracking-[0.14em]">{i.department_name}</span>
                  <span className="flex-1">{i.suggested_action}</span>
                  {i.is_inferred && <Badge tone="amber">inferred</Badge>}
                  <Badge tone={SOURCE_MARK[i.source ?? "ai"].tone} title={SOURCE_MARK[i.source ?? "ai"].title}>
                    {SOURCE_MARK[i.source ?? "ai"].label}
                  </Badge>
                </li>
              ))}
            </ul>
          </div>
        )}

        <details className="group mt-4">
          <summary className="cursor-pointer list-none text-[11px] font-semibold uppercase tracking-[0.16em] text-smoke hover:text-ink">
            <span className="group-open:hidden">Show evidence ＋</span>
            <span className="hidden group-open:inline">Hide evidence －</span>
          </summary>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            <Quote title="Previous version" text={change.evidence_old} />
            <Quote title="New version" text={change.evidence_new} />
          </div>
        </details>
      </div>

      {canReview && (
        <div className="border-t border-sand bg-paper p-5">
          <ErrorBox message={error} />
          <label className="mb-1 block text-[11px] font-semibold uppercase tracking-[0.14em] text-smoke" htmlFor={`c-${change.id}`}>
            Your comment
          </label>
          <textarea
            id={`c-${change.id}`}
            placeholder={commentRequired ? "Required for every decision" : "Optional for approval, required to reject"}
            className="mb-2 w-full border border-sand bg-white p-2 text-sm outline-none focus:border-ink"
            rows={2}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <div className="mb-3 flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-smoke">Quick reasons</span>
            {REJECT_REASONS.map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setComment(r)}
                className="border border-sand bg-white px-2 py-0.5 text-xs text-smoke hover:border-ink hover:text-ink"
              >
                {r}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <Button disabled={busy !== null} onClick={() => decide("approve")}>
              {busy === "approve" ? <Spinner /> : null} Approve
            </Button>
            <Button variant="danger" disabled={busy !== null} onClick={() => decide("reject")}>
              {busy === "reject" ? <Spinner /> : null} Reject
            </Button>
          </div>
        </div>
      )}
    </article>
  );
}
