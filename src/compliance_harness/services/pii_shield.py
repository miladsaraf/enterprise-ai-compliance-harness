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


class StreamRestorer:
    """Restores PII placeholders in incremental text without splitting a placeholder across chunks."""

    def __init__(self, service: PIIShieldService, mapping: Mapping[str, str]) -> None:
        self._service = service
        self._mapping = dict(mapping)
        self._buffer = ""
        self.restored = False

    def feed(self, delta: str) -> str:
        self._buffer += delta
        hold_from = self._buffer.rfind("<")
        if hold_from != -1 and ">" not in self._buffer[hold_from:]:
            emit, self._buffer = self._buffer[:hold_from], self._buffer[hold_from:]
        else:
            emit, self._buffer = self._buffer, ""
        if not emit:
            return ""
        text, changed = self._service.restore_text(emit, self._mapping)
        self.restored = self.restored or changed
        return text

    def flush(self) -> str:
        if not self._buffer:
            return ""
        emit, self._buffer = self._buffer, ""
        text, changed = self._service.restore_text(emit, self._mapping)
        self.restored = self.restored or changed
        return text
