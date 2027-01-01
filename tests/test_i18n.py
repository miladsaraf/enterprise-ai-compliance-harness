from __future__ import annotations

import pytest

from compliance_harness.i18n import Translator


@pytest.fixture
def translator() -> Translator:
    return Translator(default_locale="de", supported_locales=["de", "en", "fr"])


@pytest.mark.parametrize(
    ("key", "param"),
    [
        ("errors.prohibited", {"rule_ids": "art5_social_scoring"}),
        ("errors.purpose_unknown", {"purpose_id": "demo"}),
        ("errors.invalid_request", {"detail": "x"}),
        ("errors.stream_not_supported", {}),
        ("errors.approval_pending", {"approval_id": "abc"}),
        ("errors.approval_denied", {}),
        ("errors.grounding_failed", {"score": "0.30"}),
        ("errors.adapter_unavailable", {"adapter": "pii", "package": "llm-pii-shield"}),
        ("errors.adapter_failed", {"adapter": "pii", "detail": "boom"}),
        ("errors.upstream_failed", {"detail": "timeout"}),
        ("errors.audit_failed", {}),
        ("errors.config_invalid", {"detail": "bad"}),
        ("errors.internal_error", {}),
        ("register.title", {}),
        ("register.regulation", {}),
        ("audit.valid", {}),
    ],
)
def test_all_catalogues_have_every_key(translator: Translator, key: str, param: dict[str, object]) -> None:
    assert translator.missing_keys(key) == []
    for locale in ("de", "en", "fr"):
        message = translator.translate(key, locale=locale, **param)
        assert message and message != key
        assert "{" not in message


def test_unknown_locale_falls_back_to_default(translator: Translator) -> None:
    assert translator.translate("register.title", locale="es") == "Verzeichnis der KI-Verwendungszwecke"
    assert translator.translate("register.title", locale="fr") == "Registre des finalités des systèmes d'IA"


def test_missing_key_returns_key(translator: Translator) -> None:
    assert translator.translate("does.not.exist", locale="en") == "does.not.exist"


def test_negotiate_accept_language_with_quality(translator: Translator) -> None:
    assert translator.negotiate("fr-CA;q=0.9, en;q=0.5") == "fr"
    assert translator.negotiate("es-ES, en-GB;q=0.8, de;q=0.4") == "en"
    assert translator.negotiate("es-ES") == "de"
    assert translator.negotiate(None) == "de"
    assert translator.negotiate("en-US", explicit="fr") == "fr"
    assert translator.negotiate("en-US", explicit="es") == "de"


def test_normalize_locale_variants(translator: Translator) -> None:
    assert translator.normalize_locale("de-DE") == "de"
    assert translator.normalize_locale("FR_ch") == "fr"
    assert translator.normalize_locale(None) == "de"
