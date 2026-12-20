"""Service configuration dataclasses for FlociAzContainer.

One dataclass per service of the Azure emulator, each an enabled switch plus a ``mocked``
switch where the emulator has one. ``TOKEN`` is the emulator's name for the service in
``FLOCI_AZ_SERVICES_<TOKEN>_<SETTING>``. ``..._ENABLED`` is always emitted, every other
setting only while the service is enabled. Defaults equal the emulator's.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from floci.core import ConfigFile, env_value

if TYPE_CHECKING:
    from floci.az.container import FlociAzContainer

_PREFIX = "FLOCI_AZ_SERVICES_"


@dataclass
class AzServiceConfig:
    """A service of the Azure emulator that can be switched on or off."""

    TOKEN: ClassVar[str]

    enabled: bool = True

    def settings(self) -> dict[str, object]:
        """The settings beyond ``ENABLED``, by setting name; emitted only while enabled."""
        return {}

    def apply_to(self, c: FlociAzContainer) -> None:
        c.with_env(f"{_PREFIX}{self.TOKEN}_ENABLED", env_value(self.enabled))
        if self.enabled:
            for setting, value in self.settings().items():
                c.with_env(f"{_PREFIX}{self.TOKEN}_{setting}", env_value(value))


@dataclass
class AzMockableServiceConfig(AzServiceConfig):
    """A container-backed service; while ``mocked`` it spawns no sibling containers."""

    mocked: bool = False

    def settings(self) -> dict[str, object]:
        return {"MOCKED": self.mocked}


@dataclass
class AciConfig(AzMockableServiceConfig):
    """Aci service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "ACI"

    mocked: bool = True
    base_port: int = 7500
    ports_count: int = 10

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "BASE_PORT": self.base_port,
            "MAX_PORT": self.base_port + self.ports_count - 1,
        }
        return settings


@dataclass
class AcrConfig(AzMockableServiceConfig):
    """Acr service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "ACR"

    mocked: bool = False
    default_image: str = "registry:2"
    base_port: int = 5000
    ports_count: int = 10

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "DEFAULT_IMAGE": self.default_image,
            "BASE_PORT": self.base_port,
            "MAX_PORT": self.base_port + self.ports_count - 1,
        }
        return settings


@dataclass
class AksConfig(AzMockableServiceConfig):
    """Aks service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "AKS"

    mocked: bool = False
    default_image: str = "rancher/k3s:latest"
    api_server_base_port: int = 6443
    api_server_ports_count: int = 10
    keep_running_on_shutdown: bool = False

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "DEFAULT_IMAGE": self.default_image,
            "API_SERVER_BASE_PORT": self.api_server_base_port,
            "API_SERVER_MAX_PORT": self.api_server_base_port + self.api_server_ports_count - 1,
            "KEEP_RUNNING_ON_SHUTDOWN": self.keep_running_on_shutdown,
        }
        return settings


@dataclass
class ApimConfig(AzServiceConfig):
    """API Management."""

    TOKEN: ClassVar[str] = "APIM"


@dataclass
class AppConfigConfig(AzServiceConfig):
    """App Configuration."""

    TOKEN: ClassVar[str] = "APP_CONFIG"


@dataclass
class ArmConfig(AzServiceConfig):
    """Arm service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "ARM"

    default_subscription_id: str = "00000000-0000-0000-0000-000000000001"

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "DEFAULT_SUBSCRIPTION_ID": self.default_subscription_id,
        }
        return settings


@dataclass
class BlobConfig(AzServiceConfig):
    """Blob service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "BLOB"

    hierarchical_namespace_accounts: tuple[str, ...] = ("devstoreaccount1",)

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "HIERARCHICAL_NAMESPACE_ACCOUNTS": ",".join(self.hierarchical_namespace_accounts),
        }
        return settings


@dataclass
class ContainerAppsConfig(AzMockableServiceConfig):
    """ContainerApps service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "CONTAINER_APPS"

    mocked: bool = True
    dns_suffix: str = "azurecontainerapps.io"
    ingress_timeout_seconds: int = 60

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "DNS_SUFFIX": self.dns_suffix,
            "INGRESS_TIMEOUT_SECONDS": self.ingress_timeout_seconds,
        }
        return settings


@dataclass
class CosmosConfig(AzMockableServiceConfig):
    """Cosmos DB.

    The NoSQL and Table APIs run inside the emulator. The MongoDB, PostgreSQL, Cassandra and
    Gremlin engines are sibling containers, off by default; ``engine_startup`` says when an
    enabled one starts: ``on-demand``, ``eager`` or ``disabled``.
    """

    TOKEN: ClassVar[str] = "COSMOS"

    engine_startup: str = "on-demand"
    mongodb_enabled: bool = False
    postgresql_enabled: bool = False
    cassandra_enabled: bool = False
    gremlin_enabled: bool = False

    default_api: str = "nosql"
    nosql_enabled: bool = False
    table_enabled: bool = False
    nosql_image: str | None = None
    nosql_port: int | None = None
    mongodb_image: str | None = None
    mongodb_port: int | None = None
    postgresql_image: str | None = None
    postgresql_port: int | None = None
    cassandra_image: str | None = None
    cassandra_port: int | None = None
    gremlin_image: str | None = None
    gremlin_port: int | None = None
    table_image: str | None = None
    table_port: int | None = None

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "ENGINES_STARTUP": self.engine_startup,
            "ENGINES_DEFAULT_API": self.default_api,
            "ENGINES_NOSQL_ENABLED": self.nosql_enabled,
            "ENGINES_MONGODB_ENABLED": self.mongodb_enabled,
            "ENGINES_POSTGRESQL_ENABLED": self.postgresql_enabled,
            "ENGINES_CASSANDRA_ENABLED": self.cassandra_enabled,
            "ENGINES_GREMLIN_ENABLED": self.gremlin_enabled,
            "ENGINES_TABLE_ENABLED": self.table_enabled,
        }
        for api in ("nosql", "mongodb", "postgresql", "cassandra", "gremlin", "table"):
            prefix = "ENGINES_" + api.upper() + "_"
            image = getattr(self, api + "_image")
            port = getattr(self, api + "_port")
            if image is not None:
                settings[prefix + "IMAGE"] = image
            if port is not None:
                settings[prefix + "PORT"] = port
        return settings


@dataclass
class EmailConfig(AzServiceConfig):
    """Communication Services Email."""

    TOKEN: ClassVar[str] = "EMAIL"


@dataclass
class EntraConfig(AzServiceConfig):
    """Entra service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "ENTRA"

    default_tenant_id: str = "00000000-0000-0000-0000-000000000002"
    issuer: str | None = None
    token_lifetime_seconds: int = 3599
    validate_tokens: bool = False
    validate_client_credentials: bool = False
    validate_user_credentials: bool = False
    signing_key_path: str | None = None
    seed_file: str | None = None
    seed: str | None = None

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "DEFAULT_TENANT_ID": self.default_tenant_id,
            "TOKEN_LIFETIME_SECONDS": self.token_lifetime_seconds,
            "VALIDATE_TOKENS": self.validate_tokens,
            "VALIDATE_CLIENT_CREDENTIALS": self.validate_client_credentials,
            "VALIDATE_USER_CREDENTIALS": self.validate_user_credentials,
        }
        if self.issuer is not None:
            settings["ISSUER"] = self.issuer
        if self.signing_key_path is not None:
            settings["SIGNING_KEY_PATH"] = self.signing_key_path
        if self.seed is not None or self.seed_file is not None:
            settings["SEED_FILE"] = self.seed_file or "/tmp/floci-entra-seed.json"
        return settings

    def container_files(self) -> tuple[ConfigFile, ...]:
        if not self.enabled or self.seed is None:
            return ()
        return (
            ConfigFile(
                "FLOCI_AZ_SERVICES_ENTRA_SEED_FILE",
                self.seed_file or "/tmp/floci-entra-seed.json",
                self.seed,
            ),
        )


@dataclass
class EventGridConfig(AzServiceConfig):
    """EventGrid service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "EVENT_GRID"

    default_region: str | None = None
    max_delivery_attempts: int = 30

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MAX_DELIVERY_ATTEMPTS": self.max_delivery_attempts,
        }
        if self.default_region is not None:
            settings["DEFAULT_REGION"] = self.default_region
        return settings


@dataclass
class EventHubConfig(AzMockableServiceConfig):
    """Event Hubs."""

    TOKEN: ClassVar[str] = "EVENT_HUB"


@dataclass
class FunctionsConfig(AzMockableServiceConfig):
    """Functions service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "FUNCTIONS"

    mocked: bool = False
    code_path: str | None = None
    ephemeral: bool = False
    container_idle_timeout_seconds: int = 300
    docker_host_override: str | None = None

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "EPHEMERAL": self.ephemeral,
            "CONTAINER_IDLE_TIMEOUT_SECONDS": self.container_idle_timeout_seconds,
        }
        if self.code_path is not None:
            settings["CODE_PATH"] = self.code_path
        return settings

    def apply_to(self, c: FlociAzContainer) -> None:
        super().apply_to(c)
        if self.enabled and self.docker_host_override is not None:
            c.with_env("FLOCI_AZ_DOCKER_HOST_OVERRIDE", self.docker_host_override)


@dataclass
class GraphConfig(AzServiceConfig):
    """Microsoft Graph."""

    TOKEN: ClassVar[str] = "GRAPH"


@dataclass
class KeyVaultConfig(AzServiceConfig):
    """Key Vault."""

    TOKEN: ClassVar[str] = "KEY_VAULT"


@dataclass
class ManagedIdentityConfig(AzServiceConfig):
    """ManagedIdentity service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "MANAGED_IDENTITY"

    system_assigned_scope: str | None = None
    app_service_enabled: bool = True
    app_service_path: str = "msi/token"
    app_service_header_secret: str = "floci-az-msi-secret"

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "APP_SERVICE_ENABLED": self.app_service_enabled,
            "APP_SERVICE_PATH": self.app_service_path,
            "APP_SERVICE_HEADER_SECRET": self.app_service_header_secret,
        }
        if self.system_assigned_scope is not None:
            settings["SYSTEM_ASSIGNED_SCOPE"] = self.system_assigned_scope
        return settings


@dataclass
class MariaDbConfig(AzMockableServiceConfig):
    """MariaDb service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "MARIA_DB"

    mocked: bool = False
    image: str = "mariadb:10.11"
    startup_timeout_seconds: int = 60
    default_port: int = 0

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "IMAGE": self.image,
            "STARTUP_TIMEOUT_SECONDS": self.startup_timeout_seconds,
            "DEFAULT_PORT": self.default_port,
        }
        return settings


@dataclass
class MonitorConfig(AzServiceConfig):
    """Monitor service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "MONITOR"

    activity_log_enabled: bool = True
    activity_log_capacity: int = 10000
    activity_log_page_size: int = 1000

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "ACTIVITY_LOG_ENABLED": self.activity_log_enabled,
            "ACTIVITY_LOG_CAPACITY": self.activity_log_capacity,
            "ACTIVITY_LOG_PAGE_SIZE": self.activity_log_page_size,
        }
        return settings


@dataclass
class MySqlConfig(AzMockableServiceConfig):
    """MySql service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "MYSQL"

    mocked: bool = False
    image: str = "mysql:8.0"
    startup_timeout_seconds: int = 60
    default_port: int = 0

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "IMAGE": self.image,
            "STARTUP_TIMEOUT_SECONDS": self.startup_timeout_seconds,
            "DEFAULT_PORT": self.default_port,
        }
        return settings


@dataclass
class NetworkConfig(AzServiceConfig):
    """Virtual networks, public IPs, security groups and DNS zones."""

    TOKEN: ClassVar[str] = "NETWORK"


@dataclass
class PolicyConfig(AzServiceConfig):
    """Policy service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "POLICY"

    enforcement: bool = True
    insights: bool = True

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "ENFORCEMENT": self.enforcement,
            "INSIGHTS": self.insights,
        }
        return settings


@dataclass
class PostgresConfig(AzMockableServiceConfig):
    """Postgres service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "POSTGRES"

    mocked: bool = False
    image: str = "postgres:17-alpine"
    startup_timeout_seconds: int = 60
    default_port: int = 0

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "IMAGE": self.image,
            "STARTUP_TIMEOUT_SECONDS": self.startup_timeout_seconds,
            "DEFAULT_PORT": self.default_port,
        }
        return settings


@dataclass
class QueueConfig(AzServiceConfig):
    """Queue Storage."""

    TOKEN: ClassVar[str] = "QUEUE"


@dataclass
class RedisConfig(AzMockableServiceConfig):
    """Redis service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "REDIS"

    mocked: bool = False
    default_image: str = "valkey/valkey:8-alpine"
    base_port: int = 6379
    ports_count: int = 10
    max_memory: str = "256mb"
    tls_enabled: bool = False

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "DEFAULT_IMAGE": self.default_image,
            "BASE_PORT": self.base_port,
            "MAX_PORT": self.base_port + self.ports_count - 1,
            "MAX_MEMORY": self.max_memory,
            "TLS_ENABLED": self.tls_enabled,
        }
        return settings


@dataclass
class ServiceBusConfig(AzMockableServiceConfig):
    """ServiceBus service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "SERVICE_BUS"

    mocked: bool = True
    start_on_boot: bool = False
    topology_file: str | None = None
    topology: str | None = None
    amqp_port: int = 5673
    amqp_tls_port: int = 5674
    artemis_image: str = "apache/artemis:2.57.0"
    max_delivery_count: int = 10
    lock_duration_seconds: int = 60

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "START_ON_BOOT": self.start_on_boot,
            "AMQP_PORT": self.amqp_port,
            "AMQP_TLS_PORT": self.amqp_tls_port,
            "ARTEMIS_IMAGE": self.artemis_image,
            "MAX_DELIVERY_COUNT": self.max_delivery_count,
            "LOCK_DURATION_SECONDS": self.lock_duration_seconds,
        }
        if self.topology is not None or self.topology_file is not None:
            settings["TOPOLOGY_FILE"] = self.topology_file or "/tmp/floci-service-bus-topology.json"
        return settings

    def container_files(self) -> tuple[ConfigFile, ...]:
        if not self.enabled or self.topology is None:
            return ()
        return (
            ConfigFile(
                "FLOCI_AZ_SERVICES_SERVICE_BUS_TOPOLOGY_FILE",
                self.topology_file or "/tmp/floci-service-bus-topology.json",
                self.topology,
            ),
        )


@dataclass
class SignalRConfig(AzServiceConfig):
    """SignalR service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "SIGNALR"

    access_key: str = "bG9jYWwtc2lnbmFsci1kZXZlbG9wbWVudC1rZXk="

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "ACCESS_KEY": self.access_key,
        }
        return settings


@dataclass
class SqlConfig(AzServiceConfig):
    """Sql service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "SQL"

    data_plane_provider: str | None = None
    accept_eula: str = "N"
    image: str = "mcr.microsoft.com/mssql/server:2025-latest"
    sa_password: str = "FlociAz_Strong123!"
    startup_timeout_seconds: int = 60
    default_port: int = 0

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "ACCEPT_EULA": self.accept_eula,
            "IMAGE": self.image,
            "SA_PASSWORD": self.sa_password,
            "STARTUP_TIMEOUT_SECONDS": self.startup_timeout_seconds,
            "DEFAULT_PORT": self.default_port,
        }
        if self.data_plane_provider is not None:
            settings["DATA_PLANE_PROVIDER"] = self.data_plane_provider.lower()
        return settings


@dataclass
class TableConfig(AzServiceConfig):
    """Table Storage."""

    TOKEN: ClassVar[str] = "TABLE"


@dataclass
class VmConfig(AzMockableServiceConfig):
    """Vm service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "VM"

    mocked: bool = True
    default_image: str = "ubuntu:22.04"

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCKED": self.mocked,
            "DEFAULT_IMAGE": self.default_image,
        }
        return settings


@dataclass
class AuthorizationConfig(AzServiceConfig):
    """Role definitions and assignments."""

    TOKEN: ClassVar[str] = "AUTHORIZATION"


@dataclass
class DeploymentsConfig(AzServiceConfig):
    """Resource Manager template deployments."""

    TOKEN: ClassVar[str] = "DEPLOYMENTS"


@dataclass
class ManagementGroupsConfig(AzServiceConfig):
    """Tenant management group hierarchy."""

    TOKEN: ClassVar[str] = "MANAGEMENT_GROUPS"


@dataclass
class ResourceGraphConfig(AzServiceConfig):
    """Resource Graph queries."""

    TOKEN: ClassVar[str] = "RESOURCE_GRAPH"
