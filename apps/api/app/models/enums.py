from __future__ import annotations

from enum import StrEnum


class RoleKey(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    INVITED = "invited"
    SUSPENDED = "suspended"


class AccountStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class ResearchType(StrEnum):
    WEBSITE = "website"
    MARKET = "market"
    COMPETITOR = "competitor"
    BUYING_SIGNALS = "buying_signals"
    SEGMENTATION = "segmentation"
    ICP = "icp"
    DISCOVERY = "discovery"
    CONTACTS = "contacts"
    OPPORTUNITY = "opportunity"
    ASSISTANT = "assistant"
    OUTREACH = "outreach"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class BusinessProfileStatus(StrEnum):
    DRAFT = "draft"
    EXTRACTED = "extracted"
    CONFIRMED = "confirmed"


class IcpStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class LeadStatus(StrEnum):
    NEW = "new"
    ENRICHED = "enriched"
    VERIFIED = "verified"
    QUALIFIED = "qualified"
    DISQUALIFIED = "disqualified"
    CONTACTED = "contacted"
    REPLIED = "replied"
    INTERESTED = "interested"
    MEETING_BOOKED = "meeting_booked"
    OPPORTUNITY = "opportunity"
    CONVERTED = "converted"
    ARCHIVED = "archived"


class VerificationStatus(StrEnum):
    VALID = "valid"
    INVALID = "invalid"
    RISKY = "risky"
    UNKNOWN = "unknown"


class EnrichmentStatus(StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class CampaignStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class CampaignRecipientStatus(StrEnum):
    PENDING = "pending"
    QUEUED = "queued"
    SENT = "sent"
    BOUNCED = "bounced"
    REPLIED = "replied"
    UNSUBSCRIBED = "unsubscribed"
    SKIPPED = "skipped"
    FAILED = "failed"
    COMPLETED = "completed"


class MessageStatus(StrEnum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    SENDING = "sending"
    SENT = "sent"
    DELIVERED = "delivered"
    BOUNCED = "bounced"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DeliveryEventType(StrEnum):
    SENT = "sent"
    DELIVERED = "delivered"
    BOUNCED = "bounced"
    COMPLAINED = "complained"
    OPENED = "opened"
    CLICKED = "clicked"
    FAILED = "failed"


class SuppressionReason(StrEnum):
    UNSUBSCRIBE = "unsubscribe"
    BOUNCE = "bounce"
    COMPLAINT = "complaint"
    MANUAL = "manual"
    OBJECTION = "objection"
    DELETION_REQUEST = "deletion_request"


class SendingProvider(StrEnum):
    RESEND = "resend"
    SMTP = "smtp"


class ConversationStatus(StrEnum):
    OPEN = "open"
    WAITING = "waiting"
    CLOSED = "closed"


class MessageDirection(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class ReplyClassificationValue(StrEnum):
    NOT_INTERESTED = "not_interested"
    INTERESTED = "interested"
    MEETING_REQUEST = "meeting_request"
    OUT_OF_OFFICE = "out_of_office"
    REFERRAL = "referral"
    UNSUBSCRIBE = "unsubscribe"
    BOUNCE = "bounce"
    UNCLASSIFIED = "unclassified"


class ClassifiedBy(StrEnum):
    RULE = "rule"
    AI = "ai"
    MANUAL = "manual"


class OpportunityStatus(StrEnum):
    OPEN = "open"
    WON = "won"
    LOST = "lost"


class MeetingStatus(StrEnum):
    PROPOSED = "proposed"
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class ActivityType(StrEnum):
    EMAIL_SENT = "email_sent"
    REPLY_RECEIVED = "reply_received"
    CALL = "call"
    MEETING = "meeting"
    NOTE = "note"
    STAGE_CHANGE = "stage_change"
    TASK = "task"
    AGENT_RUN = "agent_run"
    SYSTEM = "system"


class UsageEventType(StrEnum):
    AI_REQUEST = "ai_request"
    AI_TOKENS = "ai_tokens"
    DATA_PROVIDER = "data_provider"
    EMAIL_SENT = "email_sent"
    EMAIL_VERIFICATION = "email_verification"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class IntegrationCategory(StrEnum):
    AI = "ai"
    DATA = "data"
    EMAIL = "email"
    CALENDAR = "calendar"
    SEARCH = "search"


class NotificationType(StrEnum):
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    APPROVAL_REQUESTED = "approval_requested"
    REPLY_RECEIVED = "reply_received"
    MEETING = "meeting"
    SYSTEM = "system"


class AgentRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentStepType(StrEnum):
    MODEL_CALL = "model_call"
    TOOL_CALL = "tool_call"
    APPROVAL_REQUEST = "approval_request"


class BackgroundTaskStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


TaskStatus = BackgroundTaskStatus


class BusinessSignalType(StrEnum):
    HIRING = "hiring"
    FUNDING = "funding"
    EXPANSION = "expansion"
    PRODUCT_LAUNCH = "product_launch"
    PARTNERSHIP = "partnership"
    TECHNOLOGY = "technology"
    OTHER = "other"
