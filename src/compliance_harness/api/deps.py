from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, Request

from compliance_harness.core.exceptions import AuthorizationError
from compliance_harness.services.security import Principal


def get_container(request: Request) -> Any:
    return request.app.state.container


Container = Annotated[Any, Depends(get_container)]


def get_principal(request: Request) -> Principal:
    """Return the authenticated principal set by SecurityMiddleware (or the implicit default admin)."""
    principal = getattr(request.state, "principal", None)
    if isinstance(principal, Principal):
        return principal
    return Principal(tenant_id="default", role="admin")


PrincipalDep = Annotated[Principal, Depends(get_principal)]


def require_roles(*roles: str) -> Callable[[Request], Principal]:
    def _dependency(request: Request) -> Principal:
        principal = get_principal(request)
        if principal.role not in roles:
            container = get_container(request)
            metrics = getattr(container, "metrics", None)
            if metrics is not None:
                metrics.auth_rejections.labels(reason="forbidden").inc()
            locale = container.translator.negotiate(request.headers.get("accept-language"))
            raise AuthorizationError(role=principal.role, locale=locale)
        return principal

    return _dependency


AllRoles = Annotated[Principal, Depends(require_roles("admin", "reviewer", "auditor", "client"))]
ClientRole = Annotated[Principal, Depends(require_roles("admin", "client"))]
ReviewerRole = Annotated[Principal, Depends(require_roles("admin", "reviewer"))]
AuditorRole = Annotated[Principal, Depends(require_roles("admin", "auditor", "reviewer"))]
AdminRole = Annotated[Principal, Depends(require_roles("admin"))]
AdminAuditorRole = Annotated[Principal, Depends(require_roles("admin", "auditor"))]
