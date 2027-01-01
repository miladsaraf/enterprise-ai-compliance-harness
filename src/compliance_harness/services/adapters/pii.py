from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from compliance_harness.services.adapters.protocols import OptionalAdapter, RedactionResult


class PIIShieldAdapter(OptionalAdapter):
    """llm-pii-shield adapter: reversible redaction of personal data before inference."""

    name = "pii"
    package = "llm-pii-shield"
    import_name = "llm_pii_shield"

    def __init__(self, *, enabled: bool, fail_mode: str, region: str = "EU") -> None:
        super().__init__(enabled=enabled, fail_mode=fail_mode)  # type: ignore[arg-type]
        self.region = region
        self._shield: Any | None = None
        self._shield_error: str | None = None

    def _shield_instance(self) -> Any:
        if self._shield is None and self._shield_error is None:
            module = self._require_module()
            try:
                shield_cls = module.Shield
                self._shield = shield_cls.for_region(self.region)
            except Exception as exc:  # noqa: BLE001 - surface any third-party init failure via adapter status
                self._shield_error = f"{type(exc).__name__}: {exc}"
        if self._shield is None:
            from compliance_harness.core.exceptions import AdapterUnavailableError

            raise AdapterUnavailableError(self.name, self.package, detail=self._shield_error)
        return self._shield

    def _probe(self, module: Any) -> str | None:
        try:
            self._shield_instance()
        except Exception as exc:  # noqa: BLE001 - includes AdapterUnavailableError for invalid regions
            return str(exc) or None
        return None

    def redact(self, text: str) -> RedactionResult:
        shield = self._shield_instance()
        try:
            redacted, mapping = shield.redact(text)
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
        return RedactionResult(text=redacted, mapping=dict(mapping), placeholders=len(mapping))

    def redact_many(self, texts: list[str]) -> tuple[list[str], dict[str, str]]:
        """Redact several texts with one shared placeholder counter so mappings never collide."""
        shield = self._shield_instance()
        if not texts:
            return [], {}
        payload = {f"t{index}": text for index, text in enumerate(texts)}
        try:
            redacted, mapping = shield.redact_dict(payload)
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
        return [redacted[f"t{index}"] for index in range(len(texts))], dict(mapping)

    def restore(self, text: str, mapping: Mapping[str, str]) -> str:
        shield = self._shield_instance()
        try:
            return shield.restore(text, dict(mapping))
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
