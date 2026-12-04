const BASE = "/api/v1";
const ORG_KEY = "changedesk.org";

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getOrgSlug(): string | null {
  return typeof window === "undefined" ? null : window.localStorage.getItem(ORG_KEY);
}

export function setOrgSlugStored(slug: string | null) {
  if (typeof window === "undefined") return;
  if (slug) window.localStorage.setItem(ORG_KEY, slug);
  else window.localStorage.removeItem(ORG_KEY);
}

function cookie(name: string): string | null {
  const match = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split("=")[1]) : null;
}

async function ensureCsrf() {
  if (cookie("csrftoken")) return;
  await fetch(`${BASE}/auth/csrf`, { credentials: "same-origin" });
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const org = getOrgSlug();
  if (org) headers["X-Org-Slug"] = org;

  const unsafe = method !== "GET";
  if (unsafe) {
    await ensureCsrf();
    const token = cookie("csrftoken");
    if (token) headers["X-CSRFToken"] = token;
  }

  let payload: BodyInit | undefined;
  if (body instanceof FormData) {
    payload = body; // browser sets the multipart boundary
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { method, headers, body: payload, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the server. Is the backend running?");
  }

  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    /* non-JSON error page */
  }
  if (!res.ok) {
    const err = (data as { error?: { code?: string; message?: string; details?: unknown } } | null)?.error;
    throw new ApiError(res.status, err?.code ?? "error", err?.message ?? `Request failed (${res.status})`, err?.details);
  }
  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  del: <T>(path: string) => request<T>("DELETE", path),
};

/** Turn validation details ({field: ["msg"]}) into readable text. */
export function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.code === "validation_error" && e.details && typeof e.details === "object") {
      const parts = Object.entries(e.details as Record<string, unknown>).map(
        ([k, v]) => `${k}: ${Array.isArray(v) ? v.join(" ") : String(v)}`,
      );
      if (parts.length) return parts.join(" · ");
    }
    return e.message;
  }
  return e instanceof Error ? e.message : "Something went wrong.";
}
