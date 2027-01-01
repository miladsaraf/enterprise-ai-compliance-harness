from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from compliance_harness.services.adapters.pii import PIIShieldAdapter


class PIIShieldService:
    """Applies reversible PII redaction across a whole message list with one shared placeholder map."""

    def __init__(self, adapter: PIIShieldAdapter) -> None:
        self.adapter = adapter

    @property
    def enabled(self) -> bool:
        return self.adapter.enabled

    def redact_messages(
        self, messages: Sequence[Mapping[str, Any]]
    ) -> tuple[list[dict[str, Any]], dict[str, str], int]:
        copied = [dict(message) for message in messages]
        if not self.adapter.enabled:
            return copied, {}, 0
        positions = [index for index, message in enumerate(copied) if isinstance(message.get("content"), str)]
        if not positions:
            return copied, {}, 0
        texts = [str(copied[index]["content"]) for index in positions]
        redacted_texts, mapping = self.adapter.redact_many(texts)
        for index, text in zip(positions, redacted_texts, strict=True):
            copied[index]["content"] = text
        return copied, mapping, len(mapping)

    def restore_text(self, text: str, mapping: Mapping[str, str]) -> tuple[str, bool]:
        if not self.adapter.enabled or not mapping:
            return text, False
        return self.adapter.restore(text, mapping), True
