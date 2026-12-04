"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ChangeCard } from "@/components/ChangeCard";
import { Badge, Card, Empty, ErrorBox, Loading, PageHeader, fmtDate } from "@/components/ui";
import type { Change } from "@/lib/types";
import { useFetch } from "@/lib/useFetch";

export default function ChangeDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error, reload } = useFetch<Change>(`/changes/${id}`);

  if (error) return <ErrorBox message={error.status === 404 ? "Change not found." : error.message} />;
  if (!data) return <Loading />;

  return (
    <>
      <PageHeader
        eyebrow={`Change · ${data.project_code}`}
        title={data.field_label}
        subtitle="Full detail and the decision history for this change."
        actions={
          <Link href={data.status === "approved" ? "/feed" : "/review"} className="text-sm text-brand hover:underline">
            ← Back
          </Link>
        }
      />
      <div className="space-y-4">
        <ChangeCard change={data} onDecided={reload} linkToDetail={false} />
        <Card>
          <h2 className="mb-2 font-semibold">Decision history</h2>
          {data.decisions && data.decisions.length > 0 ? (
            <ul className="divide-y divide-gray-100 text-sm">
              {data.decisions.map((d) => (
                <li key={d.id} className="py-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={d.decision === "approve" ? "green" : "red"}>{d.decision === "approve" ? "approved" : "rejected"}</Badge>
                    <span className="font-medium">{d.decided_by ?? "unknown"}</span>
                    <span className="text-xs text-gray-500">{fmtDate(d.created_at)}</span>
                  </div>
                  {d.comment && <p className="mt-1 text-gray-700">“{d.comment}”</p>}
                </li>
              ))}
            </ul>
          ) : (
            <Empty>No decisions yet.</Empty>
          )}
        </Card>
      </div>
    </>
  );
}
