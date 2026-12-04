"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Badge, Button, Card, Empty, ErrorBox, Field, Loading, PageHeader, fmtDate, inputClass } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Paginated, Project } from "@/lib/types";
import { useFetch } from "@/lib/useFetch";

export default function ProjectsPage() {
  const { can } = useAuth();
  const { data, error, loading, reload } = useFetch<Paginated<Project>>("/projects?page_size=200");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ code: "", name: "", description: "" });
  const [formError, setFormError] = useState<string | null>(null);

  async function create(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    try {
      await api.post("/projects", form);
      setForm({ code: "", name: "", description: "" });
      setShowForm(false);
      reload();
    } catch (err) {
      setFormError(errorText(err));
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Portfolio"
        title="Projects"
        subtitle="Each project keeps every version of its brief, the AI’s findings, and what has been approved."
        actions={can("project.manage") && <Button onClick={() => setShowForm((s) => !s)}>{showForm ? "Cancel" : "New project"}</Button>}
      />
      {showForm && (
        <Card className="mb-6">
          <ErrorBox message={formError} />
          <form onSubmit={create} className="grid gap-4 sm:grid-cols-3">
            <Field label="Code">
              <input required className={inputClass} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            </Field>
            <Field label="Name">
              <input required className={inputClass} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <Field label="Description">
              <input className={inputClass} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </Field>
            <div className="sm:col-span-3">
              <Button type="submit">Create project</Button>
            </div>
          </form>
        </Card>
      )}
      <ErrorBox message={error?.message} />
      {loading && !data ? (
        <Loading />
      ) : data && data.results.length === 0 ? (
        <Empty>No projects yet.</Empty>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2">
          {data?.results.map((p) => (
            <Link key={p.id} href={`/projects/${p.id}`} className="group">
              <Card className="h-full transition group-hover:border-ink">
                <Badge tone="purple">{p.code}</Badge>
                <h2 className="display mt-3 text-2xl group-hover:underline">{p.name}</h2>
                {p.description && <p className="mt-1 text-sm text-smoke">{p.description}</p>}
                <p className="mt-4 text-[11px] uppercase tracking-[0.14em] text-smoke">
                  {p.latest_version ? `Latest brief v${p.latest_version}` : "No brief uploaded"} · created {fmtDate(p.created_at)}
                </p>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
