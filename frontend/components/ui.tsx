"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";

export function Button({
  variant = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "ghost" }) {
  const styles = {
    primary: "bg-ink text-white hover:bg-brand",
    secondary: "border border-ink text-ink hover:bg-ink hover:text-white",
    danger: "border border-fute text-fute hover:bg-fute hover:text-white",
    ghost: "text-ink hover:bg-sand/50",
  }[variant];
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.14em] transition disabled:cursor-not-allowed disabled:opacity-40 ${styles} ${className}`}
    />
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`border border-sand bg-surface p-5 ${className}`}>{children}</div>;
}

export function Eyebrow({ children }: { children: ReactNode }) {
  return <p className="eyebrow">{children}</p>;
}

export function SectionTitle({ eyebrow, children }: { eyebrow?: string; children: ReactNode }) {
  return (
    <div className="mb-3">
      {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
      <h2 className="display text-xl">{children}</h2>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  eyebrow,
  actions,
}: {
  title: string;
  subtitle?: string;
  eyebrow?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-sand pb-6">
      <div className="max-w-2xl">
        {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
        <h1 className="display mt-1 text-3xl md:text-4xl">{title}</h1>
        {subtitle && <p className="mt-2 text-sm leading-relaxed text-smoke">{subtitle}</p>}
      </div>
      {actions}
    </div>
  );
}

const TONES: Record<string, string> = {
  gray: "border-sand text-smoke",
  green: "border-green-700/40 bg-green-50 text-green-800",
  red: "border-fute/40 bg-red-50 text-fute",
  amber: "border-amber-600/50 bg-amber-50 text-amber-900",
  blue: "border-ink/30 text-ink",
  purple: "border-ink bg-sand/40 text-ink",
};

export function Badge({ children, tone = "gray", title }: { children: ReactNode; tone?: keyof typeof TONES; title?: string }) {
  return (
    <span
      title={title}
      className={`inline-block border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.14em] ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const tone =
    { approved: "green", succeeded: "green", rejected: "red", failed: "red", pending: "amber", running: "blue", queued: "gray" }[
      status
    ] ?? "gray";
  const label = { succeeded: "compared" }[status] ?? status;
  return <Badge tone={tone}>{label}</Badge>;
}

export function ErrorBox({ message }: { message?: string | null }) {
  if (!message) return null;
  return (
    <div role="alert" className="mb-4 border-l-4 border-fute bg-red-50 px-3 py-2 text-sm text-red-900">
      {message}
    </div>
  );
}

export function Notice({ children }: { children: ReactNode }) {
  return <div className="mb-4 border-l-4 border-green-700 bg-green-50 px-3 py-2 text-sm text-green-900">{children}</div>;
}

export function Spinner({ className = "" }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={`inline-block h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
    />
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div role="status" aria-label={label} className="space-y-3 py-6">
      <div className="h-6 w-1/3 animate-pulse bg-sand/60" />
      <div className="h-24 animate-pulse bg-sand/40" />
      <div className="h-24 animate-pulse bg-sand/30" />
    </div>
  );
}

export function NoAccess({ what = "this page" }: { what?: string }) {
  return (
    <div className="border border-sand bg-surface px-6 py-12 text-center">
      <p className="eyebrow">Not available</p>
      <h2 className="display mt-1 text-2xl">You don’t have access to {what}</h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-smoke">
        Your role doesn’t include this. If you think it should, ask your organisation admin.
      </p>
    </div>
  );
}

export function Empty({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="border border-dashed border-sand px-4 py-10 text-center">
      <p className="text-sm text-smoke">{children}</p>
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block text-[11px] font-semibold uppercase tracking-[0.14em] text-smoke">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-smoke">{hint}</span>}
    </label>
  );
}

export const inputClass =
  "w-full border border-sand bg-white px-3 py-2 text-sm outline-none transition focus:border-ink focus:ring-1 focus:ring-ink";

export function Tabs<T extends string>({
  tabs,
  active,
  onChange,
}: {
  tabs: { id: T; label: string; count?: number }[];
  active: T;
  onChange: (id: T) => void;
}) {
  return (
    <div role="tablist" className="mb-6 flex flex-wrap gap-6 border-b border-sand">
      {tabs.map((t) => (
        <button
          key={t.id}
          role="tab"
          aria-selected={active === t.id}
          onClick={() => onChange(t.id)}
          className={`-mb-px border-b-2 pb-2 text-[11px] font-semibold uppercase tracking-[0.16em] transition ${
            active === t.id ? "border-brand text-ink" : "border-transparent text-smoke hover:text-ink"
          }`}
        >
          {t.label}
          {t.count !== undefined && <span className="ml-2 text-smoke">{t.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function fmtDate(iso: string | null | undefined) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
