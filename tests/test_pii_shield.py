from __future__ import annotations

import pytest

from compliance_harness.core.exceptions import AdapterUnavailableError
from compliance_harness.services.adapters.pii import PIIShieldAdapter
from compliance_harness.services.pii_shield import PIIShieldService


def test_real_llm_pii_shield_redacts_and_restores() -> None:
    adapter = PIIShieldAdapter(enabled=True, fail_mode="closed", region="EU")
    status = adapter.status()
    assert status.installed is True
    assert status.available is True
    assert status.version is not None

    result = adapter.redact("Contact max.mustermann@example.com about IBAN DE89370400440532013000.")
    assert "max.mustermann@example.com" not in result.text
    assert "DE89370400440532013000" not in result.text
    assert result.placeholders >= 2
    assert adapter.restore(result.text, result.mapping) == (
        "Contact max.mustermann@example.com about IBAN DE89370400440532013000."
    )


def test_redact_messages_uses_shared_placeholder_map() -> None:
    service = PIIShieldService(PIIShieldAdapter(enabled=True, fail_mode="closed", region="EU"))
    messages = [
        {"role": "system", "content": "You are a helper."},
        {"role": "user", "content": "My email is max.mustermann@example.com."},
        {"role": "user", "content": "Write to max.mustermann@example.com again."},
    ]
    redacted, mapping, count = service.redact_messages(messages)
    assert messages[1]["content"] == "My email is max.mustermann@example.com."
    assert "max.mustermann@example.com" not in redacted[1]["content"]
    assert "max.mustermann@example.com" not in redacted[2]["content"]
    assert count == len(mapping) == 1

    restored, changed = service.restore_text(redacted[1]["content"], mapping)
    assert changed is True
    assert restored == "My email is max.mustermann@example.com."


def test_disabled_adapter_is_passthrough() -> None:
    service = PIIShieldService(PIIShieldAdapter(enabled=False, fail_mode="closed", region="EU"))
    redacted, mapping, count = service.redact_messages([{"role": "user", "content": "mail a@b.com"}])
    assert redacted == [{"role": "user", "content": "mail a@b.com"}]
    assert mapping == {}
    assert count == 0


def test_invalid_region_reports_unavailable_and_blocks_fail_closed() -> None:
    adapter = PIIShieldAdapter(enabled=True, fail_mode="closed", region="MARS")
    status = adapter.status()
    assert status.installed is True
    assert status.available is False
    assert status.detail
    service = PIIShieldService(adapter)
    with pytest.raises(AdapterUnavailableError) as exc_info:
        service.redact_messages([{"role": "user", "content": "hello"}])
    assert exc_info.value.code == "adapter_unavailable"
