from floci.oci.config.services import (
    FunctionsConfig,
    GovernanceRulesConfig,
    IdentityConfig,
    KmsConfig,
    ObjectStorageConfig,
    OciMockableServiceConfig,
    OciServiceConfig,
    OkeConfig,
    OrganizationsConfig,
    PsqlConfig,
    QueueConfig,
    StreamingConfig,
    VaultConfig,
)
from floci.oci.config.top_level import TlsConfig

SERVICE_CONFIGS: tuple[type[OciServiceConfig], ...] = (
    GovernanceRulesConfig,
    OrganizationsConfig,
    PsqlConfig,
    FunctionsConfig,
    IdentityConfig,
    KmsConfig,
    ObjectStorageConfig,
    OkeConfig,
    QueueConfig,
    StreamingConfig,
    VaultConfig,
)
"""Every service config of the OCI emulator."""

__all__ = [
    "GovernanceRulesConfig",
    "OrganizationsConfig",
    "PsqlConfig",
    "SERVICE_CONFIGS",
    "FunctionsConfig",
    "IdentityConfig",
    "KmsConfig",
    "ObjectStorageConfig",
    "OciMockableServiceConfig",
    "OciServiceConfig",
    "OkeConfig",
    "QueueConfig",
    "StreamingConfig",
    "TlsConfig",
    "VaultConfig",
]
