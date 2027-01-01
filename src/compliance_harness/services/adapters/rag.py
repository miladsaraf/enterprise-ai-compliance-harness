from __future__ import annotations

from typing import Any

from compliance_harness.services.adapters.protocols import GroundingResult, OptionalAdapter


class RAGGroundingAdapter(OptionalAdapter):
    """rag-grounding-gate adapter: grounding, citation and prompt-injection gate."""

    name = "rag"
    package = "rag-grounding-gate"
    import_name = "rag_eval_gate"

    def __init__(
        self,
        *,
        enabled: bool,
        fail_mode: str,
        min_score: float = 0.65,
        require_citations: bool = True,
    ) -> None:
        super().__init__(enabled=enabled, fail_mode=fail_mode)  # type: ignore[arg-type]
        self.min_score = min_score
        self.require_citations = require_citations
        self._gate: Any | None = None
        self._gate_error: str | None = None

    def _gate_instance(self) -> Any:
        if self._gate is None and self._gate_error is None:
            module = self._require_module()
            try:
                gate_cls = module.RAGEvalGate
                self._gate = gate_cls(min_score=self.min_score, require_citations=self.require_citations)
            except Exception as exc:  # noqa: BLE001 - surface any third-party init failure via adapter status
                self._gate_error = f"{type(exc).__name__}: {exc}"
        if self._gate is None:
            from compliance_harness.core.exceptions import AdapterUnavailableError

            raise AdapterUnavailableError(self.name, self.package, detail=self._gate_error)
        return self._gate

    def _probe(self, module: Any) -> str | None:
        try:
            self._gate_instance()
        except Exception as exc:  # noqa: BLE001 - includes AdapterUnavailableError for invalid config
            return str(exc) or None
        return None

    def evaluate(self, answer: str, chunks: list[str]) -> GroundingResult:
        gate = self._gate_instance()
        try:
            result = gate.evaluate(answer, list(chunks))
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
        return GroundingResult(
            score=float(result.score),
            passed=bool(result.passed),
            citation_ok=bool(result.citation_ok),
            ungrounded_numbers=list(result.ungrounded_numbers),
            ungrounded_urls=list(result.ungrounded_urls),
            injection_count=len(result.injections),
            notes=list(result.notes),
        )
