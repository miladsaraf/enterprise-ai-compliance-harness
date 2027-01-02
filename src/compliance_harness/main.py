from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from compliance_harness import __version__
from compliance_harness.api.routes import approvals as approvals_routes
from compliance_harness.api.routes import audit as audit_routes
from compliance_harness.api.routes import auth as auth_routes
from compliance_harness.api.routes import gateway as gateway_routes
from compliance_harness.api.routes import health as health_routes
from compliance_harness.api.routes import metrics as metrics_routes
from compliance_harness.api.routes import policy as policy_routes
from compliance_harness.api.routes import register as register_routes
from compliance_harness.api.routes import reports as reports_routes
from compliance_harness.api.routes import tools as tools_routes
from compliance_harness.api.routes import webhooks as webhooks_routes
from compliance_harness.config import PolicyConfig
from compliance_harness.core.classifier import RiskClassifier
from compliance_harness.core.exceptions import (
    AuthenticationError,
    ComplianceError,
    InvalidRequestError,
    RateLimitedError,
)
from compliance_harness.core.transparency import TransparencyService
from compliance_harness.db.database import Database
from compliance_harness.i18n import Translator
from compliance_harness.plugins import RulePluginRegistry, load_entry_point_plugins
from compliance_harness.services.adapters import AdapterRegistry, build_adapters
from compliance_harness.services.approvals import ApprovalService
from compliance_harness.services.pii_shield import PIIShieldService
from compliance_harness.services.policy_bundle import TenantPolicyRegistry
from compliance_harness.services.policy_simulator import PolicySimulator
from compliance_harness.services.router import ComplianceRouter, UpstreamClient
from compliance_harness.services.security import ApiKeyService, Principal, RateLimiter, build_rate_limiter
from compliance_harness.services.tools import ToolGovernanceService
from compliance_harness.services.webhooks import WebhookDispatcher
from compliance_harness.telemetry.audit import AuditLog, configure_logging, setup_tracing
from compliance_harness.telemetry.metrics import HarnessMetrics

_DEFAULT_TRANSLATOR = Translator()

_SECURITY_HEADERS: dict[str, str] = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "strict-origin-when-cross-origin",
    "permissions-policy": "camera=(), microphone=(), geolocation=()",
    "cross-origin-opener-policy": "same-origin",
}


class RequestIDMiddleware:
    """Assigns a request id, propagates an incoming X-Request-Id and echoes it on the response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = Headers(scope=scope).get("x-request-id")
        request_id = incoming if incoming and len(incoming) <= 64 else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["x-request-id"] = request_id
            await send(message)

        await self.app(scope, receive, send_with_request_id)


def _error_response(
    exc: ComplianceError,
    *,
    translator: Translator,
    locale: str | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    resolved = translator.negotiate(None, locale or exc.locale)
    message = translator.translate(exc.message_key, locale=resolved, **exc.params)
    compliance: dict[str, Any] = {"locale": resolved}
    compliance.update(exc.details)
    body = {
        "error": {
            "message": message,
            "type": exc.code,
            "code": exc.code,
            "param": exc.params.get("param"),
            "compliance": compliance,
        }
    }
    return JSONResponse(status_code=exc.status_code, content=body, headers=headers)


@dataclass
class AppContainer:
    settings: PolicyConfig
    translator: Translator
    classifier: RiskClassifier
    plugins: RulePluginRegistry
    adapters: AdapterRegistry
    pii: PIIShieldService
    audit: AuditLog
    transparency: TransparencyService
    upstream: UpstreamClient
    router: ComplianceRouter
    database: Database
    approvals: ApprovalService
    tools: ToolGovernanceService
    policies: TenantPolicyRegistry
    api_keys: ApiKeyService
    rate_limiter: RateLimiter
    metrics: HarnessMetrics
    simulator: PolicySimulator
    webhooks: WebhookDispatcher

    async def aclose(self) -> None:
        await self.webhooks.aclose()
        await self.upstream.aclose()
        await self.database.dispose()


def build_container(
    settings: PolicyConfig,
    *,
    upstream_transport: httpx.AsyncBaseTransport | None = None,
    webhook_transport: httpx.AsyncBaseTransport | None = None,
    rate_limiter: RateLimiter | None = None,
) -> AppContainer:
    translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
    plugins = load_entry_point_plugins()
    classifier = RiskClassifier(
        settings.rules,
        default_risk_level=settings.default_risk_level,
        default_legal_reference=settings.default_legal_reference,
        plugins=plugins,
    )
    policies = TenantPolicyRegistry(settings, plugins=plugins)
    metrics = HarnessMetrics()
    adapters = build_adapters(settings)
    pii = PIIShieldService(adapters.pii)
    database = Database(settings.service.database_url)
    webhooks = WebhookDispatcher(
        settings.webhooks,
        transport=webhook_transport,
        session_factory=database.session_factory,
        metrics=metrics,
    )
    audit = AuditLog(
        database.session_factory,
        signing_key=settings.audit.signing_key,
        enabled=settings.audit.enabled,
        webhooks=webhooks,
    )
    transparency = TransparencyService(settings.transparency, default_locale=settings.default_locale)
    upstream = UpstreamClient(
        base_url=settings.upstream.base_url,
        api_key=settings.upstream.api_key,
        timeout_seconds=settings.upstream.timeout_seconds,
        transport=upstream_transport,
    )
    approvals = ApprovalService(
        database.session_factory,
        adapters.hitl,
        audit,
        timeout_seconds=settings.adapters.hitl.timeout_seconds,
        metrics=metrics,
        webhooks=webhooks,
    )
    router = ComplianceRouter(
        policy=settings,
        classifier=classifier,
        adapters=adapters,
        pii=pii,
        audit=audit,
        upstream=upstream,
        transparency=transparency,
        translator=translator,
        approvals=approvals,
        policies=policies,
        metrics=metrics,
        webhooks=webhooks,
    )
    tools = ToolGovernanceService(
        policy=settings,
        classifier=classifier,
        adapters=adapters,
        pii=pii,
        approvals=approvals,
        audit=audit,
        translator=translator,
        policies=policies,
        metrics=metrics,
    )
    api_keys = ApiKeyService(database.session_factory)
    resolved_rate_limiter = rate_limiter or build_rate_limiter(settings.rate_limit)
    simulator = PolicySimulator(
        policies=policies,
        adapters=adapters,
        pii=pii,
        transparency=transparency,
        audit=audit,
        translator=translator,
    )
    return AppContainer(
        settings=settings,
        translator=translator,
        classifier=classifier,
        plugins=plugins,
        adapters=adapters,
        pii=pii,
        audit=audit,
        transparency=transparency,
        upstream=upstream,
        router=router,
        database=database,
        approvals=approvals,
        tools=tools,
        policies=policies,
        api_keys=api_keys,
        rate_limiter=resolved_rate_limiter,
        metrics=metrics,
        simulator=simulator,
        webhooks=webhooks,
    )


class SecurityMiddleware:
    """API key authentication, RBAC principal resolution, tenant rate limiting and security headers."""

    def __init__(self, app: ASGIApp, container: AppContainer) -> None:
        self.app = app
        self.container = container

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path: str = scope.get("path", "")
        method: str = scope.get("method", "GET")
        headers = Headers(scope=scope)
        container = self.container
        protected = (path.startswith("/api/") and path != "/api/v1/health") or path == "/metrics"

        raw_key = headers.get(container.settings.auth.header_name)
        if not raw_key:
            authorization = headers.get("authorization") or ""
            if authorization.lower().startswith("bearer "):
                raw_key = authorization[7:].strip() or None

        principal: Principal | None = None
        if raw_key:
            principal = await container.api_keys.resolve(raw_key)
        # Auth disabled: implicit tenant admin keeps local development frictionless. A bad key that was
        # explicitly presented on a protected route stays unresolved so it is rejected below.
        if (
            principal is None
            and not (protected and container.settings.auth.mode == "required")
            and (not protected or not raw_key)
        ):
            principal = Principal(tenant_id="default", role="admin")

        if protected:
            # A presented key that does not resolve (unknown, malformed or revoked) is always rejected,
            # even when auth.mode is disabled, so revoked keys never fall back to the implicit admin.
            if principal is None and (raw_key or container.settings.auth.mode == "required"):
                reason = "invalid" if raw_key else "missing"
                container.metrics.auth_rejections.labels(reason=reason).inc()
                await self._send_error(
                    scope,
                    receive,
                    send,
                    headers,
                    AuthenticationError(),
                    extra_headers={"www-authenticate": "Bearer"},
                )
                container.metrics.requests.labels(surface=self._surface(path), method=method, status="401").inc()
                return
            if (
                path.startswith("/api/")
                and container.settings.rate_limit.enabled
                and principal is not None
            ):
                allowed, retry_after = container.rate_limiter.consume(principal.tenant_id)
                if not allowed:
                    container.metrics.rate_limit_rejections.inc()
                    seconds = max(1, int(retry_after + 0.999))
                    await self._send_error(
                        scope,
                        receive,
                        send,
                        headers,
                        RateLimitedError(retry_after=seconds),
                        extra_headers={"retry-after": str(seconds)},
                    )
                    container.metrics.requests.labels(
                        surface=self._surface(path), method=method, status="429"
                    ).inc()
                    return

        scope.setdefault("state", {})["principal"] = principal

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                for name, value in _SECURITY_HEADERS.items():
                    response_headers.setdefault(name, value)
                container.metrics.requests.labels(
                    surface=self._surface(path),
                    method=method,
                    status=str(message.get("status", 200)),
                ).inc()
            await send(message)

        await self.app(scope, receive, send_with_security_headers)

    @staticmethod
    def _surface(path: str) -> str:
        if path.startswith("/api/"):
            return "api"
        if path == "/metrics":
            return "metrics"
        if path.startswith("/console"):
            return "console"
        return "other"

    async def _send_error(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        headers: Headers,
        exc: ComplianceError,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        translator = self.container.translator
        locale = translator.negotiate(headers.get("accept-language"))
        response_headers: dict[str, str] = dict(_SECURITY_HEADERS)
        if extra_headers:
            response_headers.update(extra_headers)
        response = _error_response(exc, translator=translator, locale=locale, headers=response_headers)
        await response(scope, receive, send)


def create_app(
    settings: PolicyConfig | None = None,
    *,
    upstream_transport: httpx.AsyncBaseTransport | None = None,
    webhook_transport: httpx.AsyncBaseTransport | None = None,
    config_path: str | Path | None = None,
    rate_limiter: RateLimiter | None = None,
) -> FastAPI:
    resolved_settings = settings or PolicyConfig.load(config_path)
    container = build_container(
        resolved_settings,
        upstream_transport=upstream_transport,
        webhook_transport=webhook_transport,
        rate_limiter=rate_limiter,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        configure_logging(app.state.container.settings.service.log_level)
        setup_tracing("enterprise-ai-compliance-harness")
        await app.state.container.database.init()
        try:
            yield
        finally:
            await app.state.container.aclose()

    app = FastAPI(
        title="Enterprise AI Compliance Harness",
        description=(
            "Runtime enforcement and evidence layer for the EU AI Act (Regulation (EU) 2024/1689) "
            "and GDPR. OpenAI-compatible gateway with risk classification, human approval, "
            "PII redaction, grounding gates and a hash-chained audit log."
        ),
        version=__version__,
        lifespan=lifespan,
        openapi_tags=[
            {"name": "gateway", "description": "OpenAI-compatible chat completions (JSON or SSE) through the compliance pipeline."},
            {"name": "auth", "description": "Caller identity (tenant and role) for the active API key."},
            {"name": "policy", "description": "Policy-as-code validation and dry-run simulation."},
            {"name": "audit", "description": "Audit log verification and signed chain-head checkpoints."},
            {"name": "webhooks", "description": "Persistent alert webhook delivery log and retry status."},
            {"name": "register", "description": "Purpose register (Art. 49 / Art. 6(3))."},
            {"name": "health", "description": "Service status, policy hash and adapter matrix."},
            {"name": "approvals", "description": "Persistent, tenant-scoped human-in-the-loop approval queue (Art. 14)."},
            {"name": "tools", "description": "MCP / tool-call governance with redaction and approval routing."},
            {"name": "reports", "description": "Annex IV inventory, audit export and CycloneDX CBOM reports."},
            {"name": "metrics", "description": "Prometheus metrics in text exposition format."},
        ],
    )
    app.state.container = container

    app.add_middleware(SecurityMiddleware, container=container)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.service.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=[
            "authorization",
            "content-type",
            "accept-language",
            "x-api-key",
            "x-ai-purpose",
            "x-ai-locale",
            "x-request-id",
        ],
        expose_headers=[
            "x-request-id",
            "x-ai-risk-level",
            "x-ai-disclosure",
            "x-ai-audit-hash",
            "x-ai-approval-id",
        ],
    )
    app.add_middleware(RequestIDMiddleware)

    @app.exception_handler(ComplianceError)
    async def _handle_compliance_error(request: Request, exc: ComplianceError) -> JSONResponse:
        translator = getattr(request.app.state, "container", container).translator
        locale = exc.locale or translator.negotiate(request.headers.get("accept-language"))
        headers: dict[str, str] = {}
        if exc.code == "approval_pending" and exc.details.get("approval_id"):
            headers["x-ai-approval-id"] = str(exc.details["approval_id"])
        return _error_response(exc, translator=translator, locale=locale, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        translator = getattr(request.app.state, "container", container).translator
        detail = "; ".join(
            f"{'.'.join(str(part) for part in error.get('loc', []))}: {error.get('msg', 'invalid')}"
            for error in exc.errors()
        )
        wrapped = InvalidRequestError(
            params={"detail": detail},
            details={"detail": detail},
            locale=translator.negotiate(request.headers.get("accept-language")),
        )
        return _error_response(wrapped, translator=translator)

    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        translator = getattr(request.app.state, "container", container).translator
        locale = translator.negotiate(request.headers.get("accept-language"))
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "message": translator.translate("errors.internal_error", locale=locale),
                    "type": "internal_error",
                    "code": "internal_error",
                    "param": None,
                    "compliance": {"locale": locale},
                }
            },
        )

    app.include_router(gateway_routes.router)
    app.include_router(auth_routes.router)
    app.include_router(policy_routes.router)
    app.include_router(audit_routes.router)
    app.include_router(register_routes.router)
    app.include_router(health_routes.router)
    app.include_router(approvals_routes.router)
    app.include_router(tools_routes.router)
    app.include_router(reports_routes.router)
    app.include_router(webhooks_routes.router)
    app.include_router(metrics_routes.router)

    console_dir = Path(__file__).resolve().parent / "console"
    app.mount("/console", StaticFiles(directory=console_dir, html=True), name="console")

    @app.get("/", include_in_schema=False)
    async def root_redirect() -> RedirectResponse:
        return RedirectResponse(url="/console/", status_code=307)

    return app


def get_app() -> FastAPI:
    """Uvicorn factory entry point reading AIH_CONFIG (or ./config.yaml)."""
    return create_app()
