"use client";

import Link from "next/link";
import { useState } from "react";
import { Badge, Button, Card, Empty, ErrorBox, Loading, PageHeader, fmtDate } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import type { Alert, Paginated } from "@/lib/types";
import { useOnNewAlerts } from "@/lib/useAlertEvents";
import { useFetch } from "@/lib/useFetch";

const KIND_LABEL: Record<Alert["kind"], { text: string; tone: "amber" | "green" | "blue" }> = {
  review_needed: { text: "needs review", tone: "amber" },
  decision: { text: "your change", tone: "blue" },
  impact: { text: "approved", tone: "green" },
};

export default function AlertsPage() {
  const { data, error, loading, reload } = useFetch<Paginated<Alert>>("/alerts?page_size=200");
  const [actionError, setActionError] = useState<string | null>(null);
  useOnNewAlerts(reload); // new alerts appear in the list as they arrive

  async function markRead(id: string) {
    setActionError(null);
    try {
      await api.post(`/alerts/${id}/read`);
      window.dispatchEvent(new Event("alerts:changed"));
      reload();
    } catch (e) {
      setActionError(errorText(e));
    }
  }

  async function markAll() {
    setActionError(null);
    try {
      await api.post("/alerts/read-all");
      window.dispatchEvent(new Event("alerts:changed"));
      reload();
    } catch (e) {
      setActionError(errorText(e));
    }
  }

  const unread = data?.results.filter((a) => !a.read_at).length ?? 0;

  return (
    <>
      <PageHeader
        title="Alerts"
        subtitle="Changes waiting for you, decisions on what you submitted, and approved changes that affect your team."
        actions={unread > 0 && <Button variant="secondary" onClick={markAll}>Mark all read</Button>}
      />
      <ErrorBox message={actionError ?? error?.message} />
      {loading && !data ? (
        <Loading />
      ) : data && data.results.length === 0 ? (
        <Empty>No alerts yet.</Empty>
      ) : (
        <div className="space-y-2">
          {data?.results.map((a) => (
            <Card key={a.id} className={a.read_at ? "opacity-70" : "border-l-4 border-l-brand"}>
              <div className="flex flex-wrap items-center gap-2 text-sm">
                {a.project_code && <Badge tone="purple">{a.project_code}</Badge>}
                <Link href={a.href} onClick={() => !a.read_at && markRead(a.id)} className="font-semibold hover:underline">
                  {a.title}
                </Link>
                <Badge tone={KIND_LABEL[a.kind].tone}>{KIND_LABEL[a.kind].text}</Badge>
                {!a.read_at && <Badge tone="blue">new</Badge>}
                <span className="ml-auto text-xs text-gray-500">{fmtDate(a.created_at)}</span>
              </div>
              <p className="mt-1 text-sm text-gray-700">{a.message}</p>
              {!a.read_at && (
                <button className="mt-1 text-xs text-brand hover:underline" onClick={() => markRead(a.id)}>
                  Mark as read
                </button>
              )}
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
