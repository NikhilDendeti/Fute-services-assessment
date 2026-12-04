"use client";

import { useState } from "react";
import { ChangeCard } from "@/components/ChangeCard";
import { Empty, ErrorBox, Loading, PageHeader } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import type { Change, Department, Paginated } from "@/lib/types";
import { useFetch } from "@/lib/useFetch";

export default function FeedPage() {
  const { can, me } = useAuth();
  const [dept, setDept] = useState("");
  const depts = useFetch<Paginated<Department>>(can("org.view") ? "/org/departments" : null);
  const qs = new URLSearchParams({ page_size: "200" });
  if (dept) qs.set("department", dept);
  const { data, error, loading } = useFetch<Paginated<Change>>(`/feed?${qs.toString()}`);
  const mine = me?.current?.department;

  const chips = [{ key: "", name: "All teams" }, ...(depts.data?.results ?? [])];

  return (
    <>
      <PageHeader
        eyebrow="Approved changes"
        title="What is now current"
        subtitle="Every change here has been reviewed and approved. If it affects your team, it is also in your alerts."
      />
      <div className="mb-6 flex flex-wrap gap-2" role="group" aria-label="Filter by team">
        {chips.map((d) => (
          <button
            key={d.key}
            onClick={() => setDept(d.key)}
            aria-pressed={dept === d.key}
            className={`border px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] transition ${
              dept === d.key ? "border-ink bg-ink text-white" : "border-sand text-smoke hover:border-ink hover:text-ink"
            }`}
          >
            {d.name}
            {mine && d.key === mine ? " · yours" : ""}
          </button>
        ))}
      </div>
      <ErrorBox message={error?.message} />
      {loading && !data ? (
        <Loading />
      ) : data && data.results.length === 0 ? (
        <Empty>No approved changes{dept ? " for this team" : ""} yet.</Empty>
      ) : (
        <div className="space-y-5">
          {data?.results.map((c) => (
            <ChangeCard key={c.id} change={c} />
          ))}
        </div>
      )}
    </>
  );
}
