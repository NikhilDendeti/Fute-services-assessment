"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Dropzone } from "@/components/Dropzone";
import { useToast } from "@/components/Toast";
import { Badge, Button, Card, Empty, ErrorBox, Loading, PageHeader, SectionTitle, Spinner, StatusBadge, fmtDate } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { friendlyComparisonError } from "@/lib/errors";
import type { Change, Comparison, DocVersion, DocVersionDetail, Paginated, Project, StateItem } from "@/lib/types";
import { useFetch } from "@/lib/useFetch";

function VersionViewer({ id }: { id: string }) {
  const { data, error } = useFetch<DocVersionDetail>(`/versions/${id}`);
  if (error) return <ErrorBox message={error.message} />;
  if (!data) return <Loading />;
  return <pre className="mt-2 max-h-60 overflow-auto whitespace-pre-wrap border-l-2 border-sand bg-paper p-3 text-xs">{data.content_text}</pre>;
}

type StepState = "done" | "active" | "todo" | "problem";

function Pipeline({ steps }: { steps: { n: string; label: string; detail: string; state: StepState }[] }) {
  const bar = { done: "bg-green-700", active: "bg-ink", problem: "bg-fute", todo: "bg-sand" };
  return (
    <ol className="mb-8 grid gap-4 sm:grid-cols-4" aria-label="Progress">
      {steps.map((s) => (
        <li key={s.n} aria-current={s.state === "active" ? "step" : undefined}>
          <div className={`h-1 ${bar[s.state]}`} />
          <p className={`mt-2 text-[11px] font-semibold tracking-[0.2em] ${s.state === "todo" ? "text-smoke" : "text-ink"}`}>
            {s.n} · {s.label.toUpperCase()}
          </p>
          <p className={`text-sm ${s.state === "problem" ? "text-fute" : "text-smoke"}`}>{s.detail}</p>
        </li>
      ))}
    </ol>
  );
}

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { can } = useAuth();
  const toast = useToast();
  const project = useFetch<Project>(`/projects/${id}`);
  const versions = useFetch<DocVersion[]>(can("version.view") ? `/projects/${id}/versions` : null);
  const comparisons = useFetch<Comparison[]>(can("comparison.view") ? `/projects/${id}/comparisons` : null);
  const state = useFetch<{ state: StateItem[] }>(`/projects/${id}/current-state`);
  const pending = useFetch<Paginated<Change>>(can("change.view_pending") ? `/changes?project=${id}&status=pending&page_size=1` : null);
  const approved = useFetch<Paginated<Change>>(can("change.view_approved") ? `/feed?project=${id}&page_size=1` : null);

  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [fromV, setFromV] = useState("");
  const [toV, setToV] = useState("");
  const [comparing, setComparing] = useState(false);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<Comparison | null>(null);
  const [retrying, setRetrying] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  const list = versions.data ?? [];
  const from = fromV || (list.length >= 2 ? list[list.length - 2].id : "");
  const to = toV || (list.length >= 2 ? list[list.length - 1].id : "");
  const latest = comparisons.data?.[0];

  function refreshAll() {
    versions.reload();
    project.reload();
    state.reload();
    comparisons.reload();
    pending.reload();
    approved.reload();
  }

  async function upload(file: File) {
    setUploading(true);
    setUploadError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const v = await api.post<DocVersion>(`/projects/${id}/versions`, form);
      toast.push(`Uploaded ${v.original_filename} as version ${v.version_number}.`);
      refreshAll();
    } catch (err) {
      setUploadError(errorText(err));
    } finally {
      setUploading(false);
    }
  }

  async function compare() {
    setComparing(true);
    setCompareError(null);
    setLastResult(null);
    try {
      const c = await api.post<Comparison>(`/projects/${id}/comparisons`, { from_version: from, to_version: to });
      setLastResult(c);
      if (c.status === "succeeded") toast.push(`${c.change_count} change${c.change_count === 1 ? "" : "s"} found and sent for review.`);
    } catch (err) {
      setCompareError(errorText(err));
    } finally {
      setComparing(false);
      refreshAll();
    }
  }

  async function retry(cid: string) {
    setRetrying(cid);
    setCompareError(null);
    try {
      const c = await api.post<Comparison>(`/comparisons/${cid}/retry`);
      setLastResult(c);
    } catch (err) {
      setCompareError(errorText(err));
    } finally {
      setRetrying(null);
      refreshAll();
    }
  }

  if (project.error) return <ErrorBox message={project.error.status === 404 ? "Project not found." : project.error.message} />;
  if (!project.data) return <Loading />;
  const p = project.data;

  const pendingCount = pending.data?.count ?? 0;
  const approvedCount = approved.data?.count ?? 0;
  const steps: { n: string; label: string; detail: string; state: StepState }[] = [
    { n: "01", label: "Brief", detail: list.length ? `${list.length} version${list.length === 1 ? "" : "s"} uploaded` : "Upload the first brief", state: list.length ? "done" : "active" },
    {
      n: "02",
      label: "Compare",
      detail: latest ? (latest.status === "failed" ? "Failed — retry below" : latest.status === "succeeded" ? `${latest.change_count} change${latest.change_count === 1 ? "" : "s"} found` : "Running") : list.length >= 2 ? "Ready to compare" : "Needs two versions",
      state: latest?.status === "succeeded" ? "done" : latest?.status === "failed" ? "problem" : list.length >= 2 ? "active" : "todo",
    },
    {
      n: "03",
      label: "Review",
      detail: pendingCount ? `${pendingCount} waiting for a decision` : latest?.status === "succeeded" ? "Nothing waiting" : "After comparison",
      state: pendingCount ? "active" : latest?.status === "succeeded" ? "done" : "todo",
    },
    { n: "04", label: "Aligned", detail: approvedCount ? `${approvedCount} approved and current` : "After approval", state: approvedCount ? "done" : "todo" },
  ];

  return (
    <>
      <PageHeader
        eyebrow={`Project ${p.code}`}
        title={p.name}
        subtitle={p.description}
        actions={
          can("change.view_pending") && (
            <Link href={`/review?project=${p.id}`}>
              <Button variant="secondary">Review changes →</Button>
            </Link>
          )
        }
      />

      {can("version.view") || can("comparison.view") ? (
        <Pipeline steps={steps} />
      ) : (
        // Teams that only consume approved changes (Marketing, Sales) do not upload, compare or review,
        // so the four-step pipeline would show steps they can neither see nor act on.
        <p className="mb-8 border-l-4 border-green-700 bg-green-50 px-3 py-2 text-sm text-green-900">
          {approvedCount
            ? `${approvedCount} approved change${approvedCount === 1 ? " is" : "s are"} current for this project. You are alerted when a change that affects your team is approved.`
            : "No changes have been approved yet. You are alerted when a change that affects your team is approved."}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <SectionTitle eyebrow="Single source of truth">Approved vision</SectionTitle>
          {state.data && state.data.state.length > 0 ? (
            <dl className="divide-y divide-sand">
              {state.data.state.map((s) => (
                <div key={s.key} className="flex items-baseline gap-4 py-2 text-sm">
                  <dt className="w-40 shrink-0 text-smoke">{s.label}</dt>
                  <dd className="flex-1 font-medium">{s.value}</dd>
                  <dd className="text-[10px] uppercase tracking-[0.14em] text-smoke">{s.source}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <Empty>{can("version.upload") ? "No baseline yet. Upload the first brief." : "Nothing here yet. This fills in once the first brief and its approved changes are in."}</Empty>
          )}
          <p className="mt-3 text-xs text-smoke">Only approved changes update this view.</p>
        </Card>

        {can("version.view") && (
          <Card>
            <SectionTitle eyebrow="Version history">Project briefs</SectionTitle>
            {list.length === 0 ? (
              <Empty>No briefs uploaded yet.</Empty>
            ) : (
              <ul className="divide-y divide-sand text-sm">
                {[...list].reverse().map((v) => (
                  <li key={v.id} className="py-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="blue">v{v.version_number}</Badge>
                      <span className="font-medium">{v.original_filename}</span>
                      <span className="text-xs text-smoke">
                        {v.uploaded_by ?? "unknown"} · {fmtDate(v.created_at)}
                      </span>
                      <button className="ml-auto text-xs text-brand hover:underline" onClick={() => setOpen(open === v.id ? null : v.id)}>
                        {open === v.id ? "Hide text" : "View text"}
                      </button>
                    </div>
                    {open === v.id && <VersionViewer id={v.id} />}
                  </li>
                ))}
              </ul>
            )}
            {can("version.upload") && (
              <div className="mt-4 border-t border-sand pt-4">
                <ErrorBox message={uploadError} />
                <Dropzone onUpload={upload} busy={uploading} />
              </div>
            )}
          </Card>
        )}
      </div>

      {can("comparison.view") && (
        <Card className="mt-6">
          <SectionTitle eyebrow="Step 02">AI comparison</SectionTitle>
          <ErrorBox message={compareError} />

          {can("comparison.run") &&
            (list.length < 2 ? (
              <Empty>Upload at least two versions to compare them.</Empty>
            ) : (
              <div className="mb-4 flex flex-wrap items-end gap-3">
                {(
                  [
                    ["Compare", from, setFromV],
                    ["With", to, setToV],
                  ] as const
                ).map(([label, value, set]) => (
                  <label key={label} className="text-sm">
                    <span className="mb-1 block text-[11px] font-semibold uppercase tracking-[0.14em] text-smoke">{label}</span>
                    <select className="border border-sand bg-white px-2 py-2 text-sm" value={value} onChange={(e) => set(e.target.value)}>
                      {list.map((v) => (
                        <option key={v.id} value={v.id}>
                          v{v.version_number} · {v.original_filename}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
                <Button onClick={compare} disabled={comparing || !from || !to || from === to}>
                  {comparing ? (
                    <>
                      <Spinner /> Comparing
                    </>
                  ) : (
                    "Run AI comparison"
                  )}
                </Button>
              </div>
            ))}

          {comparing && (
            <p role="status" className="mb-4 border-l-4 border-ink bg-paper px-3 py-2 text-sm">
              Reading both briefs and checking every change against the source text. This can take up to 30 seconds.
            </p>
          )}

          {lastResult?.status === "succeeded" && lastResult.has_warnings && (
            <p role="alert" className="mb-4 border-l-4 border-amber-600 bg-amber-50 px-3 py-2 text-sm text-amber-950">
              <strong className="font-semibold">Flagged by safety checks.</strong> A brief contained text that looks like
              instructions to the AI, or the AI returned something the briefs do not support. Check each change carefully
              before approving.
            </p>
          )}

          {lastResult?.status === "succeeded" && (
            <div className="mb-4 flex flex-wrap items-center gap-3 border-l-4 border-green-700 bg-green-50 px-3 py-2 text-sm text-green-900">
              <span>
                {lastResult.change_count} change{lastResult.change_count === 1 ? "" : "s"} found and sent for review.
              </span>
              {can("change.view_pending") && (
                <Link className="font-semibold underline" href={`/review?comparison=${lastResult.id}`}>
                  Review them →
                </Link>
              )}
            </div>
          )}

          {comparisons.data && comparisons.data.length > 0 ? (
            <ul className="divide-y divide-sand text-sm">
              {comparisons.data.map((c) => (
                <li key={c.id} className="py-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">
                      v{c.from_version_number} → v{c.to_version_number}
                    </span>
                    <StatusBadge status={c.status} />
                    {c.has_warnings && (
                      <Badge tone="amber" title="Safety checks flagged this comparison. Read each change carefully.">
                        flagged
                      </Badge>
                    )}
                    <span className="text-xs text-smoke">
                      {c.change_count} change{c.change_count === 1 ? "" : "s"} · attempt {c.attempt_count} · {fmtDate(c.created_at)}
                    </span>
                    {c.status === "succeeded" && can("change.view_pending") && (
                      <Link className="ml-auto text-xs font-semibold uppercase tracking-[0.14em] text-brand hover:underline" href={`/review?comparison=${c.id}`}>
                        View changes →
                      </Link>
                    )}
                  </div>
                  {c.status === "failed" && (
                    <div className="mt-2 flex flex-wrap items-center gap-3 border-l-4 border-fute bg-red-50 px-3 py-2 text-red-900">
                      <span>{friendlyComparisonError(c.error_code, c.error_message)}</span>
                      {can("comparison.run") && (
                        <Button variant="secondary" disabled={retrying === c.id} onClick={() => retry(c.id)}>
                          {retrying === c.id ? <Spinner /> : null} Try again
                        </Button>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-smoke">No comparisons yet.</p>
          )}
        </Card>
      )}
    </>
  );
}
