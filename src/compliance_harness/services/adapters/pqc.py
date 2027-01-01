from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any, cast

from compliance_harness.services.adapters.protocols import OptionalAdapter


class PQCCBOMAdapter(OptionalAdapter):
    """pqc-cbom-scan adapter: cryptographic inventory and CycloneDX CBOM evidence."""

    name = "pqc"
    package = "pqc-cbom-scan"
    import_name = "pqc_cbom_scan"

    def __init__(
        self,
        *,
        enabled: bool,
        fail_mode: str,
        scan_root: str = ".",
        ignore_dirs: tuple[str, ...] | list[str] = (),
    ) -> None:
        super().__init__(enabled=enabled, fail_mode=fail_mode)  # type: ignore[arg-type]
        self.scan_root = scan_root
        self.ignore_dirs = tuple(ignore_dirs)

    def scan(self, root: str | None = None) -> dict[str, Any]:
        module = self._require_module()
        target = Path(root or self.scan_root).resolve()
        if not target.is_dir():
            raise self._execution_error(self.name, ValueError(f"scan root is not a directory: {target}"))
        try:
            report = module.scan_path(str(target), ignore_dirs=self.ignore_dirs)
            cbom = module.build_cyclonedx_cbom(report)
        except Exception as exc:
            raise self._execution_error(self.name, exc) from exc
        report_data = dataclasses.asdict(cast(Any, report)) if dataclasses.is_dataclass(report) else report
        return {"root": str(target), "report": report_data, "cbom": cbom}
