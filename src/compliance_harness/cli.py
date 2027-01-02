import asyncio
import json
import os
from pathlib import Path
from typing import Annotated, Any, NoReturn

import typer

from compliance_harness.config import PolicyConfig
from compliance_harness.core.classifier import RiskClassifier
from compliance_harness.core.exceptions import ComplianceError, ConfigError, InvalidRequestError
from compliance_harness.db.database import Database
from compliance_harness.i18n import Translator
from compliance_harness.main import create_app
from compliance_harness.plugins import load_entry_point_plugins
from compliance_harness.services.adapters import build_adapters
from compliance_harness.services.approvals import ApprovalService
from compliance_harness.services.evidence import build_evidence_bundle, verify_evidence_bundle
from compliance_harness.services.policy_bundle import (
    TenantPolicyRegistry,
    load_policy_file,
    policy_diff,
)
from compliance_harness.services.register import build_purpose_register
from compliance_harness.services.reports import (
    build_audit_export,
    build_cbom,
    build_inventory,
    build_ropa,
    render_audit_export_markdown,
    render_inventory_markdown,
)
from compliance_harness.services.security import ROLES, ApiKeyService
from compliance_harness.services.webhooks import WebhookDispatcher, list_webhook_deliveries
from compliance_harness.telemetry.audit import (
    AuditLog,
    AuditVerification,
    configure_logging,
    verify_audit_checkpoint,
)

app = typer.Typer(
    name="ai-harness",
    help="EU AI Act runtime enforcement and evidence gateway.",
    no_args_is_help=True,
    add_completion=False,
)
audit_app = typer.Typer(help="Audit log operations.", no_args_is_help=True)
app.add_typer(audit_app, name="audit")
report_app = typer.Typer(help="Compliance reports and evidence exports.", no_args_is_help=True)
app.add_typer(report_app, name="report")
keys_app = typer.Typer(help="API key management (hashed keys, RBAC roles, tenant scope).", no_args_is_help=True)
app.add_typer(keys_app, name="keys")
policy_app = typer.Typer(help="Policy-as-code validation, hashing and diffing.", no_args_is_help=True)
app.add_typer(policy_app, name="policy")
webhooks_app = typer.Typer(help="Alert webhook delivery log and retry queue.", no_args_is_help=True)
app.add_typer(webhooks_app, name="webhooks")


@app.callback()
def root(
    ctx: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", envvar="AIH_CONFIG", help="Path to config.yaml (default: ./config.yaml)."),
    ] = None,
) -> None:
    configure_logging(os.environ.get("AIH_LOG_LEVEL", "WARNING"))
    ctx.obj = {"config_path": str(config) if config else None}


def _context(ctx: typer.Context) -> dict[str, object]:
    obj = ctx.obj
    if not isinstance(obj, dict):
        obj = {}
        ctx.obj = obj
    return obj


def _resolve_config_path(ctx: typer.Context) -> Path | None:
    raw = _context(ctx).get("config_path")
    return Path(str(raw)) if raw else None


def _abort(exc: ComplianceError, code: int = 1) -> NoReturn:
    translator = Translator()
    message = translator.translate(exc.message_key, locale=exc.locale, **exc.params)
    typer.echo(f"error: {message}", err=True)
    raise typer.Exit(code=code)


def _load_settings(ctx: typer.Context) -> PolicyConfig:
    try:
        return PolicyConfig.load(_resolve_config_path(ctx))
    except ConfigError as exc:
        _abort(exc)


def _build_classifier(settings: PolicyConfig) -> RiskClassifier:
    try:
        return RiskClassifier(
            settings.rules,
            default_risk_level=settings.default_risk_level,
            default_legal_reference=settings.default_legal_reference,
            plugins=load_entry_point_plugins(),
        )
    except ConfigError as exc:
        _abort(exc)


def _adapter_state(installed: bool, available: bool) -> str:
    if available:
        return "available"
    return "disabled" if installed else "not-installed"


@app.command()
def serve(
    ctx: typer.Context,
    host: Annotated[str | None, typer.Option(help="Bind host (default from config).")] = None,
    port: Annotated[int | None, typer.Option(help="Bind port (default from config).")] = None,
    reload: Annotated[bool, typer.Option("--reload", help="Reload on code changes (development only).")] = False,
) -> None:
    """Start the OpenAI-compatible compliance gateway."""
    import uvicorn

    settings = _load_settings(ctx)
    bind_host = host or settings.service.host
    bind_port = port or settings.service.port
    log_level = settings.service.log_level.lower()
    if reload:
        config_path = _resolve_config_path(ctx)
        if config_path is not None:
            os.environ["AIH_CONFIG"] = str(config_path.resolve())
        uvicorn.run(
            "compliance_harness.main:get_app",
            factory=True,
            host=bind_host,
            port=bind_port,
            reload=True,
            log_level=log_level,
        )
        return
    typer.echo(f"ai-harness listening on http://{bind_host}:{bind_port} (policy {settings.policy_hash[:12]})")
    uvicorn.run(create_app(settings), host=bind_host, port=bind_port, log_level=log_level)


@app.command()
def demo(
    ctx: typer.Context,
    host: Annotated[str | None, typer.Option(help="Bind host (default from config).")] = None,
    port: Annotated[int | None, typer.Option(help="Bind port (default from config).")] = None,
) -> None:
    """Start the gateway with a deterministic mock upstream and sample EU AI Act data (no keys, no network)."""
    import uvicorn

    from compliance_harness.demo import build_demo_settings, prepare_demo_app

    settings = build_demo_settings(config_path=_resolve_config_path(ctx), host=host, port=port)
    app_instance, summary = asyncio.run(prepare_demo_app(settings))
    bind_host = host or settings.service.host
    bind_port = port or settings.service.port
    typer.echo(
        f"demo state: {summary['audit_events']} audit events (chain valid: {bool(summary['audit_valid'])}), "
        f"HITL tickets approved={summary['approved']} pending={summary['pending']} rejected={summary['rejected']}"
    )
    typer.echo(f"console: http://{bind_host}:{bind_port}/console/ | API: http://{bind_host}:{bind_port}/api/v1/health")
    typer.echo("demo mode: deterministic offline mock upstream, auth disabled, no API key required")
    uvicorn.run(app_instance, host=bind_host, port=bind_port, log_level=settings.service.log_level.lower())


@app.command("mcp-serve")
def mcp_serve(ctx: typer.Context) -> None:
    """Run a stdio JSON-RPC 2.0 MCP server exposing classify, simulate and audit-verify tools."""
    from compliance_harness.mcp_server import MCPServer, serve_stdio

    serve_stdio(MCPServer(_load_settings(ctx)))


@app.command("check-config")
def check_config(ctx: typer.Context) -> None:
    """Validate config.yaml, compile classifier rules and report the adapter matrix."""
    settings = _load_settings(ctx)
    _build_classifier(settings)
    registry = build_adapters(settings)
    typer.echo(f"policy_sha256: {settings.policy_hash}")
    typer.echo(f"locales: {', '.join(settings.supported_locales)} (default: {settings.default_locale})")
    typer.echo(f"rules: {len(settings.rules)} | purposes: {len(settings.purposes)}")
    typer.echo("adapters:")
    for status in registry.statuses():
        state = _adapter_state(status.installed, status.available)
        typer.echo(
            f"  - {status.name:<5} enabled={str(status.enabled).lower():<5} state={state:<14} "
            f"fail_mode={status.fail_mode:<6} version={status.version or '-'}"
        )
        if status.detail:
            typer.echo(f"      detail: {status.detail}")
    typer.echo("config: ok")


@app.command()
def inspect(
    ctx: typer.Context,
    text: Annotated[str | None, typer.Argument(help="Optional prompt text to classify.")] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """Inspect the active policy and adapters, or classify a prompt against the risk rules."""
    settings = _load_settings(ctx)
    if text is not None:
        classifier = _build_classifier(settings)
        result = classifier.classify(text)
        payload = result.to_dict()
        if json_output:
            typer.echo(json.dumps(payload, indent=2, ensure_ascii=False))
            return
        typer.echo(f"risk_level: {result.risk_level}")
        typer.echo(f"category: {result.category}")
        typer.echo(f"legal_references: {', '.join(result.legal_references)}")
        typer.echo(f"rule_ids: {', '.join(result.rule_ids) or '-'}")
        for match in result.matches:
            typer.echo(f"  - {match.rule_id}: {', '.join(match.matched_terms)}")
        return

    registry = build_adapters(settings)
    purposes = [purpose.id for purpose in settings.purposes]
    payload = {
        "policy_hash": settings.policy_hash,
        "default_locale": settings.default_locale,
        "supported_locales": list(settings.supported_locales),
        "default_risk_level": settings.default_risk_level,
        "fail_mode_by_risk": settings.fail_mode_by_risk,
        "rules": len(settings.rules),
        "purposes": purposes,
        "adapters": [status.to_dict() for status in registry.statuses()],
    }
    if json_output:
        typer.echo(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    typer.echo(f"policy_sha256: {settings.policy_hash}")
    typer.echo(f"locales: {', '.join(settings.supported_locales)} (default: {settings.default_locale})")
    typer.echo(f"default_risk_level: {settings.default_risk_level}")
    typer.echo(f"fail_mode_by_risk: {json.dumps(settings.fail_mode_by_risk, sort_keys=True)}")
    typer.echo(f"rules: {len(settings.rules)} | purposes: {', '.join(purposes)}")
    for status in registry.statuses():
        state = _adapter_state(status.installed, status.available)
        typer.echo(f"adapter {status.name}: {state} (version={status.version or '-'}, fail_mode={status.fail_mode})")


@app.command("export-register")
def export_register(
    ctx: typer.Context,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write the register JSON to this file."),
    ] = None,
    locale: Annotated[str | None, typer.Option("--locale", help="Locale: de, en or fr.")] = None,
) -> None:
    """Export the Art. 49 / Art. 6(3) purpose register as JSON."""
    settings = _load_settings(ctx)
    translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
    resolved_locale = translator.negotiate(None, locale) if locale else settings.default_locale
    register = build_purpose_register(settings, translator, resolved_locale)
    rendered = json.dumps(register.model_dump(mode="json"), indent=2, ensure_ascii=False)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
        typer.echo(f"wrote {output}")
        return
    typer.echo(rendered)


async def _verify_audit(settings: PolicyConfig) -> AuditVerification:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        audit_log = AuditLog(database.session_factory, signing_key=settings.audit.signing_key, enabled=True)
        return await audit_log.verify()
    finally:
        await database.dispose()


@audit_app.command("verify")
def audit_verify(
    ctx: typer.Context,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """Verify the SHA-256 hash chain of the audit database."""
    settings = _load_settings(ctx)
    verification = asyncio.run(_verify_audit(settings))
    if json_output:
        typer.echo(
            json.dumps(
                {
                    "valid": verification.valid,
                    "event_count": verification.event_count,
                    "head_hash": verification.head_hash,
                    "signature_mode": verification.signature_mode,
                    "broken_at_seq": verification.broken_at_seq,
                    "detail": verification.detail,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
        if verification.valid:
            typer.echo(translator.translate("audit.valid"))
        else:
            typer.echo(
                translator.translate(
                    "audit.invalid",
                    seq=verification.broken_at_seq,
                    detail=verification.detail,
                )
            )
        typer.echo(
            f"events: {verification.event_count} | head: {verification.head_hash} | mode: {verification.signature_mode}"
        )
    if not verification.valid:
        raise typer.Exit(code=1)


async def _audit_checkpoint(settings: PolicyConfig) -> dict[str, Any]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        audit_log = AuditLog(database.session_factory, signing_key=settings.audit.signing_key, enabled=True)
        return await audit_log.checkpoint(policy_sha256=settings.policy_hash)
    finally:
        await database.dispose()


@audit_app.command("checkpoint")
def audit_checkpoint_command(
    ctx: typer.Context,
    out: Annotated[Path | None, typer.Option("--out", "--output", "-o", help="Write the checkpoint JSON to this file.")] = None,
) -> None:
    """Export a signed audit checkpoint (seq, head hash, event count, policy hash) to anchor externally."""
    settings = _load_settings(ctx)
    checkpoint = asyncio.run(_audit_checkpoint(settings))
    rendered = json.dumps(checkpoint, indent=2, ensure_ascii=False)
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered + "\n", encoding="utf-8")
        typer.echo(f"wrote {out}")
    else:
        typer.echo(rendered)
    mode = checkpoint.get("signature_algorithm") or "unsigned"
    typer.echo(
        f"checkpoint: seq={checkpoint['seq']} events={checkpoint['event_count']} "
        f"head={str(checkpoint['head_hash'])[:16]}… signature={mode}"
    )


async def _verify_checkpoint_live(settings: PolicyConfig) -> dict[str, Any]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        audit_log = AuditLog(database.session_factory, signing_key=settings.audit.signing_key, enabled=True)
        verification = await audit_log.verify()
        return {
            "valid": verification.valid,
            "event_count": verification.event_count,
            "head_hash": verification.head_hash,
        }
    finally:
        await database.dispose()


def _verify_checkpoint_bundle(path: Path) -> dict[str, Any]:
    import zipfile

    try:
        with zipfile.ZipFile(path) as archive:
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
    except (OSError, zipfile.BadZipFile, KeyError, ValueError) as exc:
        typer.echo(f"error: cannot read bundle manifest: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    audit = manifest.get("audit") if isinstance(manifest, dict) else None
    if not isinstance(audit, dict):
        typer.echo("error: bundle manifest has no audit section", err=True)
        raise typer.Exit(code=1)
    return {
        "valid": bool(audit.get("valid")),
        "event_count": int(audit.get("event_count", 0)),
        "head_hash": audit.get("head_hash"),
    }


@audit_app.command("verify-checkpoint")
def audit_verify_checkpoint(
    ctx: typer.Context,
    checkpoint_path: Annotated[Path, typer.Argument(help="Path to an archived audit checkpoint JSON.")],
    bundle: Annotated[
        Path | None,
        typer.Option("--bundle", help="Compare against a compliance evidence pack ZIP instead of the live database."),
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """Compare an external checkpoint with the live audit database or an evidence bundle."""
    settings = _load_settings(ctx)
    if not checkpoint_path.is_file():
        typer.echo(f"error: checkpoint not found: {checkpoint_path}", err=True)
        raise typer.Exit(code=1)
    try:
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        typer.echo(f"error: checkpoint is not valid JSON: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    if not isinstance(checkpoint, dict):
        typer.echo("error: checkpoint must be a JSON object", err=True)
        raise typer.Exit(code=1)
    if bundle is not None:
        if not bundle.is_file():
            typer.echo(f"error: bundle not found: {bundle}", err=True)
            raise typer.Exit(code=1)
        observed = _verify_checkpoint_bundle(bundle)
    else:
        observed = asyncio.run(_verify_checkpoint_live(settings))
    result = verify_audit_checkpoint(
        checkpoint, observed=observed, signing_key=settings.audit.signing_key
    )
    if json_output:
        typer.echo(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        typer.echo(f"checkpoint: {'valid' if result['valid'] else 'invalid'}")
        typer.echo(f"reason: {result['reason']}")
        typer.echo(f"signature: {result['signature']}")
        typer.echo(
            f"anchored: seq={result['checkpoint']['seq']} events={result['checkpoint']['event_count']} "
            f"head={result['checkpoint']['head_hash']}"
        )
        typer.echo(
            f"observed: events={result['observed']['event_count']} head={result['observed']['head_hash']} "
            f"chain_valid={result['observed']['valid']}"
        )
    if not result["valid"]:
        raise typer.Exit(code=1)


async def _list_webhook_deliveries(
    settings: PolicyConfig, tenant: str | None, status: str | None, limit: int
) -> list[dict[str, Any]]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        rows, _total = await list_webhook_deliveries(
            database.session_factory, tenant_id=tenant, status=status, limit=limit, offset=0
        )
        return [
            {
                "id": row.id,
                "tenant": row.tenant_id,
                "event": row.event,
                "url": row.url,
                "status": row.status,
                "attempts": row.attempts,
                "last_status_code": row.last_status_code,
                "last_error": row.last_error,
                "created_at": row.created_at.isoformat(),
                "last_attempt_at": row.last_attempt_at.isoformat() if row.last_attempt_at else None,
                "payload": row.payload,
            }
            for row in rows
        ]
    finally:
        await database.dispose()


@webhooks_app.command("list")
def webhooks_list(
    ctx: typer.Context,
    tenant: Annotated[str | None, typer.Option("--tenant", help="Filter by tenant id.")] = None,
    status: Annotated[str | None, typer.Option("--status", help="Filter: pending, delivered or dead_letter.")] = None,
    limit: Annotated[int, typer.Option("--limit", min=1, max=500, help="Maximum rows.")] = 50,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """List persisted alert webhook deliveries (metadata-only payloads)."""
    settings = _load_settings(ctx)
    rows = asyncio.run(_list_webhook_deliveries(settings, tenant, status, limit))
    if json_output:
        typer.echo(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    if not rows:
        typer.echo("no webhook deliveries")
        return
    for row in rows:
        typer.echo(
            f"{row['id']} | tenant={row['tenant']} | event={row['event']} | status={row['status']} | "
            f"attempts={row['attempts']} | http={row['last_status_code'] or '-'} | url={row['url']}"
        )


async def _retry_webhooks(settings: PolicyConfig, tenant: str | None, limit: int) -> dict[str, int]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        dispatcher = WebhookDispatcher(
            settings.webhooks,
            session_factory=database.session_factory,
            secret=settings.webhooks.signing_key,
        )
        try:
            return await dispatcher.retry_failed(tenant_id=tenant, limit=limit)
        finally:
            await dispatcher.aclose()
    finally:
        await database.dispose()


@webhooks_app.command("retry-failed")
def webhooks_retry_failed(
    ctx: typer.Context,
    tenant: Annotated[str | None, typer.Option("--tenant", help="Only retry deliveries for this tenant.")] = None,
    limit: Annotated[int, typer.Option("--limit", min=1, max=500, help="Maximum rows to retry.")] = 100,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """Re-deliver dead-letter webhook rows with fresh signatures and bounded retries."""
    settings = _load_settings(ctx)
    summary = asyncio.run(_retry_webhooks(settings, tenant, limit))
    if json_output:
        typer.echo(json.dumps(summary, indent=2, ensure_ascii=False))
        return
    typer.echo(
        f"attempted: {summary['attempted']} | delivered: {summary['delivered']} | "
        f"dead_letter: {summary['dead_letter']}"
    )


_REPORT_FORMATS = ("json", "md")


def _validate_format(value: str) -> str:
    normalized = value.lower()
    if normalized not in _REPORT_FORMATS:
        _abort(InvalidRequestError(params={"detail": f"format must be one of: {', '.join(_REPORT_FORMATS)}"}))
    return normalized


def _emit_report(content: str, output: Path | None) -> None:
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content.rstrip("\n") + "\n", encoding="utf-8")
        typer.echo(f"wrote {output}")
        return
    typer.echo(content.rstrip("\n"))


async def _inventory_report(settings: PolicyConfig, locale: str) -> dict[str, Any]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
        adapters = build_adapters(settings)
        audit = AuditLog(
            database.session_factory, signing_key=settings.audit.signing_key, enabled=settings.audit.enabled
        )
        approvals = ApprovalService(
            database.session_factory,
            adapters.hitl,
            audit,
            timeout_seconds=settings.adapters.hitl.timeout_seconds,
        )
        return await build_inventory(
            settings=settings,
            translator=translator,
            adapters=adapters,
            audit=audit,
            approvals=approvals,
            locale=locale,
        )
    finally:
        await database.dispose()


async def _audit_export_report(settings: PolicyConfig, limit: int, offset: int) -> dict[str, Any]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        audit = AuditLog(
            database.session_factory, signing_key=settings.audit.signing_key, enabled=settings.audit.enabled
        )
        return await build_audit_export(audit=audit, limit=limit, offset=offset)
    finally:
        await database.dispose()


@report_app.command("inventory")
def report_inventory(
    ctx: typer.Context,
    format: Annotated[str, typer.Option("--format", "-f", help="json or md.")] = "json",
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Write the report to this file.")] = None,
    locale: Annotated[str | None, typer.Option("--locale", help="Locale: de, en or fr.")] = None,
) -> None:
    """Export an Annex IV-style AI system inventory (policy, adapters, purposes, audit, HITL counts)."""
    settings = _load_settings(ctx)
    resolved_format = _validate_format(format)
    translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
    resolved_locale = translator.negotiate(None, locale) if locale else settings.default_locale
    report = asyncio.run(_inventory_report(settings, resolved_locale))
    if resolved_format == "md":
        content = render_inventory_markdown(report, translator, resolved_locale)
    else:
        content = json.dumps(report, indent=2, ensure_ascii=False)
    _emit_report(content, output)


@report_app.command("audit-export")
def report_audit_export(
    ctx: typer.Context,
    format: Annotated[str, typer.Option("--format", "-f", help="json or md.")] = "json",
    limit: Annotated[int, typer.Option("--limit", min=1, max=1000, help="Maximum number of events.")] = 200,
    offset: Annotated[int, typer.Option("--offset", min=0, help="Skip this many events.")] = 0,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Write the export to this file.")] = None,
    locale: Annotated[str | None, typer.Option("--locale", help="Locale: de, en or fr.")] = None,
) -> None:
    """Export a verifiable, hash-only slice of the audit trail."""
    settings = _load_settings(ctx)
    resolved_format = _validate_format(format)
    translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
    resolved_locale = translator.negotiate(None, locale) if locale else settings.default_locale
    report = asyncio.run(_audit_export_report(settings, limit, offset))
    if resolved_format == "md":
        content = render_audit_export_markdown(report, translator, resolved_locale)
    else:
        content = json.dumps(report, indent=2, ensure_ascii=False)
    _emit_report(content, output)


async def _ropa_report(settings: PolicyConfig, tenant: str, locale: str | None) -> dict[str, Any]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
        resolved_locale = translator.negotiate(None, locale) if locale else settings.default_locale
        audit = AuditLog(database.session_factory, signing_key=settings.audit.signing_key, enabled=settings.audit.enabled)
        policy = TenantPolicyRegistry(settings).policy_for(tenant)
        return await build_ropa(
            settings=policy,
            translator=translator,
            audit=audit,
            locale=resolved_locale,
            tenant_id=tenant,
        )
    finally:
        await database.dispose()


@report_app.command("ropa")
def report_ropa(
    ctx: typer.Context,
    out: Annotated[Path | None, typer.Option("--out", "--output", "-o", help="Write the RoPA JSON to this file.")] = None,
    tenant: Annotated[str, typer.Option("--tenant", help="Tenant id to scope audit counts.")] = "default",
    locale: Annotated[str | None, typer.Option("--locale", help="Locale: de, en or fr.")] = None,
) -> None:
    """Export a GDPR Art. 30 Record of Processing Activities (RoPA) as JSON."""
    settings = _load_settings(ctx)
    report = asyncio.run(_ropa_report(settings, tenant, locale))
    _emit_report(json.dumps(report, indent=2, ensure_ascii=False), out)


@report_app.command("cbom")
def report_cbom(
    ctx: typer.Context,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Write the CBOM to this file.")] = None,
) -> None:
    """Export a CycloneDX CBOM from the configured PQC scan root."""
    settings = _load_settings(ctx)
    adapters = build_adapters(settings)
    try:
        cbom = build_cbom(adapters)
    except ComplianceError as exc:
        _abort(exc)
    _emit_report(json.dumps(cbom, indent=2, ensure_ascii=False), output)


async def _create_key(settings: PolicyConfig, tenant: str, role: str, name: str) -> tuple[str, str, str, str, str]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        service = ApiKeyService(database.session_factory)
        record, raw = await service.create_key(tenant_id=tenant, role=role, name=name, created_by="cli")
        return record.id, record.tenant_id, record.role, record.name, raw
    finally:
        await database.dispose()


async def _list_keys(settings: PolicyConfig, tenant: str | None) -> list[dict[str, str | None]]:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        service = ApiKeyService(database.session_factory)
        rows = await service.list_keys(tenant_id=tenant)
        return [
            {
                "id": row.id,
                "tenant": row.tenant_id,
                "name": row.name,
                "role": row.role,
                "prefix": row.key_prefix,
                "status": "revoked" if row.revoked_at is not None else "active",
                "created_at": row.created_at.isoformat(),
                "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
            }
            for row in rows
        ]
    finally:
        await database.dispose()


async def _revoke_key(settings: PolicyConfig, key_id: str) -> bool:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        service = ApiKeyService(database.session_factory)
        record = await service.revoke(key_id)
        return record is not None
    finally:
        await database.dispose()


@keys_app.command("create")
def keys_create(
    ctx: typer.Context,
    tenant: Annotated[str, typer.Option("--tenant", help="Tenant id for the key.")] = "default",
    role: Annotated[str, typer.Option("--role", help="RBAC role: admin, reviewer, auditor or client.")] = "admin",
    name: Annotated[str, typer.Option("--name", help="Human-readable key name.")] = "default",
) -> None:
    """Create an API key. The raw key is printed once; only its SHA-256 hash is stored."""
    settings = _load_settings(ctx)
    if role not in ROLES:
        _abort(InvalidRequestError(params={"detail": f"role must be one of: {', '.join(ROLES)}"}))
    key_id, key_tenant, key_role, key_name, raw = asyncio.run(_create_key(settings, tenant, role, name))
    typer.echo(f"id: {key_id}")
    typer.echo(f"tenant: {key_tenant}")
    typer.echo(f"role: {key_role}")
    typer.echo(f"name: {key_name}")
    typer.echo(f"key: {raw}")
    typer.echo("store this key now: only its SHA-256 hash is kept")


@keys_app.command("list")
def keys_list(
    ctx: typer.Context,
    tenant: Annotated[str | None, typer.Option("--tenant", help="Filter by tenant id.")] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """List API keys (hashes are never shown)."""
    settings = _load_settings(ctx)
    rows = asyncio.run(_list_keys(settings, tenant))
    if json_output:
        typer.echo(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    if not rows:
        typer.echo("no API keys")
        return
    for row in rows:
        typer.echo(
            f"{row['id']} | tenant={row['tenant']} | role={row['role']} | name={row['name']} | "
            f"prefix={row['prefix']} | status={row['status']} | created_at={row['created_at']}"
        )


@keys_app.command("revoke")
def keys_revoke(
    ctx: typer.Context,
    key_id: Annotated[str, typer.Argument(help="API key id to revoke.")],
) -> None:
    """Revoke an API key. Revoked keys are rejected immediately."""
    settings = _load_settings(ctx)
    if not asyncio.run(_revoke_key(settings, key_id)):
        typer.echo(f"error: API key not found: {key_id}", err=True)
        raise typer.Exit(code=1)
    typer.echo(f"revoked: {key_id}")


def _load_policy_file_checked(path: Path) -> PolicyConfig:
    try:
        policy = load_policy_file(path)
        RiskClassifier(
            policy.rules,
            default_risk_level=policy.default_risk_level,
            default_legal_reference=policy.default_legal_reference,
        )
        TenantPolicyRegistry(policy)
        return policy
    except ConfigError as exc:
        _abort(exc)


@policy_app.command("validate")
def policy_validate(
    file: Annotated[Path, typer.Argument(help="Policy config or PolicyBundle YAML file.")],
) -> None:
    """Validate a policy config or versioned PolicyBundle (Pydantic schema, regexes, tenant overrides)."""
    policy = _load_policy_file_checked(file)
    typer.echo(f"policy_sha256: {policy.policy_hash}")
    typer.echo(f"policy_version: {policy.policy_version}")
    typer.echo(
        f"rules: {len(policy.rules)} | purposes: {len(policy.purposes)} | "
        f"tenant_overrides: {len(policy.tenant_overrides)} | exceptions: {len(policy.exceptions)}"
    )
    typer.echo("policy: ok")


@policy_app.command("hash")
def policy_hash(
    file: Annotated[Path, typer.Argument(help="Policy config or PolicyBundle YAML file.")],
) -> None:
    """Print the effective policy SHA-256 hash of a policy file."""
    policy = _load_policy_file_checked(file)
    typer.echo(policy.policy_hash)


@policy_app.command("diff")
def policy_diff_command(
    old: Annotated[Path, typer.Argument(help="Old policy file.")],
    new: Annotated[Path, typer.Argument(help="New policy file.")],
) -> None:
    """Show a structured diff between two policy files."""
    old_policy = _load_policy_file_checked(old)
    new_policy = _load_policy_file_checked(new)
    changes = policy_diff(old_policy, new_policy)
    if not changes:
        typer.echo("no changes")
        return
    symbols = {"added": "+", "removed": "-", "changed": "~"}
    for change in changes:
        symbol = symbols.get(str(change["change"]), "~")
        if change["change"] == "added":
            typer.echo(f"{symbol} {change['path']}: {json.dumps(change['new'], default=str)[:120]}")
        elif change["change"] == "removed":
            typer.echo(f"{symbol} {change['path']}: {json.dumps(change['old'], default=str)[:120]}")
        else:
            typer.echo(
                f"{symbol} {change['path']}: {json.dumps(change['old'], default=str)[:80]} -> "
                f"{json.dumps(change['new'], default=str)[:80]}"
            )
    typer.echo(f"{len(changes)} change(s)")


async def _build_bundle_zip(settings: PolicyConfig, tenant: str, locale: str | None) -> bytes:
    database = Database(settings.service.database_url)
    await database.init()
    try:
        translator = Translator(default_locale=settings.default_locale, supported_locales=settings.supported_locales)
        resolved_locale = translator.negotiate(None, locale) if locale else settings.default_locale
        adapters = build_adapters(settings)
        audit = AuditLog(
            database.session_factory, signing_key=settings.audit.signing_key, enabled=settings.audit.enabled
        )
        approvals = ApprovalService(
            database.session_factory,
            adapters.hitl,
            audit,
            timeout_seconds=settings.adapters.hitl.timeout_seconds,
        )
        policy = TenantPolicyRegistry(settings).policy_for(tenant)
        return await build_evidence_bundle(
            settings=policy,
            translator=translator,
            adapters=adapters,
            audit=audit,
            approvals=approvals,
            locale=resolved_locale,
            tenant_id=tenant,
            signing_key=settings.audit.signing_key,
        )
    finally:
        await database.dispose()


@report_app.command("bundle")
def report_bundle(
    ctx: typer.Context,
    out: Annotated[Path, typer.Option("--out", "-o", help="Output path for the ZIP evidence pack.")] = Path(
        "compliance-evidence-pack.zip"
    ),
    tenant: Annotated[str, typer.Option("--tenant", help="Tenant id to scope audit events and approval counts.")] = "default",
    locale: Annotated[str | None, typer.Option("--locale", help="Locale: de, en or fr.")] = None,
) -> None:
    """Build the signed compliance evidence pack (ZIP) with manifest, Annex IV draft, audit proof and CBOM."""
    settings = _load_settings(ctx)
    data = asyncio.run(_build_bundle_zip(settings, tenant, locale))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    signature_mode = "hmac-sha256" if settings.audit.signing_key else "unsigned"
    typer.echo(f"wrote {out} ({len(data)} bytes, signature: {signature_mode}, tenant: {tenant})")


@report_app.command("verify-bundle")
def report_verify_bundle(
    ctx: typer.Context,
    path: Annotated[Path, typer.Argument(help="Path to a compliance evidence pack ZIP.")],
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON.")] = False,
) -> None:
    """Verify file checksums and the optional HMAC signature of a compliance evidence pack."""
    settings = _load_settings(ctx)
    if not path.is_file():
        typer.echo(f"error: bundle not found: {path}", err=True)
        raise typer.Exit(code=1)
    result = verify_evidence_bundle(path.read_bytes(), signing_key=settings.audit.signing_key)
    if json_output:
        typer.echo(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        status = "valid" if result["valid"] else "invalid"
        typer.echo(f"bundle: {status}")
        typer.echo(f"manifest_schema_version: {result['manifest_schema_version']}")
        typer.echo(f"files_verified: {len(result['files_verified'])}")
        typer.echo(f"signature: {result['signature']} ({result['signature_mode']})")
        for label in ("missing", "mismatched", "unlisted", "errors"):
            if result[label]:
                typer.echo(f"{label}: {json.dumps(result[label], ensure_ascii=False)}")
    if not result["valid"]:
        raise typer.Exit(code=1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
