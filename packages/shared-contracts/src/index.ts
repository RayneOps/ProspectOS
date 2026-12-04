/**
 * Cross-application contracts for ProspectOS.
 *
 * These values mirror the backend enums in `apps/api/app/models/enums.py`.
 * The FastAPI OpenAPI document is the source of truth for request and response
 * shapes; this file holds stable enums and the shared list/error envelopes used
 * by the web application.
 */

export const ROLES = ["owner", "admin", "member", "viewer"] as const;
export type Role = (typeof ROLES)[number];

export const PERMISSIONS = [
  "view",
  "manage_intelligence",
  "manage_prospecting",
  "manage_outreach",
  "launch_campaigns",
  "manage_pipeline",
  "view_analytics",
  "manage_settings",
  "manage_members",
  "manage_billing",
] as const;
export type Permission = (typeof PERMISSIONS)[number];

export const RESEARCH_TYPES = [
  "website",
  "market",
  "competitor",
  "buying_signals",
  "segmentation",
] as const;
export type ResearchType = (typeof RESEARCH_TYPES)[number];

export const RUN_STATUSES = [
  "queued",
  "running",
  "waiting_approval",
  "succeeded",
  "failed",
  "cancelled",
] as const;
export type RunStatus = (typeof RUN_STATUSES)[number];

export const LEAD_STATUSES = [
  "new",
  "enriched",
  "verified",
  "qualified",
  "disqualified",
  "contacted",
  "replied",
  "interested",
  "meeting_booked",
  "opportunity",
  "converted",
  "archived",
] as const;
export type LeadStatus = (typeof LEAD_STATUSES)[number];

export const VERIFICATION_STATUSES = ["valid", "invalid", "risky", "unknown"] as const;
export type VerificationStatus = (typeof VERIFICATION_STATUSES)[number];

export const CAMPAIGN_STATUSES = [
  "draft",
  "pending_approval",
  "approved",
  "active",
  "paused",
  "completed",
  "cancelled",
] as const;
export type CampaignStatus = (typeof CAMPAIGN_STATUSES)[number];

export const MESSAGE_STATUSES = [
  "draft",
  "scheduled",
  "sending",
  "sent",
  "delivered",
  "bounced",
  "failed",
  "cancelled",
] as const;
export type MessageStatus = (typeof MESSAGE_STATUSES)[number];

export const REPLY_CLASSIFICATIONS = [
  "not_interested",
  "interested",
  "meeting_request",
  "out_of_office",
  "referral",
  "unsubscribe",
  "bounce",
  "unclassified",
] as const;
export type ReplyClassification = (typeof REPLY_CLASSIFICATIONS)[number];

export const OPPORTUNITY_STATUSES = ["open", "won", "lost"] as const;
export type OpportunityStatus = (typeof OPPORTUNITY_STATUSES)[number];

export const MEETING_STATUSES = ["proposed", "scheduled", "completed", "cancelled", "no_show"] as const;
export type MeetingStatus = (typeof MEETING_STATUSES)[number];

export const AGENT_KEYS = [
  "gtm_strategist",
  "market_researcher",
  "icp_analyst",
  "prospecting_agent",
  "enrichment_agent",
  "qualification_agent",
  "outreach_agent",
  "campaign_agent",
  "reply_intelligence_agent",
  "meeting_agent",
  "performance_analyst",
] as const;
export type AgentKey = (typeof AGENT_KEYS)[number];

export const APPROVAL_STATUSES = ["pending", "approved", "rejected", "expired"] as const;
export type ApprovalStatus = (typeof APPROVAL_STATUSES)[number];

export const INTEGRATION_CATEGORIES = ["ai", "data", "email", "calendar", "search"] as const;
export type IntegrationCategory = (typeof INTEGRATION_CATEGORIES)[number];

export interface ListResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: unknown;
    request_id?: string;
  };
}

export interface BackgroundTask {
  id: string;
  task_type: string;
  queue: string;
  status: RunStatus;
  progress: number;
  result: Record<string, unknown> | null;
  error: string | null;
  created_at: string;
  completed_at: string | null;
}
