"""Enterprise AI Compliance Harness: runtime enforcement and evidence layer for the EU AI Act."""

from compliance_harness.config import PolicyConfig
from compliance_harness.sdk import ComplianceGateway, GatewayError

__version__ = "1.2.0"

__all__ = ["ComplianceGateway", "GatewayError", "PolicyConfig", "__version__"]
