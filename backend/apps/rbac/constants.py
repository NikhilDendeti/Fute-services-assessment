"""Permission codes and the seeded system roles. Code checks permissions, never role names."""


class Perm:
    PROJECT_VIEW = "project.view"
    PROJECT_MANAGE = "project.manage"
    VERSION_VIEW = "version.view"
    VERSION_UPLOAD = "version.upload"
    COMPARISON_VIEW = "comparison.view"
    COMPARISON_RUN = "comparison.run"
    CHANGE_VIEW_PENDING = "change.view_pending"
    CHANGE_VIEW_APPROVED = "change.view_approved"
    CHANGE_REVIEW = "change.review"
    ALERT_VIEW = "alert.view"
    ORG_VIEW = "org.view"
    ORG_MANAGE = "org.manage"
    MEMBER_MANAGE = "member.manage"
    ROLE_MANAGE = "role.manage"
    DEPARTMENT_MANAGE = "department.manage"
    AUDIT_VIEW = "audit.view"


ALL_PERMISSIONS = {
    Perm.PROJECT_VIEW: "View projects",
    Perm.PROJECT_MANAGE: "Create and edit projects",
    Perm.VERSION_VIEW: "View document versions",
    Perm.VERSION_UPLOAD: "Upload document versions",
    Perm.COMPARISON_VIEW: "View AI comparisons",
    Perm.COMPARISON_RUN: "Run and retry AI comparisons",
    Perm.CHANGE_VIEW_PENDING: "View pending and rejected changes",
    Perm.CHANGE_VIEW_APPROVED: "View approved changes and the feed",
    Perm.CHANGE_REVIEW: "Approve or reject changes",
    Perm.ALERT_VIEW: "View own alerts",
    Perm.ORG_VIEW: "View organisation and departments",
    Perm.ORG_MANAGE: "Edit organisation settings",
    Perm.MEMBER_MANAGE: "Manage members",
    Perm.ROLE_MANAGE: "Manage roles",
    Perm.DEPARTMENT_MANAGE: "Manage departments",
    Perm.AUDIT_VIEW: "View audit log",
}

_BASE = [Perm.PROJECT_VIEW, Perm.ALERT_VIEW, Perm.ORG_VIEW, Perm.CHANGE_VIEW_APPROVED]

SYSTEM_ROLES = {
    "org_admin": {"name": "Org Admin", "permissions": list(ALL_PERMISSIONS)},
    "designer": {
        "name": "Designer",
        "permissions": _BASE
        + [Perm.VERSION_VIEW, Perm.VERSION_UPLOAD, Perm.COMPARISON_VIEW, Perm.COMPARISON_RUN, Perm.CHANGE_VIEW_PENDING],
    },
    "reviewer": {
        "name": "Reviewer",
        "permissions": _BASE
        + [Perm.VERSION_VIEW, Perm.COMPARISON_VIEW, Perm.CHANGE_VIEW_PENDING, Perm.CHANGE_REVIEW],
    },
    "marketing": {"name": "Marketing", "permissions": list(_BASE)},
    "sales": {"name": "Sales", "permissions": list(_BASE)},
}
