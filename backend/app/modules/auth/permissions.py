from enum import StrEnum


class Role(StrEnum):
    ADMIN = "Admin"
    MANAGER = "Quality Manager"
    OFFICER = "Quality Officer"


PERMISSIONS = {
    Role.ADMIN: {"overview", "reports", "settings"},
    Role.MANAGER: {"overview", "approvals", "reports", "analytics", "chat", "approve"},
    Role.OFFICER: {
        "overview",
        "complaints",
        "communications",
        "investigations",
        "reports",
        "analytics",
        "chat",
    },
}
