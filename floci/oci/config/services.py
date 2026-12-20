"""Service configuration dataclasses for FlociOciContainer.

One dataclass per service of the OCI emulator, each an enabled switch plus a ``mock``
switch where the emulator has one. ``TOKEN`` is the emulator's name for the service in
``FLOCI_OCI_SERVICES_<TOKEN>_<SETTING>``. ``..._ENABLED`` is always emitted, every other
setting only while the service is enabled. Defaults equal the emulator's.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from floci.core import env_value

if TYPE_CHECKING:
    from floci.oci.container import FlociOciContainer

_PREFIX = "FLOCI_OCI_SERVICES_"


@dataclass
class OciServiceConfig:
    """A service of the OCI emulator that can be switched on or off."""

    TOKEN: ClassVar[str]

    enabled: bool = True

    def settings(self) -> dict[str, object]:
        """The settings beyond ``ENABLED``, by setting name; emitted only while enabled."""
        return {}

    def apply_to(self, c: FlociOciContainer) -> None:
        c.with_env(f"{_PREFIX}{self.TOKEN}_ENABLED", env_value(self.enabled))
        if self.enabled:
            for setting, value in self.settings().items():
                c.with_env(f"{_PREFIX}{self.TOKEN}_{setting}", env_value(value))


@dataclass
class OciMockableServiceConfig(OciServiceConfig):
    """A container-backed service; while ``mock`` it spawns no sibling containers."""

    mock: bool = False

    def settings(self) -> dict[str, object]:
        return {"MOCK": self.mock}


@dataclass
class FunctionsConfig(OciMockableServiceConfig):
    """Functions service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "FUNCTIONS"

    mock: bool = False
    server_image: str = "fnproject/fnserver:latest"
    server_base_port: int = 8085
    server_ports_count: int = 10
    startup_timeout_seconds: int = 120

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCK": self.mock,
            "SERVER_IMAGE": self.server_image,
            "SERVER_BASE_PORT": self.server_base_port,
            "SERVER_MAX_PORT": self.server_base_port + self.server_ports_count - 1,
            "STARTUP_TIMEOUT_SECONDS": self.startup_timeout_seconds,
        }
        return settings


@dataclass
class IdentityConfig(OciServiceConfig):
    """Identity and Access Management."""

    TOKEN: ClassVar[str] = "IDENTITY"


@dataclass
class KmsConfig(OciServiceConfig):
    """Key Management."""

    TOKEN: ClassVar[str] = "KMS"


@dataclass
class ObjectStorageConfig(OciServiceConfig):
    """Object Storage."""

    TOKEN: ClassVar[str] = "OBJECTSTORAGE"


@dataclass
class OkeConfig(OciMockableServiceConfig):
    """Oke service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "OKE"

    mock: bool = False
    default_image: str = "rancher/k3s:v1.30.1-k3s1"
    api_server_base_port: int = 6443
    api_server_ports_count: int = 10
    kubeconfig_auth: str = "exec"
    endpoint_mode: str = "host"
    ready_timeout_seconds: int = 300

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCK": self.mock,
            "DEFAULT_IMAGE": self.default_image,
            "API_SERVER_BASE_PORT": self.api_server_base_port,
            "API_SERVER_MAX_PORT": self.api_server_base_port + self.api_server_ports_count - 1,
            "KUBECONFIG_AUTH": self.kubeconfig_auth,
            "ENDPOINT_MODE": self.endpoint_mode,
            "READY_TIMEOUT_SECONDS": self.ready_timeout_seconds,
        }
        return settings


@dataclass
class QueueConfig(OciServiceConfig):
    """Queue."""

    TOKEN: ClassVar[str] = "QUEUE"


@dataclass
class StreamingConfig(OciServiceConfig):
    """Streaming."""

    TOKEN: ClassVar[str] = "STREAMING"


@dataclass
class VaultConfig(OciServiceConfig):
    """Vault and secrets."""

    TOKEN: ClassVar[str] = "VAULT"


@dataclass
class GovernanceRulesConfig(OciServiceConfig):
    """Organization governance rules."""

    TOKEN: ClassVar[str] = "GOVERNANCERULES"


@dataclass
class OrganizationsConfig(OciServiceConfig):
    """Organization and tenancy administration."""

    TOKEN: ClassVar[str] = "ORGANIZATIONS"


@dataclass
class PsqlConfig(OciMockableServiceConfig):
    """Psql service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "PSQL"

    image: str = "postgres:{major}-alpine"
    base_port: int = 15432
    ports_count: int = 10
    ready_timeout_seconds: int = 120
    mock: bool = False

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCK": self.mock,
            "IMAGE": self.image,
            "BASE_PORT": self.base_port,
            "MAX_PORT": self.base_port + self.ports_count - 1,
            "READY_TIMEOUT_SECONDS": self.ready_timeout_seconds,
        }
        return settings
