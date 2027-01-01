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
from compliance_harness.api.routes import gateway as gateway_routes
from compliance_harness.api.routes import health as health_routes
from compliance_harness.api.routes import register as register_routes
from compliance_harness.api.routes import reports as reports_routes
from compliance_harness.api.routes import tools as tools_routes
from compliance_harness.config import PolicyConfig
from compliance_harness.core.classifier import RiskClassifier
from compliance_harness.core.exceptions import ComplianceError, InvalidRequestError
from compliance_harness.core.transparency import TransparencyService
from compliance_harness.db.database import Database
from compliance_harness.i18n import Translator
from compliance_harness.services.adapters import AdapterRegistry, build_adapters
from compliance_harness.services.approvals import ApprovalService
from compliance_harness.services.pii_shield import PIIShieldService
from compliance_harness.services.router import ComplianceRouter, UpstreamClient
from compliance_harness.services.tools import ToolGovernanceService
from compliance_harness.telemetry.audit import AuditLog, configure_logging, setup_tracing

_DEFAULT_TRANSLATOR = Translator()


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


@dataclass
class AppContainer:
    settings: PolicyConfig
    translator: Translator
    classifier: RiskClassifier
    adapters: AdapterRegistry
    pii: PIIShieldService
    audit: AuditLog
    transparency: TransparencyService
    upstream: UpstreamClient
    router: ComplianceRouter
    database: Database
    approvals: ApprovalService
    tools: ToolGovernanceService

    async def aclose(self) -> None:
        await self.upstream.aclose()
        await self.database.dispose()


def build_container(
    settings: PolicyConfig,
    *,
    upstream_transport: httpx.AsyncBaseTransport | None = None,
) -> AppContainer:
    translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
    classifier = RiskClassifier(
        settings.rules,
        default_risk_level=settings.default_risk_level,
        default_legal_reference=settings.default_legal_reference,
    )
    adapters = build_adapters(settings)
    pii = PIIShieldService(adapters.pii)
    database = Database(settings.service.database_url)
    audit = AuditLog(database.session_factory, signing_key=settings.audit.signing_key, enabled=settings.audit.enabled)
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
    )
    tools = ToolGovernanceService(
        policy=settings,
        classifier=classifier,
        adapters=adapters,
        pii=pii,
        approvals=approvals,
        audit=audit,
        translator=translator,
    )
    return AppContainer(
        settings=settings,
        translator=translator,
        classifier=classifier,
        adapters=adapters,
        pii=pii,
        audit=audit,
        transparency=transparency,
        upstream=upstream,
        router=router,
        database=database,
        approvals=approvals,
        tools=tools,
    )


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


def create_app(
    settings: PolicyConfig | None = None,
    *,
    upstream_transport: httpx.AsyncBaseTransport | None = None,
    config_path: str | Path | None = None,
) -> FastAPI:
    resolved_settings = settings or PolicyConfig.load(config_path)
    container = build_container(resolved_settings, upstream_transport=upstream_transport)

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
            {"name": "gateway", "description": "OpenAI-compatible chat completions through the compliance pipeline."},
            {"name": "audit", "description": "Audit log verification."},
            {"name": "register", "description": "Purpose register (Art. 49 / Art. 6(3))."},
            {"name": "health", "description": "Service status, policy hash and adapter matrix."},
            {"name": "approvals", "description": "Persistent human-in-the-loop approval queue (Art. 14)."},
            {"name": "tools", "description": "MCP / tool-call governance with redaction and approval routing."},
            {"name": "reports", "description": "Annex IV inventory, audit export and CycloneDX CBOM reports."},
        ],
    )
    app.state.container = container

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.service.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["x-request-id", "x-ai-risk-level", "x-ai-disclosure", "x-ai-audit-hash"],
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
    app.include_router(audit_routes.router)
    app.include_router(register_routes.router)
    app.include_router(health_routes.router)
    app.include_router(approvals_routes.router)
    app.include_router(tools_routes.router)
    app.include_router(reports_routes.router)

    console_dir = Path(__file__).resolve().parent / "console"
    app.mount("/console", StaticFiles(directory=console_dir, html=True), name="console")

    @app.get("/", include_in_schema=False)
    async def root_redirect() -> RedirectResponse:
        return RedirectResponse(url="/console/", status_code=307)

    return app


def get_app() -> FastAPI:
    """Uvicorn factory entry point reading AIH_CONFIG (or ./config.yaml)."""
    return create_app()
