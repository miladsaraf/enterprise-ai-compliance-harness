from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request

from compliance_harness.api.deps import get_container
from compliance_harness.config import PolicyConfig
from compliance_harness.core.models import PurposeRegisterEntry, PurposeRegisterResponse
from compliance_harness.i18n import Translator

router = APIRouter(prefix="/api/v1/register", tags=["register"])


def build_purpose_register(
    settings: PolicyConfig,
    translator: Translator,
    locale: str | None = None,
) -> PurposeRegisterResponse:
    """Purpose register for Art. 49 and Art. 6(3) documentation, localized to the requested locale."""
    resolved = translator.negotiate(None, locale) if locale else settings.default_locale
    entries = [
        PurposeRegisterEntry(
            id=purpose.id,
            name=purpose.localized_name(resolved, settings.default_locale),
            description=purpose.localized_description(resolved, settings.default_locale),
            risk_level=purpose.risk_level,
            legal_basis=purpose.legal_basis,
            requires_dpia=purpose.requires_dpia,
            human_oversight=purpose.human_oversight,
            data_categories=list(purpose.data_categories),
        )
        for purpose in sorted(settings.purposes, key=lambda item: item.id)
    ]
    return PurposeRegisterResponse(
        regulation=translator.translate("register.regulation", locale=resolved),
        title=translator.translate("register.title", locale=resolved),
        generated_at=datetime.now(UTC).isoformat(),
        policy_hash=settings.policy_hash,
        locale=resolved,
        purposes=entries,
    )


@router.get(
    "/purposes",
    response_model=PurposeRegisterResponse,
    summary="Purpose register for Art. 49 / Art. 6(3) documentation",
)
async def purposes(request: Request, locale: str | None = None, container: Any = Depends(get_container)) -> PurposeRegisterResponse:
    negotiated = container.translator.negotiate(request.headers.get("accept-language"), locale)
    return build_purpose_register(container.settings, container.translator, negotiated)
