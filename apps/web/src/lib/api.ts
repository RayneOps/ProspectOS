// All calls go to the ProspectOS API. The access token lives only in memory; the refresh token is an
// httpOnly cookie the browser sends to /auth/* on its own. Nothing secret is written to storage.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public code: string,
    public details?: unknown,
  ) {
    super(message);
  }
}

type Session = { accessToken: string | null; workspaceId: string | null; accountId: string | null };
const session: Session = { accessToken: null, workspaceId: null, accountId: null };
let refreshing: Promise<boolean> | null = null;

export function setAccessToken(token: string | null) {
  session.accessToken = token;
}
export function setWorkspaceId(id: string | null) {
  session.workspaceId = id;
}
export function setAccountId(id: string | null) {
  session.accountId = id;
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    const err = body?.error;
    return new ApiError(err?.message ?? "Something went wrong", res.status, err?.code ?? "error", err?.details);
  } catch {
    return new ApiError("Something went wrong", res.status, "error");
  }
}

function requestRefresh(): Promise<Response> {
  return fetch(`${API_URL}/auth/refresh`, { method: "POST", credentials: "include" });
}

export async function refreshAccessToken(): Promise<boolean> {
  refreshing ??= (async () => {
    try {
      let res = await requestRefresh();
      // Another tab renewed the session a moment ago. The browser now holds its new cookie: try once more.
      if (res.status === 401 && (await res.clone().json().catch(() => null))?.error?.code === "refresh_in_progress") {
        await new Promise((resolve) => setTimeout(resolve, 500));
        res = await requestRefresh();
      }
      if (!res.ok) return false;
      const data = await res.json();
      session.accessToken = data.access_token;
      return true;
    } catch {
      return false;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown; auth?: boolean } = {}): Promise<T> {
  const { json, auth = true, headers, ...rest } = init;
  const build = (): RequestInit => ({
    ...rest,
    credentials: "include",
    headers: {
      ...(json !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(auth && session.accessToken ? { Authorization: `Bearer ${session.accessToken}` } : {}),
      ...(auth && session.accountId ? { "X-Account-ID": session.accountId } : {}),
      ...(auth && session.workspaceId ? { "X-Workspace-ID": session.workspaceId } : {}),
      ...headers,
    },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  });

  let res = await fetch(`${API_URL}${path}`, build());
  if (res.status === 401 && auth && (await refreshAccessToken())) {
    res = await fetch(`${API_URL}${path}`, build());
  }
  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Download a file the API returns (for example a CSV export) as text, with the same auth headers as `api`. */
export async function apiText(path: string): Promise<string> {
  const headers: Record<string, string> = {};
  if (session.accessToken) headers.Authorization = `Bearer ${session.accessToken}`;
  if (session.accountId) headers["X-Account-ID"] = session.accountId;
  if (session.workspaceId) headers["X-Workspace-ID"] = session.workspaceId;
  let res = await fetch(`${API_URL}${path}`, { credentials: "include", headers });
  if (res.status === 401 && (await refreshAccessToken()) && session.accessToken) {
    headers.Authorization = `Bearer ${session.accessToken}`;
    res = await fetch(`${API_URL}${path}`, { credentials: "include", headers });
  }
  if (!res.ok) throw await parseError(res);
  return res.text();
}

// ---- Types mirroring the API schemas -------------------------------------------------------------

export type User = { id: string; email: string; full_name: string; timezone: string };
export type Account = { id: string; name: string; slug: string; plan: string; beta_status: "pending" | "approved" | "suspended" };
export type Workspace = { id: string; name: string; slug: string; is_default: boolean; timezone: string };
export type Me = {
  user: User; account: Account; workspace: Workspace; role: string; permissions: string[];
  email_verified: boolean; accounts: { id: string; name: string; role: string }[];
};

export type BusinessProfile = {
  id: string;
  company_name: string;
  website_url: string | null;
  description: string | null;
  industry: string | null;
  products: string[];
  services: string[];
  target_markets: string[];
  value_proposition: string | null;
  differentiators: string[];
  employee_range: string | null;
  country: string | null;
  confidence: number;
  status: "draft" | "extracted" | "confirmed";
  is_primary: boolean;
  analysis_mode: "ai" | "metadata_only" | null;
  field_status: Record<string, "found_on_site" | "ai_summary" | "edited_by_you">;
  field_quotes: Record<string, string>;
  suggestions: Record<string, { value: string | string[]; found_on_site: boolean; quote: string | null }>;
  confirmed_at: string | null;
  updated_at: string;
};
export type ResearchRun = {
  id: string;
  research_type: string;
  status: "queued" | "running" | "waiting_approval" | "succeeded" | "failed" | "cancelled";
  summary: string | null;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
};
export type ResearchSource = { id: string; url: string; title: string | null; publisher: string | null; excerpt: string | null; confidence: number };
export type ResearchFinding = {
  id: string;
  category: string;
  statement: string;
  evidence: string | null;
  source_id: string | null;
  confidence: number;
  is_inference: boolean;
};
export type ResearchRunDetail = ResearchRun & { sources: ResearchSource[]; findings: ResearchFinding[] };

export type Competitor = {
  id: string; name: string; website_url: string | null; description: string | null; positioning: string | null;
  strengths: string[]; weaknesses: string[]; research_run_id: string | null; created_at: string;
};
export type Segment = {
  id: string; name: string; description: string | null; priority: number; status: "draft" | "accepted" | "rejected";
  criteria: { industries?: string[]; company_sizes?: string[]; regions?: string[]; basis?: string; rationale?: string };
};
export type IcpContent = {
  summary: string; industries: string[]; company_sizes: string[]; regions: string[];
  buyer_roles: string[]; pain_points: string[]; buying_triggers: string[]; exclusions: string[];
};
export type IcpVersion = { version_number: number; content: IcpContent; rationale: string | null; evidence_finding_ids: string[]; created_at: string };
export type Icp = {
  id: string; name: string; description: string | null; status: "draft" | "active" | "archived";
  current_version_number: number; current: IcpVersion | null; updated_at: string;
};
export type IcpDetail = Icp & { versions: IcpVersion[] };

export type KnowledgeItem = {
  id: string; kind: "note" | "file" | "url"; title: string; preview: string; char_count: number;
  source_url: string | null; source_name: string | null; retrieved_at: string | null; created_at: string;
};

export type Member = { membership_id: string; user_id: string; email: string; full_name: string; role: string; status: string };
export type Invite = { id: string; email: string; role: string; expires_at: string; invite_url: string | null; email_sent: boolean };
export type ProviderInfo = { key: string; label: string; configured: boolean; reason: string | null; provides: string[]; limitation?: string };
export type Company = {
  id: string; name: string; domain_normalized: string | null; website_url: string | null; description: string | null;
  country: string | null; linkedin_url: string | null; source_provider: string; source_url: string | null; data_freshness_at: string | null;
};
export type Contact = {
  id: string; company_id: string; full_name: string; title: string | null; email: string | null; linkedin_url: string | null;
  source_provider: string; source_url: string | null; raw_data: { generic?: boolean; confidence?: number };
};
export type Lead = { id: string; status: string; score: number | null; icp_id: string | null; contact: Contact; company: Company; created_at: string };
export type LeadList = { id: string; name: string; description: string | null; member_count: number };
export type Candidate = { name: string; country: string | null; description: string | null; source_provider: string; source_ref: string | null; source_url: string | null };
export type Overview = {
  funnel: { companies: number; contacts: number; leads: number; leads_by_status: Record<string, number>; messages_sent: number; replies: number; meetings: number };
  rates: { label: string; value: number | null; numerator: number; denominator: number; reason: string | null }[];
  research: { runs_by_status: Record<string, number>; competitors: number };
  agents: { runs_by_status: Record<string, number> };
  usage: { window_days: number; by_model: { model: string | null; tokens: number; requests: number }[]; cost: null; cost_note: string };
  recommendations: { id: string; title: string; detail: string; evidence: string; link: string }[];
  notes: string[];
};

export type Criteria = { query: string; countries: string[]; industries: string[]; keywords: string[]; exclusions: string[] };
export type SavedSearch = { id: string; name: string; icp_id: string | null; criteria: Criteria; last_run_at: string | null; last_run_id: string | null; run_count: number; created_at: string };
export type CompanyCandidate = {
  id: string; search_id: string | null; company_id: string | null; found_in_run_id: string | null; name: string; domain: string | null;
  website_url: string | null; description: string | null; country: string | null; city: string | null; industry: string | null;
  employee_range: string | null; source_provider: string; source_url: string | null;
  verification_status: "user_provided" | "website_confirmed" | "unconfirmed"; confidence: number | null;
  evidence: { field: string; value: string; quote: string; url: string }[]; unverified: Record<string, string>;
  fit: "strong" | "partial" | "weak" | "unclear" | null; fit_reasons: { statement: string; quote: string; url: string }[];
  state: "new" | "saved" | "excluded"; first_seen_at: string; last_seen_at: string;
};
export type CandidatePage = { items: CompanyCandidate[]; total: number; page: number; page_size: number };
export type DiscoveryStatus = { search_configured: boolean; search_provider: string | null; search_note: string | null; max_pages_per_run: number; csv_max_rows: number };

export type EmailState = "verified" | "publicly_listed" | "provider_unverified" | "inferred" | "unknown" | "conflicting" | "outdated";
export type Person = {
  id: string; company_id: string; company_name: string; full_name: string; title: string | null; seniority: string | null; function: string | null;
  email: string | null; email_state: EmailState; is_generic_address: boolean; linkedin_url: string | null; source_provider: string;
  source_url: string | null; data_freshness_at: string | null;
  provenance: Record<string, { source: string; url: string | null; quote: string | null; retrieved_at: string; inferred: boolean }>;
  association: { quote: string | null; url: string | null; retrieved_at: string; note?: string }[];
  conflicts: { field: string; existing: string | null; incoming: string | null; source: string; url: string | null; seen_at: string }[];
  role_relevance: "strong" | "partial" | "weak" | "unclear" | null; role_relevance_reason: string | null;
  suppressed: boolean; suppression_reason: string | null; notes: string | null; tags: string[];
};
export type PeoplePage = { items: Person[]; total: number; page: number; page_size: number };
export type CsvPreview = { headers: string[]; suggested_mapping: Record<string, string>; row_count: number; sample: Record<string, string>[]; fields: string[] };

export type Likelihood = "high" | "moderate" | "possible" | "low" | "cannot_assess";
export type OpportunitySummary = {
  id: string; company_id: string; company_name: string; icp_id: string | null; icp_name: string | null; company_fit: string; contact_fit: string | null;
  likelihood: Likelihood; data_confidence: "high" | "medium" | "low"; decision: "open" | "accepted" | "rejected" | "research_more"; assessed_at: string; next_action: string | null;
};
export type OpportunityPage = { items: OpportunitySummary[]; total: number; page: number; page_size: number };
export type Quote = { statement: string; quote: string | null; url: string | null };
export type OpportunityReport = {
  company_fit: { label: string; criteria: { criterion: string; icp: string[]; company_value: string | null; status: "match" | "mismatch" | "unknown"; note: string; source: string }[]; exclusions_hit: string[] };
  contact_fit: { label: string; best: { contact_id: string; name: string; title: string | null; relevance: string; reason: string | null; email: string | null; email_state: string } | null; others: { name: string; title: string | null; relevance: string }[]; gap: boolean; note: string | null };
  need_evidence: (Quote & { pain_point: string | null })[];
  hypotheses: string[];
  buying_signals: (Quote & { type: string; date: string | null; recent: boolean; origin: string })[];
  likelihood: { category: Likelihood; explanation: string; drivers: string[]; counter_indicators: string[] };
  data_confidence: { label: string; reasons: string[] };
  sources: { url: string; title: string | null; retrieved_at: string }[];
  unknowns: string[]; risks: string[]; offer_angle: string | null; recommended_channel: string; next_action: string;
  evidence_gathering: { mode: string; pages_blocked: number; pages_failed: number; rejected: number };
  icp: { id: string; name: string; version: number; status: string };
  last_researched_at: string;
};
export type OpportunityDetail = OpportunitySummary & { report: OpportunityReport; decision_reason: string | null; decided_at: string | null; icp_version_number: number; policy_version: string };

export type DraftBasis = { kind: string; statement: string; evidence: string | null; url: string | null; date: string | null; why: string | null };
export type OutreachDraft = {
  id: string; company_id: string; company_name: string; contact_id: string | null; contact_name: string | null; contact_title: string | null;
  channel: "email" | "linkedin" | "whatsapp"; subject: string | null; body: string; basis: DraftBasis[]; warnings: string[];
  versions: { subject: string | null; body: string; saved_at: string }[]; edited: boolean; status: "draft" | "approved" | "rejected";
  status_reason: string | null; created_at: string; decided_at: string | null; opportunity_id: string | null;
};
export type DraftPage = { items: OutreachDraft[]; total: number; page: number; page_size: number };
export type AssistantAction = { action: "draft_outreach" | "assess_company" | "find_people"; company_id: string; contact_id?: string; icp_id?: string; channel?: string; reason: string; status: "proposed" | "approved" | "dismissed"; run_id?: string };
export type AssistantTask = {
  id: string; request: string; status: "queued" | "running" | "succeeded" | "failed" | "needs_input" | "cancelled"; intent: string | null;
  steps: { step: string; detail: string; at: string }[]; error: string | null; parent_task_id: string | null; created_at: string; completed_at: string | null;
  result: { answer?: string; citations?: { kind: string; id: string }[]; proposed_actions?: AssistantAction[]; clarifying_question?: string | null; data_gaps?: string[]; dropped_unverifiable_items?: number; limits?: string };
};
export type AssistantPage = { items: AssistantTask[]; total: number; page: number; page_size: number };

export type PipelineStatus = "new" | "researching" | "qualified" | "disqualified" | "contacted" | "opportunity" | "won" | "lost";
export type PipelineItem = {
  id: string; company_id: string; company_name: string; contact_id: string | null; contact_name: string | null; status: PipelineStatus;
  owner_user_id: string | null; owner_email: string | null; next_action: string | null; follow_up_on: string | null; overdue: boolean;
  notes: string | null; outcome: string | null; contacted_at: string | null; source: string; updated_at: string;
};
export type PipelinePage = { items: PipelineItem[]; total: number; page: number; page_size: number };
export type PipelineEvent = { id: string; kind: string; summary: string; user_email: string | null; created_at: string };
export type WorkspaceReport = {
  workspace: { id: string; name: string }; generated_at: string;
  records: { companies: number; people: number; assessments: number; drafts: number; drafts_approved: number };
  pipeline: Record<PipelineStatus, number>; note: string;
};

export async function downloadFile(path: string, filename: string, type = "text/csv"): Promise<void> {
  const text = await apiText(path);
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a"); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url);
}
export type Template = { id: string; name: string; channel: "email" | "linkedin" | "whatsapp"; guidance: string };
export type Approval = {
  id: string; target_type: "draft" | "opportunity"; target_id: string; title: string; message: string | null;
  status: "pending" | "approved" | "changes_requested" | "withdrawn"; response: string | null; requested_by: string | null; reviewer: string | null;
  created_at: string; decided_at: string | null;
};
export type ActivityItem = { at: string; who: string | null; kind: string; summary: string };
export type CompareRow = {
  company_id: string; company: string; country: string | null; industry: string | null; assessed: boolean; assessed_at: string | null; company_fit: string | null;
  contact_fit: string | null; likelihood: string | null; data_confidence: string | null; decision: string | null; need_evidence: number; dated_signals: number;
  unknowns: number; risks: number; top_need: string | null; next_action: string | null; pipeline_status: string | null; people: number;
};
