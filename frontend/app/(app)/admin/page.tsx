"use client";

import { useState, type FormEvent } from "react";
import { Badge, Button, Card, Empty, ErrorBox, Field, Loading, Notice, PageHeader, Tabs, fmtDate, inputClass } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AuditEntry, Department, Member, OrgSettings, Paginated, Role } from "@/lib/types";
import { useFetch } from "@/lib/useFetch";

function SettingsTab() {
  const { data, error } = useFetch<{ settings: OrgSettings }>("/org");
  const [draft, setDraft] = useState<OrgSettings | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const s = draft ?? data?.settings;
  if (error) return <ErrorBox message={error.message} />;
  if (!s) return <Loading />;
  const set = <K extends keyof OrgSettings>(k: K, v: OrgSettings[K]) => setDraft({ ...s, [k]: v });

  async function save(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      await api.patch("/org/settings", s);
      setMsg("Settings saved. Reload the page to apply new branding and timezone.");
    } catch (x) {
      setErr(errorText(x));
    }
  }

  return (
    <Card>
      <ErrorBox message={err} />
      {msg && <Notice>{msg}</Notice>}
      <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
        <Field label="Display name">
          <input className={inputClass} value={s.display_name} onChange={(e) => set("display_name", e.target.value)} />
        </Field>
        <Field label="Brand colour (hex)">
          <input className={inputClass} value={s.primary_color} onChange={(e) => set("primary_color", e.target.value)} />
        </Field>
        <Field label="Logo URL">
          <input className={inputClass} value={s.logo_url} onChange={(e) => set("logo_url", e.target.value)} />
        </Field>
        <Field label="Timezone" hint="Times are shown in this timezone, and the daily AI limit resets at its midnight. Default Asia/Kolkata (IST).">
          <input
            list="timezones"
            className={inputClass}
            value={s.timezone}
            onChange={(e) => set("timezone", e.target.value)}
          />
          <datalist id="timezones">
            {["Asia/Kolkata", "Asia/Dubai", "Asia/Singapore", "Australia/Sydney", "Europe/London", "America/New_York", "UTC"].map((z) => (
              <option key={z} value={z} />
            ))}
          </datalist>
        </Field>
        <Field label="AI model override" hint="Leave blank to use the server default.">
          <input className={inputClass} value={s.ai_model} onChange={(e) => set("ai_model", e.target.value)} />
        </Field>
        <Field label="Required approvals">
          <input type="number" min={1} max={5} className={inputClass} value={s.required_approvals} onChange={(e) => set("required_approvals", Number(e.target.value))} />
        </Field>
        <Field label="Daily AI comparison limit">
          <input type="number" min={0} className={inputClass} value={s.daily_ai_limit} onChange={(e) => set("daily_ai_limit", Number(e.target.value))} />
        </Field>
        <Field label="Max upload size (KB)">
          <input type="number" min={1} max={5120} className={inputClass} value={s.max_upload_kb} onChange={(e) => set("max_upload_kb", Number(e.target.value))} />
        </Field>
        <div className="space-y-2 pt-6 text-sm">
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={s.require_review_comment} onChange={(e) => set("require_review_comment", e.target.checked)} />
            Require a comment on every decision
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={s.ban_self_approval} onChange={(e) => set("ban_self_approval", e.target.checked)} />
            Reviewers cannot approve comparisons they requested
          </label>
        </div>
        <div className="sm:col-span-2">
          <Button type="submit">Save settings</Button>
        </div>
      </form>
    </Card>
  );
}

function MembersTab() {
  const { me } = useAuth();
  const members = useFetch<Paginated<Member>>("/org/members?page_size=200");
  const roles = useFetch<Paginated<Role>>("/org/roles?page_size=200");
  const depts = useFetch<Paginated<Department>>("/org/departments");
  const [form, setForm] = useState({ email: "", full_name: "", password: "", role: "", department: "" });
  const [err, setErr] = useState<string | null>(null);

  async function add(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      await api.post("/org/members", { ...form, department: form.department || null });
      setForm({ email: "", full_name: "", password: "", role: "", department: "" });
      members.reload();
    } catch (x) {
      setErr(errorText(x));
    }
  }

  async function toggle(m: Member) {
    setErr(null);
    try {
      if (m.is_active) await api.del(`/org/members/${m.id}`);
      else await api.patch(`/org/members/${m.id}`, { is_active: true });
      members.reload();
    } catch (x) {
      setErr(errorText(x));
    }
  }

  return (
    <div className="space-y-4">
      <ErrorBox message={err ?? members.error?.message} />
      <Card>
        <h2 className="mb-2 font-semibold">Members</h2>
        {!members.data ? (
          <Loading />
        ) : (
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-gray-500">
              <tr>
                <th className="py-1">Name</th>
                <th>Email</th>
                <th>Role</th>
                <th>Department</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {members.data.results.map((m) => (
                <tr key={m.id} className="border-t border-gray-100">
                  <td className="py-1.5">{m.full_name || "—"}</td>
                  <td>{m.email}</td>
                  <td>
                    <Badge tone="blue">{m.role}</Badge>
                  </td>
                  <td>{m.department ?? "—"}</td>
                  <td className="text-right">
                    {!m.is_active && <Badge tone="red">inactive</Badge>}{" "}
                    {m.email === me?.user.email ? (
                      <span className="text-xs text-smoke">you</span>
                    ) : (
                      <button className="text-xs text-brand hover:underline" onClick={() => toggle(m)}>
                        {m.is_active ? "Deactivate" : "Reactivate"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      <Card>
        <h2 className="mb-2 font-semibold">Add member</h2>
        <form onSubmit={add} className="grid gap-3 sm:grid-cols-2">
          <Field label="Email">
            <input type="email" required className={inputClass} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </Field>
          <Field label="Full name">
            <input className={inputClass} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </Field>
          <Field label="Password (new users only)">
            <input type="password" autoComplete="new-password" className={inputClass} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </Field>
          <Field label="Role">
            <select required className={inputClass} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              <option value="">Select…</option>
              {roles.data?.results.map((r) => (
                <option key={r.id} value={r.key}>
                  {r.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Department">
            <select className={inputClass} value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
              <option value="">None</option>
              {depts.data?.results.map((d) => (
                <option key={d.id} value={d.key}>
                  {d.name}
                </option>
              ))}
            </select>
          </Field>
          <div className="flex items-end">
            <Button type="submit">Add member</Button>
          </div>
        </form>
      </Card>
    </div>
  );
}

function RolesTab() {
  const roles = useFetch<Paginated<Role>>("/org/roles?page_size=200");
  const perms = useFetch<{ code: string; description: string }[]>("/org/permissions");
  const [key, setKey] = useState("");
  const [name, setName] = useState("");
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [err, setErr] = useState<string | null>(null);

  async function create(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      await api.post("/org/roles", { key, name, permissions: [...picked] });
      setKey("");
      setName("");
      setPicked(new Set());
      roles.reload();
    } catch (x) {
      setErr(errorText(x));
    }
  }

  return (
    <div className="space-y-4">
      <ErrorBox message={err ?? roles.error?.message} />
      <Card>
        <h2 className="mb-2 font-semibold">Roles</h2>
        {!roles.data ? (
          <Loading />
        ) : (
          <ul className="divide-y divide-gray-100 text-sm">
            {roles.data.results.map((r) => (
              <li key={r.id} className="py-2">
                <div className="flex items-center gap-2">
                  <span className="font-medium">{r.name}</span>
                  <Badge tone={r.is_system ? "gray" : "green"}>{r.is_system ? "system" : "custom"}</Badge>
                </div>
                <p className="mt-1 text-xs text-gray-500">{r.permissions.join(", ")}</p>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <Card>
        <h2 className="mb-2 font-semibold">Create custom role</h2>
        <form onSubmit={create} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Key (letters, numbers, dashes)">
              <input required pattern="[a-zA-Z0-9_\-]+" className={inputClass} value={key} onChange={(e) => setKey(e.target.value)} />
            </Field>
            <Field label="Name">
              <input required className={inputClass} value={name} onChange={(e) => setName(e.target.value)} />
            </Field>
          </div>
          <div className="grid gap-1 sm:grid-cols-2">
            {perms.data?.map((p) => (
              <label key={p.code} className="flex items-start gap-2 text-sm" title={p.description}>
                <input
                  type="checkbox"
                  checked={picked.has(p.code)}
                  onChange={(e) => {
                    const next = new Set(picked);
                    if (e.target.checked) next.add(p.code);
                    else next.delete(p.code);
                    setPicked(next);
                  }}
                />
                <span>
                  <code className="text-xs">{p.code}</code>
                  <span className="block text-xs text-gray-500">{p.description}</span>
                </span>
              </label>
            ))}
          </div>
          <Button type="submit" disabled={picked.size === 0}>
            Create role
          </Button>
        </form>
      </Card>
    </div>
  );
}

function AuditTab() {
  const { data, error, loading } = useFetch<Paginated<AuditEntry>>("/audit-logs?page_size=100");
  if (error) return <ErrorBox message={error.message} />;
  if (loading && !data) return <Loading />;
  if (!data || data.results.length === 0) return <Empty>No audit entries.</Empty>;
  return (
    <Card>
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-gray-500">
          <tr>
            <th className="py-1">When</th>
            <th>Actor</th>
            <th>Action</th>
            <th>Detail</th>
          </tr>
        </thead>
        <tbody>
          {data.results.map((a) => (
            <tr key={a.id} className="border-t border-gray-100 align-top">
              <td className="py-1.5 pr-3 whitespace-nowrap text-xs text-gray-500">{fmtDate(a.created_at)}</td>
              <td className="pr-3">{a.actor ?? "system"}</td>
              <td className="pr-3">
                <code className="text-xs">{a.action}</code>
              </td>
              <td className="text-xs text-gray-600">{Object.keys(a.metadata).length ? JSON.stringify(a.metadata) : a.entity_type}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

export default function AdminPage() {
  const { can } = useAuth();
  const tabs = [
    { id: "settings", label: "Settings", show: can("org.manage") },
    { id: "members", label: "Members", show: can("member.manage") },
    { id: "roles", label: "Roles", show: can("role.manage") },
    { id: "audit", label: "Audit log", show: can("audit.view") },
  ].filter((t) => t.show);
  const [tab, setTab] = useState<string | null>(null);
  const active = tab && tabs.some((t) => t.id === tab) ? tab : tabs[0]?.id;

  return (
    <>
      <PageHeader eyebrow="Administration" title="Organisation" subtitle="Settings, members, roles and the audit trail." />
      <Tabs tabs={tabs.map(({ id, label }) => ({ id, label }))} active={active ?? ""} onChange={setTab} />
      {active === "settings" && <SettingsTab />}
      {active === "members" && <MembersTab />}
      {active === "roles" && <RolesTab />}
      {active === "audit" && <AuditTab />}
      {!active && <Empty>You do not have access to any admin tools.</Empty>}
    </>
  );
}
