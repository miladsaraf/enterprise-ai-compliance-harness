from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response

from compliance_harness.api.deps import AuditorRole, Container
from compliance_harness.services.reports import (
    build_audit_export,
    build_cbom,
    build_inventory,
    render_audit_export_markdown,
    render_inventory_markdown,
)

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


@router.get("/inventory", summary="Annex IV-style AI system inventory (JSON or Markdown)")
async def inventory_report(
    request: Request,
    principal: AuditorRole,
    container: Container,
    format: Literal["json", "md"] = "json",
    locale: str | None = None,
) -> Response:
    resolved = container.translator.negotiate(request.headers.get("accept-language"), locale)
    settings = container.policies.policy_for(principal.tenant_id)
    report = await build_inventory(
        settings=settings,
        translator=container.translator,
        adapters=container.adapters,
        audit=container.audit,
        approvals=container.approvals,
        locale=resolved,
        tenant_id=principal.tenant_id,
    )
    if format == "md":
        return PlainTextResponse(
            render_inventory_markdown(report, container.translator, resolved),
            media_type="text/markdown; charset=utf-8",
        )
    return JSONResponse(content=report)


@router.get("/audit-export", summary="Verifiable hash-only audit trail slice (JSON or Markdown)")
async def audit_export_report(
    request: Request,
    principal: AuditorRole,
    container: Container,
    format: Literal["json", "md"] = "json",
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    locale: str | None = None,
) -> Response:
    resolved = container.translator.negotiate(request.headers.get("accept-language"), locale)
    report = await build_audit_export(
        audit=container.audit,
        limit=limit,
        offset=offset,
        tenant_id=principal.tenant_id,
    )
    if format == "md":
        return PlainTextResponse(
            render_audit_export_markdown(report, container.translator, resolved),
            media_type="text/markdown; charset=utf-8",
        )
    return JSONResponse(content=report)


@router.get("/cbom", summary="CycloneDX CBOM from the configured PQC scan root")
async def cbom_report(principal: AuditorRole, container: Container) -> JSONResponse:
    cbom: dict[str, Any] = build_cbom(container.adapters)
    return JSONResponse(content=cbom)
