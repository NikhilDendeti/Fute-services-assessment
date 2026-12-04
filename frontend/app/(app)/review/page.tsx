"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ChangeCard } from "@/components/ChangeCard";
import { Empty, ErrorBox, Loading, NoAccess, PageHeader, Tabs } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import type { Change, Comparison, Paginated } from "@/lib/types";
import { useOnNewAlerts } from "@/lib/useAlertEvents";
import { useFetch } from "@/lib/useFetch";

function ReviewQueue() {
  const params = useSearchParams();
  const { can } = useAuth();
  const [status, setStatus] = useState<"pending" | "rejected">("pending");

  const extra = new URLSearchParams();
  for (const key of ["project", "comparison"]) {
    const v = params.get(key);
    if (v) extra.set(key, v);
  }
  const q = (s: string) => `/changes?status=${s}&page_size=200${extra.toString() ? `&${extra.toString()}` : ""}`;
  const allowed = can("change.view_pending");
  const pending = useFetch<Paginated<Change>>(allowed ? q("pending") : null);
  const rejected = useFetch<Paginated<Change>>(allowed ? q("rejected") : null);
  const active = status === "pending" ? pending : rejected;
  const filtered = params.get("project") || params.get("comparison");
  const comparisonId = params.get("comparison");
  const comparison = useFetch<Comparison>(allowed && comparisonId && can("comparison.view") ? `/comparisons/${comparisonId}` : null);

  function reloadBoth() {
    pending.reload();
    rejected.reload();
  }
  useOnNewAlerts(reloadBoth); // a new "waiting for review" alert refreshes the queue live

  if (!allowed) return <NoAccess what="the review queue" />;

  return (
    <>
      <PageHeader
        eyebrow="Review"
        title="Decide what becomes current"
        subtitle={
          can("change.review")
            ? "Each change is checked against both briefs. Approve it, or reject it with a reason. Only approved changes become current."
            : "A read-only view of changes waiting for a reviewer."
        }
        actions={
          filtered && (
            <Link href="/review" className="text-xs font-semibold uppercase tracking-[0.14em] text-brand hover:underline">
              Clear filter ×
            </Link>
          )
        }
      />
      <Tabs
        tabs={[
          { id: "pending", label: "Pending", count: pending.data?.count },
          { id: "rejected", label: "Rejected", count: rejected.data?.count },
        ]}
        active={status}
        onChange={setStatus}
      />
      <ErrorBox message={active.error?.message} />
      {comparison.data?.has_warnings && (
        <p role="alert" className="mb-5 border-l-4 border-amber-600 bg-amber-50 px-3 py-2 text-sm text-amber-950">
          <strong className="font-semibold">Flagged by safety checks.</strong> A brief in this comparison contained text
          that looks like instructions to the AI, or the AI returned something the briefs do not support. Unsupported
          changes were removed, but read every remaining change carefully.
        </p>
      )}
      {active.loading && !active.data ? (
        <Loading />
      ) : active.data && active.data.results.length === 0 ? (
        <Empty>{status === "pending" ? "Nothing waiting for review. New changes appear here after an AI comparison." : "No rejected changes."}</Empty>
      ) : (
        <div className="space-y-5">
          {active.data?.results.map((c) => (
            <ChangeCard key={c.id} change={c} onDecided={reloadBoth} />
          ))}
        </div>
      )}
    </>
  );
}

export default function ReviewPage() {
  return (
    <Suspense fallback={<Loading />}>
      <ReviewQueue />
    </Suspense>
  );
}
