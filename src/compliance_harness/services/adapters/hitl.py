from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from compliance_harness.services.adapters.protocols import ApprovalOutcome, OptionalAdapter


class HumanApprovalAdapter(OptionalAdapter):
    """agent-approval adapter: Art. 14 human oversight with file-based approvals and halt control."""

    name = "hitl"
    package = "agent-approval"
    import_name = "agent_approval"

    def __init__(
        self,
        *,
        enabled: bool,
        fail_mode: str,
        directory: str,
        audit_path: str | None = None,
        timeout_seconds: float = 300.0,
        poll_seconds: float = 0.2,
        signing_key: str | None = None,
    ) -> None:
        super().__init__(enabled=enabled, fail_mode=fail_mode)  # type: ignore[arg-type]
        self.directory = directory
        self.audit_path = audit_path
        self.timeout_seconds = timeout_seconds
        self.poll_seconds = poll_seconds
        self.signing_key = signing_key
        self._gate: Any | None = None
        self._gate_error: str | None = None

    def _gate_instance(self) -> Any:
        if self._gate is None and self._gate_error is None:
            module = self._require_module()
            try:
                backend = module.FileBackend(self.directory, poll=self.poll_seconds)
                audit_path = self.audit_path or None
                if audit_path:
                    Path(audit_path).parent.mkdir(parents=True, exist_ok=True)
                gate_cls = module.ApprovalGate
                self._gate = gate_cls(
                    backend,
                    audit_path=audit_path,
                    timeout=self.timeout_seconds,
                    signing_key=self.signing_key,
                )
            except Exception as exc:  # noqa: BLE001 - surface any third-party init failure via adapter status
                self._gate_error = f"{type(exc).__name__}: {exc}"
        if self._gate is None:
            from compliance_harness.core.exceptions import AdapterUnavailableError

            raise AdapterUnavailableError(self.name, self.package, detail=self._gate_error)
        return self._gate

    def _probe(self, module: Any) -> str | None:
        # Do not create approval directories during a health check; verify the public surface only.
        for attribute in ("FileBackend", "ApprovalGate", "Request", "Decision"):
            if not hasattr(module, attribute):
                return f"installed package does not expose '{attribute}'"
        return None

    def request(
        self,
        action: str,
        args: Mapping[str, Any],
        reason: str,
        request_id: str | None = None,
    ) -> ApprovalOutcome:
        module = self._require_module()
        gate = self._gate_instance()
        try:
            kwargs: dict[str, Any] = {"action": action, "args": dict(args), "reason": reason}
            if request_id:
                kwargs["id"] = request_id
            request = module.Request(**kwargs)
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
        timeout_exc = module.ApprovalTimeout
        halted_exc = module.ApprovalHalted
        try:
            decision = gate.ask(request)
        except timeout_exc:
            return ApprovalOutcome(status="pending", request_id=request.id)
        except halted_exc as exc:
            return ApprovalOutcome(status="denied", request_id=request.id, comment=str(exc))
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
        return ApprovalOutcome(
            status="approved" if decision.approved else "denied",
            request_id=request.id,
            approver=decision.approver,
            comment=decision.comment,
        )

    def write_decision(self, approval_id: str, approved: bool, reviewer_id: str, rationale: str) -> None:
        """Publish a decision file so a waiting ApprovalGate.ask call resumes (file backend contract)."""
        self._require_module()
        decided_dir = Path(self.directory) / "decided"
        decided_dir.mkdir(parents=True, exist_ok=True)
        target = decided_dir / f"{approval_id}.json"
        temp = decided_dir / f"{approval_id}.json.tmp"
        payload = {"approved": approved, "approver": reviewer_id, "comment": rationale, "edited_args": None}
        try:
            temp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(temp, target)
        except OSError as exc:
            raise self._execution_error(self.name, exc) from exc

    def halt(self, reason: str = "Emergency halt activated by operator") -> None:
        try:
            self._gate_instance().halt(reason)
        except Exception as exc:
            if isinstance(exc, self._execution_error_type()):
                raise
            raise self._execution_error(self.name, exc) from exc

    def resume(self) -> None:
        try:
            self._gate_instance().resume()
        except Exception as exc:
            if isinstance(exc, self._execution_error_type()):
                raise
            raise self._execution_error(self.name, exc) from exc

    @property
    def is_halted(self) -> bool:
        return bool(self._gate_instance().is_halted)

    @staticmethod
    def _execution_error_type() -> type[Exception]:
        from compliance_harness.core.exceptions import AdapterError

        return AdapterError
