from __future__ import annotations

from typing import Any


class ComplianceError(Exception):
    """Base error. Carries an i18n message key plus structured details for API responses."""

    status_code: int = 400
    code: str = "compliance_error"
    message_key: str = "errors.invalid_request"

    def __init__(
        self,
        message_key: str | None = None,
        *,
        params: dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
        locale: str | None = None,
    ) -> None:
        self.message_key = message_key or type(self).message_key
        self.params = params or {}
        self.details = details or {}
        self.locale = locale
        super().__init__(self.message_key)


class ConfigError(ComplianceError):
    status_code = 500
    code = "config_invalid"
    message_key = "errors.config_invalid"

    def __init__(self, detail: str) -> None:
        super().__init__(params={"detail": detail}, details={"detail": detail})


class InvalidRequestError(ComplianceError):
    status_code = 400
    code = "invalid_request"
    message_key = "errors.invalid_request"


class PurposeError(ComplianceError):
    status_code = 400
    code = "purpose_unknown"
    message_key = "errors.purpose_unknown"


class PolicyViolationError(ComplianceError):
    status_code = 403
    code = "prohibited_practice"
    message_key = "errors.prohibited"


class ApprovalPendingError(ComplianceError):
    status_code = 202
    code = "approval_pending"
    message_key = "errors.approval_pending"


class ApprovalDeniedError(ComplianceError):
    status_code = 403
    code = "approval_denied"
    message_key = "errors.approval_denied"


class ApprovalNotFoundError(ComplianceError):
    status_code = 404
    code = "approval_not_found"
    message_key = "errors.approval_not_found"

    def __init__(self, ticket_id: str, *, locale: str | None = None) -> None:
        super().__init__(params={"ticket_id": ticket_id}, details={"ticket_id": ticket_id}, locale=locale)


class ApprovalConflictError(ComplianceError):
    status_code = 409
    code = "approval_conflict"
    message_key = "errors.approval_conflict"

    def __init__(self, ticket_id: str, status: str, *, locale: str | None = None) -> None:
        super().__init__(
            params={"ticket_id": ticket_id, "status": status},
            details={"ticket_id": ticket_id, "status": status},
            locale=locale,
        )


class ReportUnavailableError(ComplianceError):
    status_code = 501
    code = "report_unavailable"
    message_key = "errors.report_unavailable"

    def __init__(self, report: str, adapter: str, *, locale: str | None = None) -> None:
        super().__init__(
            params={"report": report, "adapter": adapter},
            details={"report": report, "adapter": adapter},
            locale=locale,
        )


class GroundingError(ComplianceError):
    status_code = 422
    code = "grounding_failed"
    message_key = "errors.grounding_failed"


class AdapterError(ComplianceError):
    pass


class AdapterUnavailableError(AdapterError):
    status_code = 503
    code = "adapter_unavailable"
    message_key = "errors.adapter_unavailable"

    def __init__(self, adapter: str, package: str, *, detail: str | None = None) -> None:
        super().__init__(
            params={"adapter": adapter, "package": package},
            details={"adapter": adapter, "package": package, "detail": detail},
        )


class AdapterExecutionError(AdapterError):
    status_code = 502
    code = "adapter_failed"
    message_key = "errors.adapter_failed"

    def __init__(self, adapter: str, detail: str) -> None:
        super().__init__(
            params={"adapter": adapter, "detail": detail},
            details={"adapter": adapter, "detail": detail},
        )


class UpstreamError(ComplianceError):
    status_code = 502
    code = "upstream_failed"
    message_key = "errors.upstream_failed"

    def __init__(self, detail: str) -> None:
        super().__init__(params={"detail": detail}, details={"detail": detail})


class AuditIntegrityError(ComplianceError):
    status_code = 500
    code = "audit_failed"
    message_key = "errors.audit_failed"


class AuthenticationError(ComplianceError):
    status_code = 401
    code = "authentication_required"
    message_key = "errors.authentication_required"


class AuthorizationError(ComplianceError):
    status_code = 403
    code = "authorization_denied"
    message_key = "errors.authorization_denied"

    def __init__(self, *, role: str, locale: str | None = None) -> None:
        super().__init__(params={"role": role}, details={"role": role}, locale=locale)


class RateLimitedError(ComplianceError):
    status_code = 429
    code = "rate_limited"
    message_key = "errors.rate_limited"

    def __init__(self, *, retry_after: int, locale: str | None = None) -> None:
        super().__init__(params={"retry_after": retry_after}, details={"retry_after": retry_after}, locale=locale)
