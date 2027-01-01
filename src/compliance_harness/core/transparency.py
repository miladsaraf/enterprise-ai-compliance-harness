from __future__ import annotations

from compliance_harness.config import RiskLevel, TransparencyConfig


class TransparencyService:
    """Art. 50 disclosure texts resolved per locale with fallback to the default locale."""

    def __init__(self, config: TransparencyConfig, *, default_locale: str = "de") -> None:
        self._config = config
        self._default_locale = default_locale

    def disclosure(self, locale: str, *, synthetic: bool = False) -> str:
        notices = self._config.synthetic_notice if synthetic else self._config.disclosures
        if not notices:
            notices = self._config.disclosures
        return notices.get(locale) or notices.get(self._default_locale) or next(iter(notices.values()), "")

    @staticmethod
    def response_headers(
        *,
        request_id: str,
        risk_level: RiskLevel,
        disclosure: str,
        audit_hash: str | None = None,
    ) -> dict[str, str]:
        headers = {
            "x-request-id": request_id,
            "x-ai-risk-level": risk_level,
            "x-ai-disclosure": disclosure,
        }
        if audit_hash:
            headers["x-ai-audit-hash"] = audit_hash
        return headers
