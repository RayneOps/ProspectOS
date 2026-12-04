from __future__ import annotations

from app.core.errors import ForbiddenError

VIEW = "view"
MANAGE_INTELLIGENCE = "manage_intelligence"
MANAGE_PROSPECTING = "manage_prospecting"
MANAGE_OUTREACH = "manage_outreach"
LAUNCH_CAMPAIGNS = "launch_campaigns"
MANAGE_PIPELINE = "manage_pipeline"
VIEW_ANALYTICS = "view_analytics"
MANAGE_SETTINGS = "manage_settings"
MANAGE_MEMBERS = "manage_members"
MANAGE_BILLING = "manage_billing"

ALL_PERMISSIONS: tuple[str, ...] = (
    VIEW,
    MANAGE_INTELLIGENCE,
    MANAGE_PROSPECTING,
    MANAGE_OUTREACH,
    LAUNCH_CAMPAIGNS,
    MANAGE_PIPELINE,
    VIEW_ANALYTICS,
    MANAGE_SETTINGS,
    MANAGE_MEMBERS,
    MANAGE_BILLING,
)

ROLE_DEFINITIONS: dict[str, dict] = {
    "owner": {
        "name": "Owner",
        "description": "Full control of the account, billing, members, and all workstreams.",
        "permissions": list(ALL_PERMISSIONS),
    },
    "admin": {
        "name": "Admin",
        "description": "Manage workstreams, campaigns, integrations, and members.",
        "permissions": [
            VIEW,
            MANAGE_INTELLIGENCE,
            MANAGE_PROSPECTING,
            MANAGE_OUTREACH,
            LAUNCH_CAMPAIGNS,
            MANAGE_PIPELINE,
            VIEW_ANALYTICS,
            MANAGE_SETTINGS,
            MANAGE_MEMBERS,
        ],
    },
    "member": {
        "name": "Member",
        "description": "Create and edit workstream data; cannot change settings or launch campaigns.",
        "permissions": [
            VIEW,
            MANAGE_INTELLIGENCE,
            MANAGE_PROSPECTING,
            MANAGE_OUTREACH,
            MANAGE_PIPELINE,
            VIEW_ANALYTICS,
        ],
    },
    "viewer": {
        "name": "Viewer",
        "description": "Read-only access to workstream data and analytics.",
        "permissions": [VIEW, VIEW_ANALYTICS],
    },
}


def has_permission(permissions: set[str] | list[str], permission: str) -> bool:
    return permission in permissions


def require_permission(permissions: set[str] | list[str], permission: str) -> None:
    if not has_permission(permissions, permission):
        raise ForbiddenError(
            f"Your role does not include the '{permission}' permission",
            code="permission_denied",
            details={"required_permission": permission},
        )
