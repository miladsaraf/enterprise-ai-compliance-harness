from __future__ import annotations

import importlib
import importlib.util
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from importlib import metadata
from types import ModuleType
from typing import Any, ClassVar, Literal, Protocol

from compliance_harness.config import FailMode
from compliance_harness.core.exceptions import AdapterExecutionError, AdapterUnavailableError


@dataclass(slots=True)
class AdapterStatus:
    name: str
    package: str
    import_name: str
    enabled: bool
    installed: bool
    available: bool
    version: str | None
    fail_mode: FailMode
    detail: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["available"] = self.available
        return data


@dataclass(slots=True)
class RedactionResult:
    text: str
    mapping: dict[str, str]
    placeholders: int


@dataclass(slots=True)
class GroundingResult:
    score: float
    passed: bool
    citation_ok: bool
    ungrounded_numbers: list[str]
    ungrounded_urls: list[str]
    injection_count: int
    notes: list[str]


@dataclass(slots=True)
class ApprovalOutcome:
    status: Literal["approved", "denied", "pending"]
    request_id: str | None = None
    approver: str | None = None
    comment: str | None = None


class Adapter(Protocol):
    name: ClassVar[str]
    enabled: bool
    fail_mode: FailMode

    def status(self) -> AdapterStatus: ...


class PIIShieldAdapterProtocol(Adapter, Protocol):
    def redact(self, text: str) -> RedactionResult: ...
    def redact_many(self, texts: list[str]) -> tuple[list[str], dict[str, str]]: ...
    def restore(self, text: str, mapping: Mapping[str, str]) -> str: ...


class RAGGroundingAdapterProtocol(Adapter, Protocol):
    def evaluate(self, answer: str, chunks: list[str]) -> GroundingResult: ...


class HumanApprovalAdapterProtocol(Adapter, Protocol):
    def request(
        self, action: str, args: Mapping[str, Any], reason: str, request_id: str | None = None
    ) -> ApprovalOutcome: ...
    def write_decision(self, approval_id: str, approved: bool, reviewer_id: str, rationale: str) -> None: ...
    def halt(self, reason: str = ...) -> None: ...
    def resume(self) -> None: ...
    @property
    def is_halted(self) -> bool: ...


class PQCCBOMAdapterProtocol(Adapter, Protocol):
    def scan(self, root: str | None = None) -> dict[str, Any]: ...


class EdgeRuntimeAdapterProtocol(Adapter, Protocol):
    def inspect(self) -> dict[str, Any]: ...
    def skills(self) -> list[str]: ...


class OptionalAdapter:
    """Base for optional PyPI integrations. Missing packages surface as status, never as import errors."""

    name: ClassVar[str]
    package: ClassVar[str]
    import_name: ClassVar[str]

    def __init__(self, *, enabled: bool, fail_mode: FailMode) -> None:
        self.enabled = enabled
        self.fail_mode = fail_mode
        self._module: ModuleType | None = None
        self._load_error: str | None = None
        self._load_attempted = False

    def _ensure_loaded(self) -> ModuleType | None:
        if self._load_attempted:
            return self._module
        self._load_attempted = True
        if importlib.util.find_spec(self.import_name) is None:
            self._load_error = f"package '{self.package}' is not installed (import '{self.import_name}')"
            return None
        try:
            self._module = importlib.import_module(self.import_name)
        except Exception as exc:  # noqa: BLE001 - a broken third-party install must not crash the gateway
            self._load_error = f"{type(exc).__name__}: {exc}"
            self._module = None
        return self._module

    def _require_module(self) -> ModuleType:
        module = self._ensure_loaded()
        if module is None:
            raise AdapterUnavailableError(self.name, self.package, detail=self._load_error)
        return module

    def _probe(self, module: ModuleType) -> str | None:
        """Optional hook: validate that the package can be configured. Return an error text or None."""
        return None

    def _version(self, module: ModuleType) -> str | None:
        try:
            return metadata.version(self.package)
        except metadata.PackageNotFoundError:
            value = getattr(module, "__version__", None)
            return str(value) if value else None

    def status(self) -> AdapterStatus:
        module = self._ensure_loaded()
        installed = module is not None
        version: str | None = None
        detail = self._load_error
        if module is not None:
            version = self._version(module)
            if not self.enabled:
                detail = "adapter disabled in config.yaml"
            else:
                probe_error = self._probe(module)
                if probe_error:
                    detail = probe_error
        available = bool(installed and self.enabled and detail is None)
        return AdapterStatus(
            name=self.name,
            package=self.package,
            import_name=self.import_name,
            enabled=self.enabled,
            installed=installed,
            available=available,
            version=version,
            fail_mode=self.fail_mode,
            detail=detail,
        )

    @staticmethod
    def _execution_error(adapter: str, exc: Exception) -> AdapterExecutionError:
        return AdapterExecutionError(adapter, f"{type(exc).__name__}: {exc}")
