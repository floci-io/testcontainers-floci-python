"""Service configuration dataclasses for FlociGcpContainer.

One dataclass per service of the GCP emulator, each an enabled switch plus a ``mock``
switch where the emulator has one. ``TOKEN`` is the emulator's name for the service in
``FLOCI_GCP_SERVICES_<TOKEN>_<SETTING>``. ``..._ENABLED`` is always emitted, every other
setting only while the service is enabled. Defaults equal the emulator's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, ClassVar

from floci.core import ConfigFile, env_value

if TYPE_CHECKING:
    from floci.gcp.container import FlociGcpContainer

_PREFIX = "FLOCI_GCP_SERVICES_"


@dataclass
class GcpServiceConfig:
    """A service of the GCP emulator that can be switched on or off."""

    TOKEN: ClassVar[str]

    enabled: bool = True

    def settings(self) -> dict[str, object]:
        """The settings beyond ``ENABLED``, by setting name; emitted only while enabled."""
        return {}

    def apply_to(self, c: FlociGcpContainer) -> None:
        c.with_env(f"{_PREFIX}{self.TOKEN}_ENABLED", env_value(self.enabled))
        if self.enabled:
            for setting, value in self.settings().items():
                c.with_env(f"{_PREFIX}{self.TOKEN}_{setting}", env_value(value))


@dataclass
class GcpMockableServiceConfig(GcpServiceConfig):
    """A container-backed service; while ``mock`` it spawns no sibling containers."""

    mock: bool = False

    def settings(self) -> dict[str, object]:
        return {"MOCK": self.mock}


@dataclass
class BigQueryConfig(GcpMockableServiceConfig):
    """BigQuery service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "BIGQUERY"

    mock: bool = False
    upload_session_idle_timeout_seconds: int = 604800
    upload_session_sweep_interval_seconds: int = 3600
    duck_url: str | None = None
    duck_callback_url: str | None = None
    duck_default_image: str = "floci/floci-duck:latest"

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCK": self.mock,
            "UPLOAD_SESSION_IDLE_TIMEOUT_SECONDS": self.upload_session_idle_timeout_seconds,
            "UPLOAD_SESSION_SWEEP_INTERVAL_SECONDS": self.upload_session_sweep_interval_seconds,
            "DUCK_DEFAULT_IMAGE": self.duck_default_image,
        }
        if self.duck_url is not None:
            settings["DUCK_URL"] = self.duck_url
        if self.duck_callback_url is not None:
            settings["DUCK_CALLBACK_URL"] = self.duck_callback_url
        return settings


@dataclass
class CloudFunctionsConfig(GcpServiceConfig):
    """Cloud Functions (control plane only; nothing is run)."""

    TOKEN: ClassVar[str] = "CLOUDFUNCTIONS"


@dataclass
class CloudRunConfig(GcpMockableServiceConfig):
    """CloudRun service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "CLOUDRUN"

    mock: bool = False
    default_port: int = 8080
    startup_timeout: timedelta = timedelta(seconds=240)
    request_timeout: timedelta = timedelta(seconds=300)
    operation_timeout: timedelta = timedelta(seconds=300)
    cleanup_timeout: timedelta = timedelta(seconds=15)
    url_host_suffix: str | None = None
    max_worker_instances: int = 1
    security_opts: tuple[str, ...] | None = None

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCK": self.mock,
            "EXECUTION_DEFAULT_PORT": self.default_port,
            "EXECUTION_STARTUP_TIMEOUT": _duration(self.startup_timeout),
            "EXECUTION_REQUEST_TIMEOUT": _duration(self.request_timeout),
            "EXECUTION_OPERATION_TIMEOUT": _duration(self.operation_timeout),
            "EXECUTION_CLEANUP_TIMEOUT": _duration(self.cleanup_timeout),
            "EXECUTION_MAX_WORKER_INSTANCES": self.max_worker_instances,
        }
        if self.url_host_suffix is not None:
            settings["EXECUTION_URL_HOST_SUFFIX"] = self.url_host_suffix
        if self.security_opts is not None:
            settings["EXECUTION_SECURITY_OPTS"] = ",".join(self.security_opts)
        return settings


@dataclass
class CloudSqlConfig(GcpMockableServiceConfig):
    """CloudSql service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "CLOUDSQL"

    mock: bool = False
    postgres15_image: str = "postgres:15.18-alpine"
    postgres16_image: str = "postgres:16.14-alpine"
    postgres17_image: str = "postgres:17.10-alpine"
    postgres18_image: str = "postgres:18.4-alpine"
    mysql80_image: str = "mysql:8.0.46"
    mysql84_image: str = "mysql:8.4.11"
    startup_timeout_seconds: int = 90

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCK": self.mock,
            "POSTGRES15_IMAGE": self.postgres15_image,
            "POSTGRES16_IMAGE": self.postgres16_image,
            "POSTGRES17_IMAGE": self.postgres17_image,
            "POSTGRES18_IMAGE": self.postgres18_image,
            "MYSQL80_IMAGE": self.mysql80_image,
            "MYSQL84_IMAGE": self.mysql84_image,
            "STARTUP_TIMEOUT_SECONDS": self.startup_timeout_seconds,
        }
        return settings


@dataclass
class CloudTasksConfig(GcpServiceConfig):
    """Cloud Tasks."""

    TOKEN: ClassVar[str] = "CLOUDTASKS"


@dataclass
class ComputeConfig(GcpMockableServiceConfig):
    """Compute service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "COMPUTE"

    operation_delay_ms: int = 50
    regions: tuple[str, ...] | None = None
    mock: bool = True
    default_image: str = "debian:12"
    image_catalog_path: str | None = None
    image_catalog: str | None = None
    docker_network: str | None = None
    instance_resource_limits: bool = True
    allow_privileged_containers: bool = False
    reconcile_containers_on_startup: bool = True
    launch_timeout: timedelta = timedelta(seconds=300)
    startup_script_timeout: timedelta = timedelta(seconds=1800)
    shutdown_script_timeout: timedelta = timedelta(seconds=90)
    metadata_server_enabled: bool = True
    metadata_server_default_wait_timeout: timedelta = timedelta(seconds=300)

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "OPERATION_DELAY_MS": self.operation_delay_ms,
            "MOCK": self.mock,
            "DEFAULT_IMAGE": self.default_image,
            "INSTANCE_RESOURCE_LIMITS": self.instance_resource_limits,
            "ALLOW_PRIVILEGED_CONTAINERS": self.allow_privileged_containers,
            "RECONCILE_CONTAINERS_ON_STARTUP": self.reconcile_containers_on_startup,
            "LAUNCH_TIMEOUT": _duration(self.launch_timeout),
            "STARTUP_SCRIPT_TIMEOUT": _duration(self.startup_script_timeout),
            "SHUTDOWN_SCRIPT_TIMEOUT": _duration(self.shutdown_script_timeout),
            "METADATA_SERVER_ENABLED": self.metadata_server_enabled,
            "METADATA_SERVER_DEFAULT_WAIT_TIMEOUT": _duration(
                self.metadata_server_default_wait_timeout
            ),
        }
        if self.image_catalog is not None or self.image_catalog_path is not None:
            settings["IMAGE_CATALOG_PATH"] = (
                self.image_catalog_path or "/tmp/floci-compute-image-catalog.json"
            )
        if self.docker_network is not None:
            settings["DOCKER_NETWORK"] = self.docker_network
        if self.regions is not None:
            settings["REGIONS"] = ",".join(self.regions)
        return settings

    def container_files(self) -> tuple[ConfigFile, ...]:
        if not self.enabled or self.image_catalog is None:
            return ()
        return (
            ConfigFile(
                "FLOCI_GCP_SERVICES_COMPUTE_IMAGE_CATALOG_PATH",
                self.image_catalog_path or "/tmp/floci-compute-image-catalog.json",
                self.image_catalog,
            ),
        )


@dataclass
class DatastoreConfig(GcpServiceConfig):
    """Datastore."""

    TOKEN: ClassVar[str] = "DATASTORE"


@dataclass
class EventarcConfig(GcpServiceConfig):
    """Eventarc."""

    TOKEN: ClassVar[str] = "EVENTARC"


@dataclass
class FirebaseAuthConfig(GcpServiceConfig):
    """Firebase Authentication (Identity Platform)."""

    TOKEN: ClassVar[str] = "FIREBASEAUTH"


@dataclass
class FirestoreConfig(GcpServiceConfig):
    """Firestore."""

    TOKEN: ClassVar[str] = "FIRESTORE"


@dataclass
class GcsConfig(GcpServiceConfig):
    """Gcs service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "GCS"

    upload_session_idle_timeout_seconds: int = 604800
    upload_session_sweep_interval_seconds: int = 3600
    soft_delete_sweep_interval_seconds: int = 3600

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "UPLOAD_SESSION_IDLE_TIMEOUT_SECONDS": self.upload_session_idle_timeout_seconds,
            "UPLOAD_SESSION_SWEEP_INTERVAL_SECONDS": self.upload_session_sweep_interval_seconds,
            "SOFT_DELETE_SWEEP_INTERVAL_SECONDS": self.soft_delete_sweep_interval_seconds,
        }
        return settings


@dataclass
class GkeConfig(GcpMockableServiceConfig):
    """Gke service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "GKE"

    mock: bool = False
    default_image: str = "rancher/k3s:latest"
    api_server_base_port: int = 6550
    api_server_ports_count: int = 10
    keep_running_on_shutdown: bool = False
    endpoint_mode: str = "host"
    docker_network: str | None = None

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCK": self.mock,
            "DEFAULT_IMAGE": self.default_image,
            "API_SERVER_BASE_PORT": self.api_server_base_port,
            "API_SERVER_MAX_PORT": self.api_server_base_port + self.api_server_ports_count - 1,
            "KEEP_RUNNING_ON_SHUTDOWN": self.keep_running_on_shutdown,
            "ENDPOINT_MODE": self.endpoint_mode,
        }
        if self.docker_network is not None:
            settings["DOCKER_NETWORK"] = self.docker_network
        return settings


@dataclass
class IamConfig(GcpServiceConfig):
    """Iam service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "IAM"

    authorization_mode: str = "disabled"
    bootstrap_admin_member: str | None = None

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "AUTHORIZATION_MODE": self.authorization_mode,
        }
        if self.bootstrap_admin_member is not None:
            settings["BOOTSTRAP_ADMIN_MEMBER"] = self.bootstrap_admin_member
        return settings


@dataclass
class IamCredentialsConfig(GcpServiceConfig):
    """IAM Service Account Credentials."""

    TOKEN: ClassVar[str] = "IAMCREDENTIALS"


@dataclass
class KafkaConfig(GcpMockableServiceConfig):
    """Kafka service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "KAFKA"

    mock: bool = False
    default_image: str = "redpandadata/redpanda:latest"
    connect_image: str = "apache/kafka:4.3.1"
    docker_network: str | None = None

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "MOCK": self.mock,
            "DEFAULT_IMAGE": self.default_image,
            "CONNECT_IMAGE": self.connect_image,
        }
        if self.docker_network is not None:
            settings["DOCKER_NETWORK"] = self.docker_network
        return settings


@dataclass
class KmsConfig(GcpServiceConfig):
    """Cloud Key Management Service."""

    TOKEN: ClassVar[str] = "KMS"


@dataclass
class LoggingConfig(GcpServiceConfig):
    """Cloud Logging."""

    TOKEN: ClassVar[str] = "LOGGING"


@dataclass
class MonitoringConfig(GcpServiceConfig):
    """Cloud Monitoring."""

    TOKEN: ClassVar[str] = "MONITORING"


@dataclass
class PubSubConfig(GcpServiceConfig):
    """Pub/Sub."""

    TOKEN: ClassVar[str] = "PUBSUB"


@dataclass
class ResourceManagerConfig(GcpServiceConfig):
    """Resource Manager."""

    TOKEN: ClassVar[str] = "RESOURCEMANAGER"


@dataclass
class SchedulerConfig(GcpServiceConfig):
    """Scheduler service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "SCHEDULER"

    invocation_enabled: bool = True
    tick_interval_seconds: int = 10

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "INVOCATION_ENABLED": self.invocation_enabled,
            "TICK_INTERVAL_SECONDS": self.tick_interval_seconds,
        }
        return settings


@dataclass
class SecretManagerConfig(GcpServiceConfig):
    """Secret Manager."""

    TOKEN: ClassVar[str] = "SECRETMANAGER"


@dataclass
class ServiceUsageConfig(GcpServiceConfig):
    """ServiceUsage service settings, matching the Java configuration contract."""

    TOKEN: ClassVar[str] = "SERVICEUSAGE"

    enforcement_enabled: bool = False
    default_enabled: tuple[str, ...] = (
        "analyticshub.googleapis.com",
        "apptopology.googleapis.com",
        "bigquery.googleapis.com",
        "bigqueryconnection.googleapis.com",
        "bigquerydatapolicy.googleapis.com",
        "bigquerydatatransfer.googleapis.com",
        "bigquerymigration.googleapis.com",
        "bigqueryreservation.googleapis.com",
        "bigquerystorage.googleapis.com",
        "cloudapis.googleapis.com",
        "cloudtrace.googleapis.com",
        "dataform.googleapis.com",
        "dataplex.googleapis.com",
        "datastore.googleapis.com",
        "logging.googleapis.com",
        "monitoring.googleapis.com",
        "servicemanagement.googleapis.com",
        "serviceusage.googleapis.com",
        "sql-component.googleapis.com",
        "storage-api.googleapis.com",
        "storage-component.googleapis.com",
        "storage.googleapis.com",
        "telemetry.googleapis.com",
    )

    def settings(self) -> dict[str, object]:
        settings: dict[str, object] = {
            "ENFORCEMENT_ENABLED": self.enforcement_enabled,
            "DEFAULT_ENABLED": ",".join(self.default_enabled),
        }
        return settings


@dataclass
class StsConfig(GcpServiceConfig):
    """Security Token Service."""

    TOKEN: ClassVar[str] = "STS"


@dataclass
class CloudBillingConfig(GcpServiceConfig):
    """Cloud Billing accounts and project associations."""

    TOKEN: ClassVar[str] = "CLOUDBILLING"


def _duration(value: timedelta) -> str:
    """Use millisecond duration syntax accepted by the emulator."""
    milliseconds = int(value.total_seconds() * 1000)
    return f"{milliseconds // 1000}s" if milliseconds % 1000 == 0 else f"{milliseconds}ms"
