from __future__ import annotations

import dataclasses
from typing import Any

from compliance_harness.services.adapters.protocols import OptionalAdapter


def _as_dict(value: Any) -> Any:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    if isinstance(value, dict):
        return dict(value)
    return value


class EdgeRuntimeAdapter(OptionalAdapter):
    """llm-edge-runtime adapter: hardware profile, runtime plan and local stack detection."""

    name = "edge"
    package = "llm-edge-runtime"
    import_name = "llm_edge_runtime"

    def __init__(self, *, enabled: bool, fail_mode: str, mode: str = "balanced") -> None:
        super().__init__(enabled=enabled, fail_mode=fail_mode)  # type: ignore[arg-type]
        self.mode = mode

    def inspect(self) -> dict[str, Any]:
        module = self._require_module()
        try:
            hardware = module.detect_hardware()
            plan = module.build_runtime_plan(hardware, mode=self.mode)
            stack = module.detect_datanito_stack()
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
        return {
            "hardware": _as_dict(hardware),
            "plan": _as_dict(plan),
            "stack": [dict(item) for item in stack],
        }

    def skills(self) -> list[str]:
        module = self._require_module()
        try:
            registry = module.SkillRegistry()
            listed = registry.list_skills()
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
        names: list[str] = []
        for item in listed:
            if isinstance(item, dict):
                names.append(str(item.get("name") or item.get("id") or item))
            else:
                names.append(str(item))
        return names
