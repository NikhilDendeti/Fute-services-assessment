export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export type OrgInfo = {
  slug: string;
  name: string;
  display_name: string;
  primary_color: string;
  logo_url: string;
  timezone: string;
};

export type Me = {
  user: { id: string; email: string; full_name: string };
  memberships: { org: { slug: string; name: string }; role: { key: string; name: string }; department: string | null }[];
  current: null | {
    org: OrgInfo;
    role: { key: string; name: string };
    department: string | null;
    permissions: string[];
    policy: { require_review_comment: boolean; required_approvals: number };
  };
};

export type Project = {
  id: string;
  code: string;
  name: string;
  description: string;
  status: string;
  latest_version: number | null;
  created_at: string;
};

export type DocVersion = {
  id: string;
  project: string;
  version_number: number;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  content_sha256: string;
  uploaded_by: string | null;
  created_at: string;
};

export type DocVersionDetail = DocVersion & {
  content_text: string;
  facts: { key: string; label: string; value: string }[];
};

export type Comparison = {
  id: string;
  project: string;
  from_version: string;
  to_version: string;
  from_version_number: number;
  to_version_number: number;
  status: "queued" | "running" | "succeeded" | "failed";
  error_code: string;
  error_message: string;
  attempt_count: number;
  change_count: number;
  has_warnings: boolean;
  created_at: string;
  completed_at: string | null;
};

export type Impact = {
  department: string;
  department_name: string;
  suggested_action: string;
  is_inferred: boolean;
  source: "ai" | "rule" | "both";
};

export type Decision = { id: string; decision: "approve" | "reject"; comment: string; decided_by: string | null; created_at: string };

export type Change = {
  id: string;
  project: string;
  project_code: string;
  comparison: string;
  field_key: string;
  field_label: string;
  change_type: "modified" | "added" | "removed";
  old_value: string;
  new_value: string;
  evidence_old: string;
  evidence_new: string;
  evidence_verified: boolean;
  is_inferred: boolean;
  status: "pending" | "approved" | "rejected";
  decided_at: string | null;
  impacts: Impact[];
  created_at: string;
  decisions?: Decision[];
};

export type StateItem = { key: string; label: string; value: string; source: string; change_id: string | null };

export type Alert = {
  id: string;
  kind: "impact" | "review_needed" | "decision";
  title: string;
  href: string;
  change: string | null;
  comparison: string | null;
  project_code: string;
  message: string;
  read_at: string | null;
  created_at: string;
};

export type DemoAccount = { email: string; name: string; org: string; org_name: string; role: string; role_name: string };

export type Department = { id: string; key: string; name: string };

export type OrgSettings = {
  display_name: string;
  primary_color: string;
  logo_url: string;
  timezone: string;
  require_review_comment: boolean;
  ban_self_approval: boolean;
  required_approvals: number;
  use_routing_rules: boolean;
  daily_ai_limit: number;
  max_upload_kb: number;
  ai_model: string;
};

export type Member = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  department: string | null;
  is_active: boolean;
};

export type RoutingRule = {
  id: string;
  department: string;
  department_name: string;
  keyword: string;
  action_template: string;
  is_active: boolean;
};

export type RoutingPreview = {
  field: string;
  routing_enabled: boolean;
  matches: { department: string; department_name: string; keywords: string[] }[];
};

export type Role = { id: string; key: string; name: string; is_system: boolean; permissions: string[] };

export type AuditEntry = {
  id: string;
  action: string;
  actor: string | null;
  entity_type: string;
  entity_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
};
