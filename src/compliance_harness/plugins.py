from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import metadata
from typing import Protocol

import structlog

from compliance_harness.config import RISK_ORDER, RiskLevel

_logger = structlog.get_logger("compliance_harness.plugins")

_RULE_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{1,127}$")
_PLUGIN_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_ENTRY_POINT_GROUP = "compliance_harness.rules"


@dataclass(frozen=True, slots=True)
class PluginRuleMatch:
    """Deterministic match returned by a rule plugin.

    The shape mirrors a YAML classifier match so the surrounding pipeline treats plugin rules
    exactly like built-in rules for risk escalation, legal references and audit metadata.
    """

    rule_id: str
    risk_level: RiskLevel
    category: str
    legal_reference: str
    description: str = ""
    matched_terms: tuple[str, ...] = ()


class RulePlugin(Protocol):
    """Protocol for custom deterministic compliance rules.

    Implementations must be pure and synchronous: return matches without network, model calls
    or side effects. Exceptions and malformed matches are isolated by the registry so a broken
    plugin can never break request handling.
    """

    plugin_id: str

    def evaluate(self, text: str) -> Sequence[PluginRuleMatch]: ...


class RulePluginRegistry:
    """Ordered registry of rule plugins with defensive validation and failure isolation."""

    def __init__(self) -> None:
        self._plugins: dict[str, RulePlugin] = {}
        self._order: list[str] = []

    def register(self, plugin: RulePlugin) -> None:
        plugin_id = getattr(plugin, "plugin_id", None)
        if not isinstance(plugin_id, str) or not _PLUGIN_ID_PATTERN.match(plugin_id):
            raise ValueError("plugin_id must be a lowercase identifier (a-z, 0-9, '.', '_', '-')")
        if not callable(getattr(plugin, "evaluate", None)):
            raise TypeError(f"rule plugin '{plugin_id}' must define an evaluate(text) method")
        if plugin_id in self._plugins:
            raise ValueError(f"rule plugin already registered: {plugin_id}")
        self._plugins[plugin_id] = plugin
        self._order.append(plugin_id)

    def unregister(self, plugin_id: str) -> bool:
        if plugin_id not in self._plugins:
            return False
        del self._plugins[plugin_id]
        self._order.remove(plugin_id)
        return True

    @property
    def plugins(self) -> tuple[RulePlugin, ...]:
        return tuple(self._plugins[plugin_id] for plugin_id in self._order)

    @property
    def plugin_ids(self) -> tuple[str, ...]:
        return tuple(self._order)

    def __len__(self) -> int:
        return len(self._plugins)

    def __bool__(self) -> bool:
        return bool(self._plugins)

    def evaluate(self, text: str) -> tuple[PluginRuleMatch, ...]:
        matches: list[PluginRuleMatch] = []
        for plugin_id in self._order:
            plugin = self._plugins[plugin_id]
            try:
                raw_matches = plugin.evaluate(text)
                candidate_matches = tuple(raw_matches) if raw_matches is not None else ()
            except Exception as exc:  # noqa: BLE001 - plugin failures must never break requests
                _logger.warning("rule_plugin_failed", plugin_id=plugin_id, error=str(exc))
                continue
            for candidate in candidate_matches:
                normalized = _normalize_match(plugin_id, candidate)
                if normalized is not None:
                    matches.append(normalized)
        return tuple(matches)


def _normalize_match(plugin_id: str, candidate: object) -> PluginRuleMatch | None:
    if not isinstance(candidate, PluginRuleMatch):
        _logger.warning("rule_plugin_invalid_match", plugin_id=plugin_id, reason="not_a_PluginRuleMatch")
        return None
    if not _RULE_ID_PATTERN.match(candidate.rule_id):
        _logger.warning("rule_plugin_invalid_match", plugin_id=plugin_id, reason="invalid_rule_id")
        return None
    if candidate.risk_level not in RISK_ORDER:
        _logger.warning("rule_plugin_invalid_match", plugin_id=plugin_id, reason="invalid_risk_level")
        return None
    if not candidate.category.strip() or not candidate.legal_reference.strip():
        _logger.warning("rule_plugin_invalid_match", plugin_id=plugin_id, reason="missing_metadata")
        return None
    terms = tuple(str(term).strip() for term in candidate.matched_terms if str(term).strip())
    return PluginRuleMatch(
        rule_id=candidate.rule_id,
        risk_level=candidate.risk_level,
        category=candidate.category.strip(),
        legal_reference=candidate.legal_reference.strip(),
        description=candidate.description.strip(),
        matched_terms=terms,
    )


def load_entry_point_plugins(group: str = _ENTRY_POINT_GROUP) -> RulePluginRegistry:
    """Discover and register plugins from the ``compliance_harness.rules`` entry point group.

    Entry points may resolve to a plugin instance or a zero-argument factory returning one.
    Any discovery, import, construction or registration error is logged and skipped.
    """

    registry = RulePluginRegistry()
    try:
        entry_points = metadata.entry_points(group=group)
    except Exception as exc:  # noqa: BLE001 - metadata failures fall back to no plugins
        _logger.warning("rule_plugin_discovery_failed", group=group, error=str(exc))
        return registry
    for entry_point in entry_points:
        name = getattr(entry_point, "name", "?")
        try:
            loaded = entry_point.load()
            plugin = loaded() if isinstance(loaded, type) or (callable(loaded) and not hasattr(loaded, "evaluate")) else loaded
            registry.register(plugin)
        except Exception as exc:  # noqa: BLE001 - a broken plugin must not stop startup
            _logger.warning("rule_plugin_load_failed", group=group, entry_point=name, error=str(exc))
    return registry
