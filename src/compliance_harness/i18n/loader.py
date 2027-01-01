from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

_BUNDLED_DIR = Path(__file__).resolve().parent


class Translator:
    """YAML catalogue loader with locale negotiation and fallback (requested -> default -> en -> key)."""

    def __init__(
        self,
        directory: Path | None = None,
        *,
        default_locale: str = "de",
        supported_locales: Sequence[str] | None = None,
    ) -> None:
        self._dir = directory or _BUNDLED_DIR
        self.default_locale = default_locale
        discovered = sorted(path.stem for path in self._dir.glob("*.yaml"))
        self.supported_locales = list(supported_locales or discovered)
        self._catalogs: dict[str, dict[str, Any]] = {}
        for locale in self.supported_locales:
            path = self._dir / f"{locale}.yaml"
            if not path.is_file():
                continue
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if isinstance(data, dict):
                self._catalogs[locale] = data

    def has_locale(self, locale: str) -> bool:
        return locale in self._catalogs

    def normalize_locale(self, locale: str | None) -> str:
        if not locale:
            return self.default_locale
        base = locale.replace("_", "-").split("-")[0].strip().lower()
        if base in self.supported_locales and base in self._catalogs:
            return base
        return self.default_locale

    def negotiate(self, accept_language: str | None = None, explicit: str | None = None) -> str:
        if explicit:
            return self.normalize_locale(explicit)
        if accept_language:
            candidates: list[tuple[float, int, str]] = []
            for index, part in enumerate(accept_language.split(",")):
                token, _, quality = part.strip().partition(";q=")
                try:
                    weight = float(quality) if quality else 1.0
                except ValueError:
                    weight = 0.0
                base = token.strip().replace("_", "-").split("-")[0].lower()
                if weight > 0 and base in self.supported_locales and base in self._catalogs:
                    candidates.append((-weight, index, base))
            if candidates:
                candidates.sort()
                return candidates[0][2]
        return self.default_locale

    def translate(self, key: str, locale: str | None = None, **params: Any) -> str:
        resolved = self.normalize_locale(locale)
        value = self._lookup(resolved, key)
        if value is None:
            value = self._lookup(self.default_locale, key)
        if value is None:
            value = self._lookup("en", key)
        if value is None:
            return key
        if params:
            try:
                return value.format(**params)
            except (KeyError, IndexError, ValueError):
                return value
        return value

    def _lookup(self, locale: str, key: str) -> str | None:
        node: Any = self._catalogs.get(locale)
        if not isinstance(node, dict):
            return None
        for part in key.split("."):
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return node if isinstance(node, str) else None

    def missing_keys(self, key: str) -> list[str]:
        return [locale for locale in self.supported_locales if self._lookup(locale, key) is None]
