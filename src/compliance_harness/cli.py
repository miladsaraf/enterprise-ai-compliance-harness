import asyncio
import json
import os
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from compliance_harness.api.routes.register import build_purpose_register
from compliance_harness.config import PolicyConfig
from compliance_harness.core.classifier import RiskClassifier
from compliance_harness.core.exceptions import ComplianceError, ConfigError
from compliance_harness.db.database import Database
from compliance_harness.i18n import Translator
from compliance_harness.main import create_app
from compliance_harness.services.adapters import build_adapters
from compliance_harness.telemetry.audit import AuditLog, AuditVerification

app = typer.Typer(
    name="ai-harness",
    help="EU AI Act runtime enforcement and evidence gateway.",
    no_args_is_help=True,
    add_completion=False,
)
audit_app = typer.Typer(help="Audit log operations.", no_args_is_help=True)
app.add_typer(audit_app, name="audit")


@app.callback()
def root(
    ctx: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", envvar="AIH_CONFIG", help="Path to config.yaml (default: ./config.yaml)."),
    ] = None,
) -> None:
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


def main() -> None:
    app()


if __name__ == "__main__":
    main()
