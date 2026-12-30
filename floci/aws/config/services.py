"""Service configuration dataclasses for FlociContainer."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from floci.core import ConfigFile

if TYPE_CHECKING:
    from floci.aws.container import FlociContainer


def _env(container: FlociContainer, key: str, value: object) -> None:
    serialized = value.value if isinstance(value, Enum) else value
    container.with_env(
        key, str(serialized).lower() if isinstance(serialized, bool) else str(serialized)
    )


class SqsEndpointStrategy(str, Enum):
    """Queue URL format supported by the emulator."""

    FLOCI = "floci"
    AWS = "aws"


class Ec2MockPublicAddresses(str, Enum):
    """Public address allocation for mock EC2 instances."""

    NONE = "none"
    DOCUMENTATION = "documentation"
    FIXED = "fixed"


class DsqlBackend(str, Enum):
    """Where Aurora DSQL cluster databases live."""

    DOCKER = "docker"
    """A PostgreSQL container per cluster (needs the Docker socket)."""
    EXTERNAL = "external"
    """One PostgreSQL server that already runs, see ``DsqlConfig.external_host``."""


class ElbV2AlbZoneRule(str, Enum):
    """How many Availability Zones an Application Load Balancer must span."""

    AWS = "aws"
    """As on AWS: two distinct ordinary Availability Zones in every region."""
    ALLOW_SINGLE_ZONE = "allow-single-zone"
    """One Availability Zone is enough."""


@dataclass
class AcmConfig:
    enabled: bool = True
    validation_wait_seconds: int = 0

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ACM_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_ACM_VALIDATION_WAIT_SECONDS", self.validation_wait_seconds)


@dataclass
class ApiGatewayConfig:
    enabled: bool = True

    vtl_max_loops: int = 10000
    vtl_max_output_chars: int = 1048576
    vtl_timeout_millis: int = 5000

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_APIGATEWAY_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_APIGATEWAY_VTL_MAX_LOOPS", self.vtl_max_loops)
        _env(c, "FLOCI_SERVICES_APIGATEWAY_VTL_MAX_OUTPUT_CHARS", self.vtl_max_output_chars)
        _env(c, "FLOCI_SERVICES_APIGATEWAY_VTL_TIMEOUT_MILLIS", self.vtl_timeout_millis)


@dataclass
class ApiGatewayV2Config:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_APIGATEWAYV2_ENABLED", self.enabled)


@dataclass
class AppConfigConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_APPCONFIG_ENABLED", self.enabled)


@dataclass
class AppConfigDataConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_APPCONFIGDATA_ENABLED", self.enabled)


@dataclass
class AthenaConfig:
    enabled: bool = True
    mock: bool = False
    default_image: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ATHENA_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_ATHENA_MOCK", self.mock)
        if self.default_image is not None:
            _env(c, "FLOCI_SERVICES_DUCK_DEFAULT_IMAGE", self.default_image)


@dataclass
class BedrockRuntimeConfig:
    enabled: bool = True

    backend: str = "stub"
    proxy_url: str | None = None
    proxy_api_key: str | None = None
    proxy_default_model: str | None = None
    proxy_model_mapping: str | None = None
    proxy_passthrough: bool = False
    proxy_request_timeout_seconds: int = 60
    proxy_error_body_timeout_millis: int = 1000

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BEDROCK_RUNTIME_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_BEDROCK_RUNTIME_BACKEND", self.backend)
        if self.proxy_url is not None:
            _env(c, "FLOCI_SERVICES_BEDROCK_RUNTIME_PROXY_URL", self.proxy_url)
        if self.proxy_api_key is not None:
            _env(c, "FLOCI_SERVICES_BEDROCK_RUNTIME_PROXY_API_KEY", self.proxy_api_key)
        if self.proxy_default_model is not None:
            _env(c, "FLOCI_SERVICES_BEDROCK_RUNTIME_PROXY_DEFAULT_MODEL", self.proxy_default_model)
        if self.proxy_model_mapping is not None:
            _env(c, "FLOCI_SERVICES_BEDROCK_RUNTIME_PROXY_MODEL_MAPPING", self.proxy_model_mapping)
        _env(c, "FLOCI_SERVICES_BEDROCK_RUNTIME_PROXY_PASSTHROUGH", self.proxy_passthrough)
        _env(
            c,
            "FLOCI_SERVICES_BEDROCK_RUNTIME_PROXY_REQUEST_TIMEOUT_SECONDS",
            self.proxy_request_timeout_seconds,
        )
        _env(
            c,
            "FLOCI_SERVICES_BEDROCK_RUNTIME_PROXY_ERROR_BODY_TIMEOUT_MILLIS",
            self.proxy_error_body_timeout_millis,
        )


@dataclass
class CloudFormationConfig:
    enabled: bool = True

    deleted_stack_retention_seconds: int = 30
    allow_stub_lambda_code: bool = False
    allow_stub_unsupported_resource_types: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CLOUDFORMATION_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c,
            "FLOCI_SERVICES_CLOUDFORMATION_DELETED_STACK_RETENTION_SECONDS",
            self.deleted_stack_retention_seconds,
        )
        _env(c, "FLOCI_SERVICES_CLOUDFORMATION_ALLOW_STUB_LAMBDA_CODE", self.allow_stub_lambda_code)
        _env(
            c,
            "FLOCI_SERVICES_CLOUDFORMATION_ALLOW_STUB_UNSUPPORTED_RESOURCE_TYPES",
            self.allow_stub_unsupported_resource_types,
        )


@dataclass
class CloudWatchLogsConfig:
    enabled: bool = True
    max_events_per_query: int = 10000
    query_completion_delay_ms: int = 0
    max_stored_events: int = 20000

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CLOUDWATCHLOGS_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_CLOUDWATCHLOGS_MAX_EVENTS_PER_QUERY", self.max_events_per_query)
        _env(
            c,
            "FLOCI_SERVICES_CLOUDWATCHLOGS_QUERY_COMPLETION_DELAY_MS",
            self.query_completion_delay_ms,
        )
        _env(c, "FLOCI_SERVICES_CLOUDWATCHLOGS_MAX_STORED_EVENTS", self.max_stored_events)


@dataclass
class CloudWatchMetricsConfig:
    enabled: bool = True

    max_stored_datapoints: int = 100000
    """Datapoints kept per account in each namespace a service publishes by itself (such as
    ``AWS/SQS``), oldest dropped first; ``0`` or less keeps them all."""

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CLOUDWATCHMETRICS_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c, "FLOCI_SERVICES_CLOUDWATCHMETRICS_MAX_STORED_DATAPOINTS", self.max_stored_datapoints
        )


@dataclass
class CodeBuildConfig:
    enabled: bool = True

    docker_network: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CODEBUILD_ENABLED", self.enabled)
        if not self.enabled:
            return
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_CODEBUILD_DOCKER_NETWORK", self.docker_network)


@dataclass
class CodeDeployConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CODEDEPLOY_ENABLED", self.enabled)


@dataclass
class CognitoConfig:
    enabled: bool = True

    enforce_token_validity_limits: bool = True
    google_issuer: str = "https://accounts.google.com"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_COGNITO_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c,
            "FLOCI_SERVICES_COGNITO_ENFORCE_TOKEN_VALIDITY_LIMITS",
            self.enforce_token_validity_limits,
        )
        _env(c, "FLOCI_SERVICES_COGNITO_GOOGLE_ISSUER", self.google_issuer)


@dataclass
class DynamoDbConfig:
    enabled: bool = True

    vector_index_allocation_seconds: int = 4
    vector_index_backfill_seconds: int = 10
    backend: str = "native"
    local_endpoint: str | None = None
    local_connect_timeout_seconds: int = 2
    local_request_timeout_seconds: int = 10
    latest_restorable_lag_seconds: int = 300
    stream_shard_count: int = 1
    stream_shard_rollover_seconds: int = 0
    """Seconds a stream shard stays open before a child shard takes its keys; ``0`` keeps it."""
    stream_iterator_expiry_enabled: bool = False
    stream_retention_enabled: bool = False
    stream_max_records: int = 1000
    transaction_conflicts_enabled: bool = False
    randomize_attribute_order: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_DYNAMODB_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c,
            "FLOCI_SERVICES_DYNAMODB_VECTOR_INDEX_ALLOCATION_SECONDS",
            self.vector_index_allocation_seconds,
        )
        _env(
            c,
            "FLOCI_SERVICES_DYNAMODB_VECTOR_INDEX_BACKFILL_SECONDS",
            self.vector_index_backfill_seconds,
        )
        _env(c, "FLOCI_SERVICES_DYNAMODB_BACKEND", self.backend)
        if self.local_endpoint is not None:
            _env(c, "FLOCI_SERVICES_DYNAMODB_LOCAL_ENDPOINT", self.local_endpoint)
        _env(
            c,
            "FLOCI_SERVICES_DYNAMODB_LOCAL_CONNECT_TIMEOUT_SECONDS",
            self.local_connect_timeout_seconds,
        )
        _env(
            c,
            "FLOCI_SERVICES_DYNAMODB_LOCAL_REQUEST_TIMEOUT_SECONDS",
            self.local_request_timeout_seconds,
        )
        _env(
            c,
            "FLOCI_SERVICES_DYNAMODB_LATEST_RESTORABLE_LAG_SECONDS",
            self.latest_restorable_lag_seconds,
        )
        _env(c, "FLOCI_SERVICES_DYNAMODB_STREAM_SHARD_COUNT", self.stream_shard_count)
        _env(
            c,
            "FLOCI_SERVICES_DYNAMODB_STREAM_SHARD_ROLLOVER_SECONDS",
            self.stream_shard_rollover_seconds,
        )
        _env(
            c,
            "FLOCI_SERVICES_DYNAMODB_STREAM_ITERATOR_EXPIRY_ENABLED",
            self.stream_iterator_expiry_enabled,
        )
        _env(c, "FLOCI_SERVICES_DYNAMODB_STREAM_RETENTION_ENABLED", self.stream_retention_enabled)
        _env(c, "FLOCI_SERVICES_DYNAMODB_STREAM_MAX_RECORDS", self.stream_max_records)
        _env(
            c,
            "FLOCI_SERVICES_DYNAMODB_TRANSACTION_CONFLICTS_ENABLED",
            self.transaction_conflicts_enabled,
        )
        _env(c, "FLOCI_SERVICES_DYNAMODB_RANDOMIZE_ATTRIBUTE_ORDER", self.randomize_attribute_order)


@dataclass
class Ec2Config:
    enabled: bool = True
    mock: bool = False
    imds_port: int = 9169

    auto_scaling_enabled: bool = True

    ssh_port_range_start: int = 2200
    ssh_port_range_end: int = 2299
    publish_security_group_ports: bool = True
    app_port_range_start: int = 30000
    max_published_ports_per_instance: int = 2
    socat_image: str = "alpine/socat"
    aws_faithful_private_ip: bool = False
    container_ips_routable: bool | None = None
    image_catalog_file: str | None = None
    reconcile_containers_on_startup: bool = True
    volume_block_devices: bool = True
    volume_helper_image: str = "alpine:3.21"
    instance_resource_limits: bool = True
    vpc_networks_enabled: bool = True
    vpc_networks_fallback_pool: str = "10.240.0.0/12"
    vpc_networks_fallback_prefix_length: int = 16
    vpc_networks_reconcile_on_startup: bool = True
    vpc_networks_driver: str = "bridge"
    managed_prefix_list_catalog_path: str | None = None
    enforce_vcpu_quotas: bool = False
    public_ip_from_service_network: bool = False
    mock_public_address: str | None = None
    app_ports_count: int = 10
    mock_public_addresses: Ec2MockPublicAddresses = Ec2MockPublicAddresses.NONE
    image_catalog: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EC2_ENABLED", self.enabled)
        _env(c, "FLOCI_SERVICES_AUTOSCALING_ENABLED", self.auto_scaling_enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_EC2_MOCK", self.mock)
        _env(c, "FLOCI_SERVICES_EC2_IMDS_PORT", self.imds_port)
        _env(c, "FLOCI_SERVICES_EC2_SSH_PORT_RANGE_START", self.ssh_port_range_start)
        _env(c, "FLOCI_SERVICES_EC2_SSH_PORT_RANGE_END", self.ssh_port_range_end)
        _env(
            c, "FLOCI_SERVICES_EC2_PUBLISH_SECURITY_GROUP_PORTS", self.publish_security_group_ports
        )
        _env(c, "FLOCI_SERVICES_EC2_APP_PORT_RANGE_START", self.app_port_range_start)
        _env(
            c,
            "FLOCI_SERVICES_EC2_MAX_PUBLISHED_PORTS_PER_INSTANCE",
            self.max_published_ports_per_instance,
        )
        _env(c, "FLOCI_SERVICES_EC2_SOCAT_IMAGE", self.socat_image)
        _env(c, "FLOCI_SERVICES_EC2_AWS_FAITHFUL_PRIVATE_IP", self.aws_faithful_private_ip)
        if self.container_ips_routable is not None:
            _env(c, "FLOCI_SERVICES_EC2_CONTAINER_IPS_ROUTABLE", self.container_ips_routable)
        if self.image_catalog_file is not None or self.image_catalog is not None:
            _env(
                c,
                "FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH",
                self.image_catalog_file
                if self.image_catalog_file is not None
                else "/tmp/floci-ec2-image-catalog.yaml",
            )
        _env(
            c,
            "FLOCI_SERVICES_EC2_RECONCILE_CONTAINERS_ON_STARTUP",
            self.reconcile_containers_on_startup,
        )
        _env(c, "FLOCI_SERVICES_EC2_VOLUME_BLOCK_DEVICES", self.volume_block_devices)
        _env(c, "FLOCI_SERVICES_EC2_VOLUME_HELPER_IMAGE", self.volume_helper_image)
        _env(c, "FLOCI_SERVICES_EC2_INSTANCE_RESOURCE_LIMITS", self.instance_resource_limits)
        _env(c, "FLOCI_SERVICES_EC2_VPC_NETWORKS_ENABLED", self.vpc_networks_enabled)
        _env(c, "FLOCI_SERVICES_EC2_VPC_NETWORKS_FALLBACK_POOL", self.vpc_networks_fallback_pool)
        _env(
            c,
            "FLOCI_SERVICES_EC2_VPC_NETWORKS_FALLBACK_PREFIX_LENGTH",
            self.vpc_networks_fallback_prefix_length,
        )
        _env(
            c,
            "FLOCI_SERVICES_EC2_VPC_NETWORKS_RECONCILE_ON_STARTUP",
            self.vpc_networks_reconcile_on_startup,
        )
        _env(c, "FLOCI_SERVICES_EC2_VPC_NETWORKS_DRIVER", self.vpc_networks_driver)
        if self.managed_prefix_list_catalog_path is not None:
            _env(
                c,
                "FLOCI_SERVICES_EC2_MANAGED_PREFIX_LIST_CATALOG_PATH",
                self.managed_prefix_list_catalog_path,
            )
        _env(c, "FLOCI_SERVICES_EC2_ENFORCE_VCPU_QUOTAS", self.enforce_vcpu_quotas)
        _env(
            c,
            "FLOCI_SERVICES_EC2_PUBLIC_IP_FROM_SERVICE_NETWORK",
            self.public_ip_from_service_network,
        )
        if self.mock_public_address is not None:
            _env(c, "FLOCI_SERVICES_EC2_MOCK_PUBLIC_ADDRESS", self.mock_public_address)
        _env(
            c,
            "FLOCI_SERVICES_EC2_APP_PORT_RANGE_END",
            self.app_port_range_start + self.app_ports_count - 1,
        )
        _env(c, "FLOCI_SERVICES_EC2_MOCK_PUBLIC_ADDRESSES", self.mock_public_addresses)

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if not self.enabled:
            return
        c.with_exposed_ports(int(c.env.get("FLOCI_SERVICES_EC2_IMDS_PORT", str(self.imds_port))))
        if (
            c.env.get(
                "FLOCI_SERVICES_EC2_PUBLISH_SECURITY_GROUP_PORTS",
                str(self.publish_security_group_ports),
            ).lower()
            == "true"
        ):
            base = int(
                c.env.get("FLOCI_SERVICES_EC2_APP_PORT_RANGE_START", str(self.app_port_range_start))
            )
            maximum = int(
                c.env.get(
                    "FLOCI_SERVICES_EC2_APP_PORT_RANGE_END", str(base + self.app_ports_count - 1)
                )
            )
            c.with_exposed_ports(*range(base, maximum + 1))

    def container_files(self) -> tuple[ConfigFile, ...]:
        if not self.enabled or self.image_catalog is None:
            return ()
        return (
            ConfigFile(
                "FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH",
                self.image_catalog_file
                if self.image_catalog_file is not None
                else "/tmp/floci-ec2-image-catalog.yaml",
                self.image_catalog,
            ),
        )


@dataclass
class EcrConfig:
    enabled: bool = True
    registry_image: str = "registry:2"
    registry_base_port: int = 5100
    registry_port_count: int = 100

    registry_container_name: str = "floci-ecr-registry"
    tls_enabled: bool = False
    uri_style: str = "hostname"
    docker_network: str | None = None
    tls_uri: bool = False
    prefer_local_images: bool = True
    registry_ports_count: int | None = None
    lifecycle_sweep_enabled: bool = True
    lifecycle_sweep_interval_seconds: int = 60

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ECR_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_ECR_REGISTRY_IMAGE", self.registry_image)
        _env(c, "FLOCI_SERVICES_ECR_REGISTRY_CONTAINER_NAME", self.registry_container_name)
        _env(c, "FLOCI_SERVICES_ECR_REGISTRY_BASE_PORT", self.registry_base_port)
        _env(c, "FLOCI_SERVICES_ECR_TLS_ENABLED", self.tls_enabled)
        _env(c, "FLOCI_SERVICES_ECR_URI_STYLE", self.uri_style)
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_ECR_DOCKER_NETWORK", self.docker_network)
        _env(c, "FLOCI_SERVICES_ECR_TLS_URI", self.tls_uri)
        _env(c, "FLOCI_SERVICES_ECR_PREFER_LOCAL_IMAGES", self.prefer_local_images)
        _env(c, "FLOCI_SERVICES_ECR_LIFECYCLE_SWEEP_ENABLED", self.lifecycle_sweep_enabled)
        _env(
            c,
            "FLOCI_SERVICES_ECR_LIFECYCLE_SWEEP_INTERVAL_SECONDS",
            self.lifecycle_sweep_interval_seconds,
        )
        _env(
            c,
            "FLOCI_SERVICES_ECR_REGISTRY_MAX_PORT",
            self.registry_base_port
            + (
                self.registry_ports_count
                if self.registry_ports_count is not None
                else self.registry_port_count
            )
            - 1,
        )

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if not self.enabled:
            return
        base = int(c.env.get("FLOCI_SERVICES_ECR_REGISTRY_BASE_PORT", str(self.registry_base_port)))
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_ECR_REGISTRY_MAX_PORT",
                str(
                    base
                    + (
                        self.registry_ports_count
                        if self.registry_ports_count is not None
                        else self.registry_port_count
                    )
                    - 1
                ),
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class EcsConfig:
    enabled: bool = True
    mock: bool = False

    docker_network: str | None = None
    default_memory_mb: int = 512
    default_cpu_units: int = 256
    publish_awsvpc_ports_to_host: bool = False
    host_volume_roots: list[str] | None = None
    allow_unsafe_host_volumes: bool = False
    reconcile_containers_on_startup: bool = True
    image_pull_behavior: str = "default"
    task_role_credentials_enabled: bool = False
    task_role_credentials_ttl_seconds: int = 21600
    task_role_credentials_port: int = 51679
    task_role_credentials_proxy_image: str = "floci/network-helper:local"
    dynamic_awsvpc_host_ports: bool = False
    host_port_bind_address: str = "127.0.0.1"
    allow_privileged_containers: bool = False
    shared_task_network: bool = False

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ECS_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_ECS_MOCK", self.mock)
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_ECS_DOCKER_NETWORK", self.docker_network)
        _env(c, "FLOCI_SERVICES_ECS_DEFAULT_MEMORY_MB", self.default_memory_mb)
        _env(c, "FLOCI_SERVICES_ECS_DEFAULT_CPU_UNITS", self.default_cpu_units)
        _env(
            c, "FLOCI_SERVICES_ECS_PUBLISH_AWSVPC_PORTS_TO_HOST", self.publish_awsvpc_ports_to_host
        )
        if self.host_volume_roots:
            _env(c, "FLOCI_SERVICES_ECS_HOST_VOLUME_ROOTS", ",".join(self.host_volume_roots))
        _env(c, "FLOCI_SERVICES_ECS_ALLOW_UNSAFE_HOST_VOLUMES", self.allow_unsafe_host_volumes)
        _env(
            c,
            "FLOCI_SERVICES_ECS_RECONCILE_CONTAINERS_ON_STARTUP",
            self.reconcile_containers_on_startup,
        )
        _env(c, "FLOCI_SERVICES_ECS_IMAGE_PULL_BEHAVIOR", self.image_pull_behavior)
        _env(
            c,
            "FLOCI_SERVICES_ECS_TASK_ROLE_CREDENTIALS_ENABLED",
            self.task_role_credentials_enabled,
        )
        _env(
            c,
            "FLOCI_SERVICES_ECS_TASK_ROLE_CREDENTIALS_TTL_SECONDS",
            self.task_role_credentials_ttl_seconds,
        )
        _env(c, "FLOCI_SERVICES_ECS_TASK_ROLE_CREDENTIALS_PORT", self.task_role_credentials_port)
        _env(
            c,
            "FLOCI_SERVICES_ECS_TASK_ROLE_CREDENTIALS_PROXY_IMAGE",
            self.task_role_credentials_proxy_image,
        )
        _env(c, "FLOCI_SERVICES_ECS_DYNAMIC_AWSVPC_HOST_PORTS", self.dynamic_awsvpc_host_ports)
        _env(c, "FLOCI_SERVICES_ECS_HOST_PORT_BIND_ADDRESS", self.host_port_bind_address)
        _env(c, "FLOCI_SERVICES_ECS_ALLOW_PRIVILEGED_CONTAINERS", self.allow_privileged_containers)
        _env(c, "FLOCI_SERVICES_ECS_SHARED_TASK_NETWORK", self.shared_task_network)


@dataclass
class EksConfig:
    enabled: bool = True
    mock: bool = False
    provider: str = "k3s"
    default_image: str = "rancher/k3s:latest"
    api_server_base_port: int = 6500
    api_server_port_count: int = 100

    docker_network: str | None = None
    endpoint_mode: str = "host"
    iam_auth_webhook: bool = True
    ecr_registry_mirror: bool = True
    disable_cni: bool = False
    default_storage_class: bool = False
    max_memory_mib: int = 0
    max_vcpus: int = 0
    image_template: str | None = None
    imds: bool = False
    imds_pod_network: bool = False
    irsa_signing_key: bool = True
    pod_identity_webhook: bool = True
    embedded_dns: bool = True
    vpc_route_programming: bool = True
    node_instance_type: str | None = None
    endpoint_host: str | None = None
    api_server_ports_count: int | None = None
    block_storage_provisioner_image: str = "rancher/local-path-provisioner:v0.0.35"
    block_storage_helper_image: str = "rancher/mirrored-library-busybox:1.37.0"
    vpc_pod_network: bool = False
    vpc_pod_prefixes: int = 2

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EKS_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_EKS_MOCK", self.mock)
        _env(c, "FLOCI_SERVICES_EKS_PROVIDER", self.provider)
        _env(c, "FLOCI_SERVICES_EKS_DEFAULT_IMAGE", self.default_image)
        _env(c, "FLOCI_SERVICES_EKS_API_SERVER_BASE_PORT", self.api_server_base_port)
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_EKS_DOCKER_NETWORK", self.docker_network)
        _env(c, "FLOCI_SERVICES_EKS_ENDPOINT_MODE", self.endpoint_mode)
        _env(c, "FLOCI_SERVICES_EKS_IAM_AUTH_WEBHOOK", self.iam_auth_webhook)
        _env(c, "FLOCI_SERVICES_EKS_ECR_REGISTRY_MIRROR", self.ecr_registry_mirror)
        _env(c, "FLOCI_SERVICES_EKS_DISABLE_CNI", self.disable_cni)
        _env(c, "FLOCI_SERVICES_EKS_DEFAULT_STORAGE_CLASS", self.default_storage_class)
        _env(c, "FLOCI_SERVICES_EKS_MAX_MEMORY_MIB", self.max_memory_mib)
        _env(c, "FLOCI_SERVICES_EKS_MAX_VCPUS", self.max_vcpus)
        if self.image_template is not None:
            _env(c, "FLOCI_SERVICES_EKS_IMAGE_TEMPLATE", self.image_template)
        _env(c, "FLOCI_SERVICES_EKS_IMDS", self.imds)
        _env(c, "FLOCI_SERVICES_EKS_IMDS_POD_NETWORK", self.imds_pod_network)
        _env(c, "FLOCI_SERVICES_EKS_IRSA_SIGNING_KEY", self.irsa_signing_key)
        _env(c, "FLOCI_SERVICES_EKS_POD_IDENTITY_WEBHOOK", self.pod_identity_webhook)
        _env(c, "FLOCI_SERVICES_EKS_EMBEDDED_DNS", self.embedded_dns)
        _env(c, "FLOCI_SERVICES_EKS_VPC_ROUTE_PROGRAMMING", self.vpc_route_programming)
        if self.node_instance_type is not None:
            _env(c, "FLOCI_SERVICES_EKS_NODE_INSTANCE_TYPE", self.node_instance_type)
        if self.endpoint_host is not None:
            _env(c, "FLOCI_SERVICES_EKS_ENDPOINT_HOST", self.endpoint_host)
        _env(
            c,
            "FLOCI_SERVICES_EKS_BLOCK_STORAGE_PROVISIONER_IMAGE",
            self.block_storage_provisioner_image,
        )
        _env(c, "FLOCI_SERVICES_EKS_BLOCK_STORAGE_HELPER_IMAGE", self.block_storage_helper_image)
        _env(c, "FLOCI_SERVICES_EKS_VPC_POD_NETWORK", self.vpc_pod_network)
        _env(c, "FLOCI_SERVICES_EKS_VPC_POD_PREFIXES", self.vpc_pod_prefixes)
        _env(
            c,
            "FLOCI_SERVICES_EKS_API_SERVER_MAX_PORT",
            self.api_server_base_port
            + (
                self.api_server_ports_count
                if self.api_server_ports_count is not None
                else self.api_server_port_count
            )
            - 1,
        )

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if not self.enabled:
            return
        base = int(
            c.env.get("FLOCI_SERVICES_EKS_API_SERVER_BASE_PORT", str(self.api_server_base_port))
        )
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_EKS_API_SERVER_MAX_PORT",
                str(
                    base
                    + (
                        self.api_server_ports_count
                        if self.api_server_ports_count is not None
                        else self.api_server_port_count
                    )
                    - 1
                ),
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class ElastiCacheConfig:
    enabled: bool = True
    default_image: str = "valkey/valkey:8"
    proxy_base_port: int = 6379
    proxy_port_count: int = 21

    default_memcached_image: str = "memcached:1.6"
    docker_network: str | None = None
    cluster_announce_hostname: str | None = None
    proxy_ports_count: int | None = None
    shell_less_backend: bool = False
    shell_less_backend_dbfilename: str = "dump.rdb"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ELASTICACHE_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_ELASTICACHE_PROXY_BASE_PORT", self.proxy_base_port)
        _env(c, "FLOCI_SERVICES_ELASTICACHE_DEFAULT_IMAGE", self.default_image)
        _env(c, "FLOCI_SERVICES_ELASTICACHE_DEFAULT_MEMCACHED_IMAGE", self.default_memcached_image)
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_ELASTICACHE_DOCKER_NETWORK", self.docker_network)
        if self.cluster_announce_hostname is not None:
            _env(
                c,
                "FLOCI_SERVICES_ELASTICACHE_CLUSTER_ANNOUNCE_HOSTNAME",
                self.cluster_announce_hostname,
            )
        _env(c, "FLOCI_SERVICES_ELASTICACHE_SHELL_LESS_BACKEND", self.shell_less_backend)
        _env(
            c,
            "FLOCI_SERVICES_ELASTICACHE_SHELL_LESS_BACKEND_DBFILENAME",
            self.shell_less_backend_dbfilename,
        )
        _env(
            c,
            "FLOCI_SERVICES_ELASTICACHE_PROXY_MAX_PORT",
            self.proxy_base_port
            + (
                self.proxy_ports_count
                if self.proxy_ports_count is not None
                else self.proxy_port_count
            )
            - 1,
        )

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if not self.enabled:
            return
        base = int(
            c.env.get("FLOCI_SERVICES_ELASTICACHE_PROXY_BASE_PORT", str(self.proxy_base_port))
        )
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_ELASTICACHE_PROXY_MAX_PORT",
                str(
                    base
                    + (
                        self.proxy_ports_count
                        if self.proxy_ports_count is not None
                        else self.proxy_port_count
                    )
                    - 1
                ),
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class ElbV2Config:
    enabled: bool = True
    mock: bool = False

    backend_keep_alive: bool = True
    backend_keep_alive_timeout_seconds: int = 60

    listener_ports: list[int] | None = None
    alb_zone_rule: ElbV2AlbZoneRule = ElbV2AlbZoneRule.AWS

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ELBV2_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_ELBV2_MOCK", self.mock)
        _env(c, "FLOCI_SERVICES_ELBV2_BACKEND_KEEP_ALIVE", self.backend_keep_alive)
        _env(
            c,
            "FLOCI_SERVICES_ELBV2_BACKEND_KEEP_ALIVE_TIMEOUT_SECONDS",
            self.backend_keep_alive_timeout_seconds,
        )
        _env(c, "FLOCI_SERVICES_ELBV2_ALB_ZONE_RULE", self.alb_zone_rule)

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if self.enabled:
            c.with_exposed_ports(*(self.listener_ports or []))


@dataclass
class EventBridgeConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EVENTBRIDGE_ENABLED", self.enabled)


@dataclass
class FirehoseConfig:
    enabled: bool = True

    tick_interval_seconds: int = 1
    flush_record_count: int = 0
    staging_bucket: str = "floci-firehose-staging"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_FIREHOSE_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_FIREHOSE_TICK_INTERVAL_SECONDS", self.tick_interval_seconds)
        _env(c, "FLOCI_SERVICES_FIREHOSE_FLUSH_RECORD_COUNT", self.flush_record_count)
        _env(c, "FLOCI_SERVICES_FIREHOSE_STAGING_BUCKET", self.staging_bucket)


@dataclass
class GlueConfig:
    enabled: bool = True

    job_run_duration_seconds: int = 0
    crawler_run_duration_seconds: int = 0
    runner_mode: str = "immediate"
    """``immediate`` completes job runs by time; ``docker`` runs them in a container of ``image``
    (and then needs the Docker socket, which the container mounts on its own)."""
    image: str = "public.ecr.aws/glue/aws-glue-libs:5"
    docker_network: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_GLUE_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_GLUE_JOB_RUN_DURATION_SECONDS", self.job_run_duration_seconds)
        _env(
            c, "FLOCI_SERVICES_GLUE_CRAWLER_RUN_DURATION_SECONDS", self.crawler_run_duration_seconds
        )
        _env(c, "FLOCI_SERVICES_GLUE_RUNNER_MODE", self.runner_mode)
        _env(c, "FLOCI_SERVICES_GLUE_IMAGE", self.image)
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_GLUE_DOCKER_NETWORK", self.docker_network)


@dataclass
class IamConfig:
    enabled: bool = True
    enforcement_enabled: bool = False

    seed_deployer_principal: bool = False
    account_alias: str | None = None
    seed_deployer_access_key_id: str = "floci"
    partner_permission_boundaries_path: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_IAM_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_IAM_ENFORCEMENT_ENABLED", self.enforcement_enabled)
        _env(c, "FLOCI_SERVICES_IAM_SEED_DEPLOYER_PRINCIPAL", self.seed_deployer_principal)
        if self.account_alias is not None:
            _env(c, "FLOCI_SERVICES_IAM_ACCOUNT_ALIAS", self.account_alias)
        _env(c, "FLOCI_SERVICES_IAM_SEED_DEPLOYER_ACCESS_KEY_ID", self.seed_deployer_access_key_id)
        if self.partner_permission_boundaries_path is not None:
            _env(
                c,
                "FLOCI_SERVICES_IAM_PARTNER_PERMISSION_BOUNDARIES_PATH",
                self.partner_permission_boundaries_path,
            )


@dataclass
class KinesisConfig:
    enabled: bool = True

    list_shards_next_token_ttl_millis: int = 300000
    creating_delay_millis: int = 0
    updating_delay_millis: int = 0

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_KINESIS_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c,
            "FLOCI_SERVICES_KINESIS_LIST_SHARDS_NEXT_TOKEN_TTL_MILLIS",
            self.list_shards_next_token_ttl_millis,
        )
        _env(c, "FLOCI_SERVICES_KINESIS_CREATING_DELAY_MILLIS", self.creating_delay_millis)
        _env(c, "FLOCI_SERVICES_KINESIS_UPDATING_DELAY_MILLIS", self.updating_delay_millis)


@dataclass
class KmsConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_KMS_ENABLED", self.enabled)


@dataclass
class LambdaConfig:
    enabled: bool = True
    default_memory_mb: int = 128
    default_timeout_seconds: int = 3
    ephemeral: bool = False
    hot_reload_enabled: bool = False
    runtime_api_base_port: int = 9200
    runtime_api_port_count: int = 100
    expose_runtime_ports: bool = False
    docker_network: str | None = None

    durable_sweep_enabled: bool = True
    durable_sweep_interval_seconds: int = 1
    poll_interval_ms: int = 1000
    container_idle_timeout_seconds: int = 300
    region_concurrency_limit: int = 1000
    unreserved_concurrency_min: int = 100
    aws_config_path: str | None = None
    extra_hosts: list[str] | None = None
    ecr_base_uri: str = "public.ecr.aws"
    container_name_prefix: str | None = None
    code_volume_populate_concurrency: int | None = None
    zip_max_entries: int = 100000
    async_retry_delay_seconds: int = 60
    honour_architectures: bool = False
    warm_pool_max_per_function: int | None = None
    warm_pool_max_total: int = 128
    """Idle Lambda containers kept across all functions (Java default 128; ``0`` = unbounded)."""
    docker_flags: str | None = None
    accept_external_layer_arns: bool = False
    reconcile_containers_on_startup: bool = True
    init_timeout_seconds: int = 10
    container_drain_timeout_seconds: int = 15
    runtime_api_ports_count: int | None = None
    hot_reload_allowed_paths: list[str] | None = None
    reactive_s3_sync_enabled: bool = True
    reactive_s3_sync_async: bool = False
    runtime_images: dict[str, str] | None = None
    docker_host_override: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_LAMBDA_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_LAMBDA_EPHEMERAL", self.ephemeral)
        _env(c, "FLOCI_SERVICES_LAMBDA_DEFAULT_MEMORY_MB", self.default_memory_mb)
        _env(c, "FLOCI_SERVICES_LAMBDA_DEFAULT_TIMEOUT_SECONDS", self.default_timeout_seconds)
        _env(c, "FLOCI_SERVICES_LAMBDA_DURABLE_SWEEP_ENABLED", self.durable_sweep_enabled)
        _env(
            c,
            "FLOCI_SERVICES_LAMBDA_DURABLE_SWEEP_INTERVAL_SECONDS",
            self.durable_sweep_interval_seconds,
        )
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_LAMBDA_DOCKER_NETWORK", self.docker_network)
        _env(c, "FLOCI_SERVICES_LAMBDA_RUNTIME_API_BASE_PORT", self.runtime_api_base_port)
        _env(c, "FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS", self.poll_interval_ms)
        _env(
            c,
            "FLOCI_SERVICES_LAMBDA_CONTAINER_IDLE_TIMEOUT_SECONDS",
            self.container_idle_timeout_seconds,
        )
        _env(c, "FLOCI_SERVICES_LAMBDA_REGION_CONCURRENCY_LIMIT", self.region_concurrency_limit)
        _env(c, "FLOCI_SERVICES_LAMBDA_UNRESERVED_CONCURRENCY_MIN", self.unreserved_concurrency_min)
        if self.aws_config_path is not None and self.aws_config_path.strip():
            _env(c, "FLOCI_SERVICES_LAMBDA_AWS_CONFIG_PATH", self.aws_config_path)
        if self.extra_hosts:
            _env(c, "FLOCI_SERVICES_LAMBDA_EXTRA_HOSTS", ",".join(self.extra_hosts))
        _env(c, "FLOCI_SERVICES_LAMBDA_ECR_BASE_URI", self.ecr_base_uri)
        if self.container_name_prefix is not None and self.container_name_prefix.strip():
            _env(c, "FLOCI_SERVICES_LAMBDA_CONTAINER_NAME_PREFIX", self.container_name_prefix)
        if self.code_volume_populate_concurrency is not None:
            _env(
                c,
                "FLOCI_SERVICES_LAMBDA_CODE_VOLUME_POPULATE_CONCURRENCY",
                self.code_volume_populate_concurrency,
            )
        _env(c, "FLOCI_SERVICES_LAMBDA_ZIP_MAX_ENTRIES", self.zip_max_entries)
        _env(c, "FLOCI_SERVICES_LAMBDA_ASYNC_RETRY_DELAY_SECONDS", self.async_retry_delay_seconds)
        _env(c, "FLOCI_SERVICES_LAMBDA_HONOUR_ARCHITECTURES", self.honour_architectures)
        if self.warm_pool_max_per_function is not None:
            _env(
                c,
                "FLOCI_SERVICES_LAMBDA_WARM_POOL_MAX_PER_FUNCTION",
                self.warm_pool_max_per_function,
            )
        _env(c, "FLOCI_SERVICES_LAMBDA_WARM_POOL_MAX_TOTAL", self.warm_pool_max_total)
        if self.docker_flags is not None:
            _env(c, "FLOCI_SERVICES_LAMBDA_DOCKER_FLAGS", self.docker_flags)
        _env(c, "FLOCI_SERVICES_LAMBDA_ACCEPT_EXTERNAL_LAYER_ARNS", self.accept_external_layer_arns)
        _env(
            c,
            "FLOCI_SERVICES_LAMBDA_RECONCILE_CONTAINERS_ON_STARTUP",
            self.reconcile_containers_on_startup,
        )
        _env(c, "FLOCI_SERVICES_LAMBDA_INIT_TIMEOUT_SECONDS", self.init_timeout_seconds)
        _env(
            c,
            "FLOCI_SERVICES_LAMBDA_CONTAINER_DRAIN_TIMEOUT_SECONDS",
            self.container_drain_timeout_seconds,
        )
        _env(
            c,
            "FLOCI_SERVICES_LAMBDA_RUNTIME_API_MAX_PORT",
            self.runtime_api_base_port
            + (
                self.runtime_api_ports_count
                if self.runtime_api_ports_count is not None
                else self.runtime_api_port_count
            )
            - 1,
        )
        _env(c, "FLOCI_SERVICES_LAMBDA_HOT_RELOAD_ENABLED", self.hot_reload_enabled)
        if self.hot_reload_allowed_paths:
            _env(
                c,
                "FLOCI_SERVICES_LAMBDA_HOT_RELOAD_ALLOWED_PATHS",
                ",".join(self.hot_reload_allowed_paths),
            )
        _env(c, "FLOCI_SERVICES_LAMBDA_REACTIVE_S3_SYNC_ENABLED", self.reactive_s3_sync_enabled)
        _env(c, "FLOCI_SERVICES_LAMBDA_REACTIVE_S3_SYNC_ASYNC", self.reactive_s3_sync_async)
        for runtime, image in (self.runtime_images or {}).items():
            runtime_key = re.sub(r"[^A-Z0-9]", "_", runtime.upper())
            _env(c, "FLOCI_SERVICES_LAMBDA_RUNTIME_IMAGES__" + runtime_key + "__", image)
        if self.docker_host_override is not None:
            _env(c, "FLOCI_DOCKER_HOST_OVERRIDE", self.docker_host_override)

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if not self.enabled or not self.expose_runtime_ports:
            return
        base = int(
            c.env.get(
                "FLOCI_SERVICES_LAMBDA_RUNTIME_API_BASE_PORT", str(self.runtime_api_base_port)
            )
        )
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_LAMBDA_RUNTIME_API_MAX_PORT",
                str(
                    base
                    + (
                        self.runtime_api_ports_count
                        if self.runtime_api_ports_count is not None
                        else self.runtime_api_port_count
                    )
                    - 1
                ),
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class MskConfig:
    enabled: bool = True
    mock: bool = False
    default_image: str = "redpandadata/redpanda:latest"

    kafka_host_port_base: int = 9300
    bootstrap_hostname: str | None = None
    scram_reconciliation_interval_ms: int = 5000

    kafka_host_ports_count: int = 10

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_MSK_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_MSK_MOCK", self.mock)
        _env(c, "FLOCI_SERVICES_MSK_DEFAULT_IMAGE", self.default_image)
        _env(c, "FLOCI_SERVICES_MSK_KAFKA_HOST_PORT_BASE", self.kafka_host_port_base)
        if self.bootstrap_hostname is not None:
            _env(c, "FLOCI_SERVICES_MSK_BOOTSTRAP_HOSTNAME", self.bootstrap_hostname)
        _env(
            c,
            "FLOCI_SERVICES_MSK_SCRAM_RECONCILIATION_INTERVAL_MS",
            self.scram_reconciliation_interval_ms,
        )
        _env(
            c,
            "FLOCI_SERVICES_MSK_KAFKA_HOST_PORT_MAX",
            self.kafka_host_port_base + self.kafka_host_ports_count - 1,
        )

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if not self.enabled:
            return
        base = int(
            c.env.get("FLOCI_SERVICES_MSK_KAFKA_HOST_PORT_BASE", str(self.kafka_host_port_base))
        )
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_MSK_KAFKA_HOST_PORT_MAX",
                str(base + self.kafka_host_ports_count - 1),
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class OpenSearchConfig:
    enabled: bool = True
    mock: bool = False
    default_image: str = "opensearchproject/opensearch:2"
    proxy_base_port: int = 9400
    proxy_port_count: int = 100

    data_volume: str | None = None
    docker_network: str | None = None
    proxy_ports_count: int | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_OPENSEARCH_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_OPENSEARCH_MOCK", self.mock)
        _env(c, "FLOCI_SERVICES_OPENSEARCH_DEFAULT_IMAGE", self.default_image)
        _env(c, "FLOCI_SERVICES_OPENSEARCH_PROXY_BASE_PORT", self.proxy_base_port)
        if self.data_volume is not None:
            _env(c, "FLOCI_SERVICES_OPENSEARCH_DATA_VOLUME", self.data_volume)
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_OPENSEARCH_DOCKER_NETWORK", self.docker_network)
        _env(
            c,
            "FLOCI_SERVICES_OPENSEARCH_PROXY_MAX_PORT",
            self.proxy_base_port
            + (
                self.proxy_ports_count
                if self.proxy_ports_count is not None
                else self.proxy_port_count
            )
            - 1,
        )

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if not self.enabled:
            return
        base = int(
            c.env.get("FLOCI_SERVICES_OPENSEARCH_PROXY_BASE_PORT", str(self.proxy_base_port))
        )
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_OPENSEARCH_PROXY_MAX_PORT",
                str(
                    base
                    + (
                        self.proxy_ports_count
                        if self.proxy_ports_count is not None
                        else self.proxy_port_count
                    )
                    - 1
                ),
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class PipesConfig:
    enabled: bool = True

    kafka_rest_bridge_default_image: str = "ghcr.io/aiven-open/karapace:latest"
    kafka_rest_bridge_host_port_base: int = 9500

    kafka_rest_bridge_host_ports_count: int = 10

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_PIPES_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c,
            "FLOCI_SERVICES_PIPES_KAFKA_REST_BRIDGE_DEFAULT_IMAGE",
            self.kafka_rest_bridge_default_image,
        )
        _env(
            c,
            "FLOCI_SERVICES_PIPES_KAFKA_REST_BRIDGE_HOST_PORT_BASE",
            self.kafka_rest_bridge_host_port_base,
        )
        _env(
            c,
            "FLOCI_SERVICES_PIPES_KAFKA_REST_BRIDGE_HOST_PORT_MAX",
            self.kafka_rest_bridge_host_port_base + self.kafka_rest_bridge_host_ports_count - 1,
        )


@dataclass
class RdsConfig:
    enabled: bool = True
    proxy_base_port: int = 7001
    proxy_port_count: int = 99
    default_postgres_image: str = "postgres:16-alpine"
    default_mysql_image: str = "mysql:8.0"
    default_mariadb_image: str = "mariadb:11"
    endpoint_host: str | None = None
    """Hostname Floci advertises in RDS endpoints. ``None`` means the Docker host, so clients on
    the host can connect (Floci then advertises the published proxy port)."""

    mock: bool = False
    docker_network: str | None = None
    default_sql_server_image: str = "mcr.microsoft.com/mssql/server:2022-latest"
    iam_token_endpoint_binding: bool = True
    proxy_handshake_timeout_millis: int = 10000
    proxy_backend_connect_timeout_millis: int = 5000
    proxy_max_connections: int = 100
    aurora_auto_pause_enabled: bool = True
    aurora_resume_delay_millis: int = 0
    export_staging_bucket: str = "floci-rds-export-staging"
    proxy_ports_count: int | None = None
    advertise_requested_port: bool = False
    endpoints_in_vpc: bool = False

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_RDS_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_RDS_MOCK", self.mock)
        _env(c, "FLOCI_SERVICES_RDS_PROXY_BASE_PORT", self.proxy_base_port)
        _env(c, "FLOCI_SERVICES_RDS_DEFAULT_POSTGRES_IMAGE", self.default_postgres_image)
        _env(c, "FLOCI_SERVICES_RDS_DEFAULT_MYSQL_IMAGE", self.default_mysql_image)
        _env(c, "FLOCI_SERVICES_RDS_DEFAULT_MARIADB_IMAGE", self.default_mariadb_image)
        if self.docker_network is not None:
            _env(c, "FLOCI_SERVICES_RDS_DOCKER_NETWORK", self.docker_network)
        _env(c, "FLOCI_SERVICES_RDS_DEFAULT_SQL_SERVER_IMAGE", self.default_sql_server_image)
        _env(c, "FLOCI_SERVICES_RDS_IAM_TOKEN_ENDPOINT_BINDING", self.iam_token_endpoint_binding)
        _env(
            c,
            "FLOCI_SERVICES_RDS_PROXY_HANDSHAKE_TIMEOUT_MILLIS",
            self.proxy_handshake_timeout_millis,
        )
        _env(
            c,
            "FLOCI_SERVICES_RDS_PROXY_BACKEND_CONNECT_TIMEOUT_MILLIS",
            self.proxy_backend_connect_timeout_millis,
        )
        _env(c, "FLOCI_SERVICES_RDS_PROXY_MAX_CONNECTIONS", self.proxy_max_connections)
        _env(c, "FLOCI_SERVICES_RDS_AURORA_AUTO_PAUSE_ENABLED", self.aurora_auto_pause_enabled)
        _env(c, "FLOCI_SERVICES_RDS_AURORA_RESUME_DELAY_MILLIS", self.aurora_resume_delay_millis)
        _env(c, "FLOCI_SERVICES_RDS_EXPORT_STAGING_BUCKET", self.export_staging_bucket)
        _env(c, "FLOCI_SERVICES_RDS_ADVERTISE_REQUESTED_PORT", self.advertise_requested_port)
        _env(c, "FLOCI_SERVICES_RDS_ENDPOINTS_IN_VPC", self.endpoints_in_vpc)
        _env(
            c,
            "FLOCI_SERVICES_RDS_PROXY_MAX_PORT",
            self.proxy_base_port
            + (
                self.proxy_ports_count
                if self.proxy_ports_count is not None
                else self.proxy_port_count
            )
            - 1,
        )
        key = "FLOCI_SERVICES_RDS_ENDPOINT_HOST"
        written = getattr(c, "_rds_config_endpoint_host", None)
        if self.endpoint_host:
            _env(c, key, self.endpoint_host)
            setattr(c, "_rds_config_endpoint_host", self.endpoint_host)  # noqa: B010
        elif written is not None and c.env.get(key) == written:
            c.env.pop(key)
            setattr(c, "_rds_config_endpoint_host", None)  # noqa: B010

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if not self.enabled:
            return
        base = int(c.env.get("FLOCI_SERVICES_RDS_PROXY_BASE_PORT", str(self.proxy_base_port)))
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_RDS_PROXY_MAX_PORT",
                str(
                    base
                    + (
                        self.proxy_ports_count
                        if self.proxy_ports_count is not None
                        else self.proxy_port_count
                    )
                    - 1
                ),
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class ResourceGroupsTaggingConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_TAGGING_ENABLED", self.enabled)


@dataclass
class S3Config:
    enabled: bool = True
    default_presign_expiry_seconds: int = 3600

    enforce_auth: bool = False
    global_bucket_namespace: bool = False
    lifecycle_sweep_enabled: bool = True
    lifecycle_sweep_interval_seconds: int = 60
    restore_completion_delay_seconds: int = 0
    region_redirect: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_S3_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c,
            "FLOCI_SERVICES_S3_DEFAULT_PRESIGN_EXPIRY_SECONDS",
            self.default_presign_expiry_seconds,
        )
        _env(c, "FLOCI_SERVICES_S3_ENFORCE_AUTH", self.enforce_auth)
        _env(c, "FLOCI_SERVICES_S3_GLOBAL_BUCKET_NAMESPACE", self.global_bucket_namespace)
        _env(c, "FLOCI_SERVICES_S3_LIFECYCLE_SWEEP_ENABLED", self.lifecycle_sweep_enabled)
        _env(
            c,
            "FLOCI_SERVICES_S3_LIFECYCLE_SWEEP_INTERVAL_SECONDS",
            self.lifecycle_sweep_interval_seconds,
        )
        _env(
            c,
            "FLOCI_SERVICES_S3_RESTORE_COMPLETION_DELAY_SECONDS",
            self.restore_completion_delay_seconds,
        )
        _env(c, "FLOCI_SERVICES_S3_REGION_REDIRECT", self.region_redirect)


@dataclass
class SchedulerConfig:
    enabled: bool = True

    invocation_enabled: bool = True
    tick_interval_seconds: int = 10

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SCHEDULER_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_SCHEDULER_INVOCATION_ENABLED", self.invocation_enabled)
        _env(c, "FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS", self.tick_interval_seconds)


@dataclass
class SecretsManagerConfig:
    enabled: bool = True
    default_recovery_window_days: int = 30
    scheduled_rotation_enabled: bool = True
    rotation_tick_seconds: int = 60

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SECRETSMANAGER_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c,
            "FLOCI_SERVICES_SECRETSMANAGER_DEFAULT_RECOVERY_WINDOW_DAYS",
            self.default_recovery_window_days,
        )
        _env(
            c,
            "FLOCI_SERVICES_SECRETSMANAGER_SCHEDULED_ROTATION_ENABLED",
            self.scheduled_rotation_enabled,
        )
        _env(c, "FLOCI_SERVICES_SECRETSMANAGER_ROTATION_TICK_SECONDS", self.rotation_tick_seconds)


@dataclass
class SesConfig:
    enabled: bool = True

    smtp_host: str | None = None
    smtp_port: int = 25
    smtp_user: str | None = None
    smtp_pass: str | None = None
    smtp_starttls: str = "DISABLED"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SES_ENABLED", self.enabled)
        if not self.enabled:
            return
        if self.smtp_host is not None:
            _env(c, "FLOCI_SERVICES_SES_SMTP_HOST", self.smtp_host)
        _env(c, "FLOCI_SERVICES_SES_SMTP_PORT", self.smtp_port)
        if self.smtp_user is not None:
            _env(c, "FLOCI_SERVICES_SES_SMTP_USER", self.smtp_user)
        if self.smtp_pass is not None:
            _env(c, "FLOCI_SERVICES_SES_SMTP_PASS", self.smtp_pass)
        _env(c, "FLOCI_SERVICES_SES_SMTP_STARTTLS", self.smtp_starttls)


@dataclass
class SesV2Config:
    """SESv2 shares SES configuration; the last applied SES/SESv2 switch takes effect."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SES_ENABLED", self.enabled)


@dataclass
class SnsConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SNS_ENABLED", self.enabled)


@dataclass
class SqsConfig:
    enabled: bool = True
    default_visibility_timeout: int = 30
    max_message_size: int = 1048576

    clear_fifo_deduplication_cache_on_purge: bool = True
    receipt_handle_secret: str = "local-emulator-secret"
    cloudwatch_metrics_enabled: bool = True
    endpoint_strategy: SqsEndpointStrategy = SqsEndpointStrategy.FLOCI

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SQS_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_SQS_DEFAULT_VISIBILITY_TIMEOUT", self.default_visibility_timeout)
        _env(c, "FLOCI_SERVICES_SQS_MAX_MESSAGE_SIZE", self.max_message_size)
        _env(
            c,
            "FLOCI_SERVICES_SQS_CLEAR_FIFO_DEDUPLICATION_CACHE_ON_PURGE",
            self.clear_fifo_deduplication_cache_on_purge,
        )
        _env(c, "FLOCI_SERVICES_SQS_RECEIPT_HANDLE_SECRET", self.receipt_handle_secret)
        _env(c, "FLOCI_SERVICES_SQS_CLOUDWATCH_METRICS_ENABLED", self.cloudwatch_metrics_enabled)
        _env(c, "FLOCI_SERVICES_SQS_ENDPOINT_STRATEGY", self.endpoint_strategy)


@dataclass
class SsmConfig:
    enabled: bool = True
    max_parameter_history: int = 5

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SSM_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_SSM_MAX_PARAMETER_HISTORY", self.max_parameter_history)


@dataclass
class StepFunctionsConfig:
    enabled: bool = True

    allow_plaintext_http: bool = True
    mock_config_file: str | None = None
    max_wait_seconds: int = 30
    mock_config: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_STEPFUNCTIONS_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_STEPFUNCTIONS_ALLOW_PLAINTEXT_HTTP", self.allow_plaintext_http)
        if self.mock_config_file is not None or self.mock_config is not None:
            _env(
                c,
                "FLOCI_SERVICES_STEPFUNCTIONS_MOCK_CONFIG_FILE",
                self.mock_config_file
                if self.mock_config_file is not None
                else "/tmp/floci-stepfunctions-mock-config.json",
            )
        _env(c, "FLOCI_SERVICES_STEPFUNCTIONS_MAX_WAIT_SECONDS", self.max_wait_seconds)

    def container_files(self) -> tuple[ConfigFile, ...]:
        if not self.enabled or self.mock_config is None:
            return ()
        return (
            ConfigFile(
                "FLOCI_SERVICES_STEPFUNCTIONS_MOCK_CONFIG_FILE",
                self.mock_config_file
                if self.mock_config_file is not None
                else "/tmp/floci-stepfunctions-mock-config.json",
                self.mock_config,
            ),
        )


@dataclass
class BackupConfig:
    enabled: bool = True
    job_completion_delay_seconds: int = 3

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BACKUP_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(
            c,
            "FLOCI_SERVICES_BACKUP_JOB_COMPLETION_DELAY_SECONDS",
            self.job_completion_delay_seconds,
        )


@dataclass
class Route53Config:
    enabled: bool = True
    default_nameserver_1: str = "ns-1.awsdns-01.org"
    default_nameserver_2: str = "ns-2.awsdns-02.net"
    default_nameserver_3: str = "ns-3.awsdns-03.com"
    default_nameserver_4: str = "ns-4.awsdns-04.co.uk"

    vpc_association_control_plane_delay_ms: int = 0

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ROUTE53_ENABLED", self.enabled)
        if not self.enabled:
            return
        _env(c, "FLOCI_SERVICES_ROUTE53_DEFAULT_NAMESERVER_1", self.default_nameserver_1)
        _env(c, "FLOCI_SERVICES_ROUTE53_DEFAULT_NAMESERVER_2", self.default_nameserver_2)
        _env(c, "FLOCI_SERVICES_ROUTE53_DEFAULT_NAMESERVER_3", self.default_nameserver_3)
        _env(c, "FLOCI_SERVICES_ROUTE53_DEFAULT_NAMESERVER_4", self.default_nameserver_4)
        _env(
            c,
            "FLOCI_SERVICES_ROUTE53_VPC_ASSOCIATION_CONTROL_PLANE_DELAY_MS",
            self.vpc_association_control_plane_delay_ms,
        )


@dataclass
class TextractConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_TEXTRACT_ENABLED", self.enabled)


@dataclass
class TransferFamilyConfig:
    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_TRANSFER_ENABLED", self.enabled)


@dataclass
class AccessAnalyzerConfig:
    """AccessAnalyzer service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ACCESSANALYZER_ENABLED", self.enabled)


@dataclass
class AccountConfig:
    """Account service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ACCOUNT_ENABLED", self.enabled)


@dataclass
class AppIntegrationsConfig:
    """AppIntegrations service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_APPINTEGRATIONS_ENABLED", self.enabled)


@dataclass
class ApsConfig:
    """Aps service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_APS_ENABLED", self.enabled)


@dataclass
class BcmPricingCalculatorConfig:
    """BcmPricingCalculator service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BCM_PRICING_CALCULATOR_ENABLED", self.enabled)


@dataclass
class BedrockConfig:
    """Bedrock service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BEDROCK_ENABLED", self.enabled)


@dataclass
class BedrockAgentCoreControlConfig:
    """BedrockAgentCoreControl service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BEDROCK_AGENT_CORE_CONTROL_ENABLED", self.enabled)


@dataclass
class BudgetsConfig:
    """Budgets service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BUDGETS_ENABLED", self.enabled)


@dataclass
class CloudHsmV2Config:
    """CloudHsmV2 service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CLOUDHSMV2_ENABLED", self.enabled)


@dataclass
class CodeGuruReviewerConfig:
    """CodeGuruReviewer service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CODEGURUREVIEWER_ENABLED", self.enabled)


@dataclass
class CognitoIdentityConfig:
    """CognitoIdentity service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_COGNITOIDENTITY_ENABLED", self.enabled)


@dataclass
class ComprehendConfig:
    """Comprehend service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_COMPREHEND_ENABLED", self.enabled)


@dataclass
class ConfigServiceConfig:
    """ConfigService service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CONFIGSERVICE_ENABLED", self.enabled)


@dataclass
class ConnectConfig:
    """Connect service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CONNECT_ENABLED", self.enabled)


@dataclass
class ControlCatalogConfig:
    """ControlCatalog service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CONTROLCATALOG_ENABLED", self.enabled)


@dataclass
class DataSyncConfig:
    """DataSync service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_DATASYNC_ENABLED", self.enabled)


@dataclass
class DetectiveConfig:
    """Detective service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_DETECTIVE_ENABLED", self.enabled)


@dataclass
class DlmConfig:
    """Dlm service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_DLM_ENABLED", self.enabled)


@dataclass
class DmsConfig:
    """Dms service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_DMS_ENABLED", self.enabled)


@dataclass
class Ec2InstanceConnectConfig:
    """Ec2InstanceConnect service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EC2INSTANCECONNECT_ENABLED", self.enabled)


@dataclass
class EfsConfig:
    """Efs service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EFS_ENABLED", self.enabled)


@dataclass
class ElasticBeanstalkConfig:
    """ElasticBeanstalk service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ELASTICBEANSTALK_ENABLED", self.enabled)


@dataclass
class EventBridgeV2Config:
    """EventBridgeV2 service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EVENTBRIDGEV2_ENABLED", self.enabled)


@dataclass
class FisConfig:
    """Fis configuration matching the Java reference settings."""

    enabled: bool = True
    inject_api_any_service: bool = False

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_FIS_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_FIS_INJECT_API_ANY_SERVICE", self.inject_api_any_service)


@dataclass
class GlobalAcceleratorConfig:
    """GlobalAccelerator service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_GLOBALACCELERATOR_ENABLED", self.enabled)


@dataclass
class GuardDutyConfig:
    """GuardDuty service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_GUARDDUTY_ENABLED", self.enabled)


@dataclass
class Inspector2Config:
    """Inspector2 service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_INSPECTOR2_ENABLED", self.enabled)


@dataclass
class IotDataConfig:
    """IotData service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_IOTDATA_ENABLED", self.enabled)


@dataclass
class LakeFormationConfig:
    """LakeFormation service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_LAKEFORMATION_ENABLED", self.enabled)


@dataclass
class LightsailConfig:
    """Lightsail service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_LIGHTSAIL_ENABLED", self.enabled)


@dataclass
class Macie2Config:
    """Macie2 service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_MACIE2_ENABLED", self.enabled)


@dataclass
class MarketplaceConfig:
    """Marketplace service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_MARKETPLACE_ENABLED", self.enabled)


@dataclass
class NetworkFirewallConfig:
    """NetworkFirewall service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_NETWORKFIREWALL_ENABLED", self.enabled)


@dataclass
class OamConfig:
    """Oam service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_OAM_ENABLED", self.enabled)


@dataclass
class PaymentCryptographyConfig:
    """PaymentCryptography service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_PAYMENTCRYPTOGRAPHY_ENABLED", self.enabled)


@dataclass
class RamConfig:
    """Ram service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_RAM_ENABLED", self.enabled)


@dataclass
class RekognitionConfig:
    """Rekognition service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_REKOGNITION_ENABLED", self.enabled)


@dataclass
class ResourceExplorer2Config:
    """ResourceExplorer2 service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_RESOURCEEXPLORER2_ENABLED", self.enabled)


@dataclass
class ResourceGroupsConfig:
    """ResourceGroups service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_RESOURCE_GROUPS_ENABLED", self.enabled)


@dataclass
class Route53ResolverConfig:
    """Route53Resolver service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ROUTE53RESOLVER_ENABLED", self.enabled)


@dataclass
class RumConfig:
    """Rum service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_RUM_ENABLED", self.enabled)


@dataclass
class S3TablesConfig:
    """S3Tables service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_S3TABLES_ENABLED", self.enabled)


@dataclass
class S3VectorsConfig:
    """S3Vectors service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_S3VECTORS_ENABLED", self.enabled)


@dataclass
class SecurityHubConfig:
    """SecurityHub service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SECURITYHUB_ENABLED", self.enabled)


@dataclass
class ServiceCatalogConfig:
    """ServiceCatalog service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SERVICECATALOG_ENABLED", self.enabled)


@dataclass
class SsoAdminConfig:
    """SsoAdmin service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SSOADMIN_ENABLED", self.enabled)


@dataclass
class TranscribeConfig:
    """Transcribe service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_TRANSCRIBE_ENABLED", self.enabled)


@dataclass
class TranslateConfig:
    """Translate service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_TRANSLATE_ENABLED", self.enabled)


@dataclass
class WafV2Config:
    """WafV2 service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_WAFV2_ENABLED", self.enabled)


@dataclass
class XrayConfig:
    """Xray service enablement."""

    enabled: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_XRAY_ENABLED", self.enabled)


@dataclass
class AmazonMqConfig:
    """AmazonMq configuration matching the Java reference settings."""

    enabled: bool = True
    mock: bool = False
    default_image: str = "rabbitmq:3-management"
    amqp_host_port_base: int = 5672
    amqp_host_ports_count: int = 10
    console_host_port_base: int = 15672
    console_host_ports_count: int = 10

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_AMAZONMQ_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_AMAZONMQ_MOCK", self.mock)
            _env(c, "FLOCI_SERVICES_AMAZONMQ_DEFAULT_IMAGE", self.default_image)
            _env(c, "FLOCI_SERVICES_AMAZONMQ_AMQP_HOST_PORT_BASE", self.amqp_host_port_base)
            _env(
                c,
                "FLOCI_SERVICES_AMAZONMQ_AMQP_HOST_PORT_MAX",
                self.amqp_host_port_base + self.amqp_host_ports_count - 1,
            )
            _env(c, "FLOCI_SERVICES_AMAZONMQ_CONSOLE_HOST_PORT_BASE", self.console_host_port_base)
            _env(
                c,
                "FLOCI_SERVICES_AMAZONMQ_CONSOLE_HOST_PORT_MAX",
                self.console_host_port_base + self.console_host_ports_count - 1,
            )


@dataclass
class ApplicationAutoScalingConfig:
    """ApplicationAutoScaling configuration matching the Java reference settings."""

    enabled: bool = True
    scheduled_action_interval_seconds: int = 1

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_APPLICATIONAUTOSCALING_ENABLED", self.enabled)
        if self.enabled:
            _env(
                c,
                "FLOCI_SERVICES_APPLICATIONAUTOSCALING_SCHEDULED_ACTION_INTERVAL_SECONDS",
                self.scheduled_action_interval_seconds,
            )


@dataclass
class AppSyncConfig:
    """AppSync configuration matching the Java reference settings."""

    enabled: bool = True
    schema_worker_threads: int = 4
    schema_worker_shutdown_timeout_seconds: int = 30
    vtl_max_loops: int = 10000
    vtl_max_output_chars: int = 1048576
    vtl_timeout_millis: int = 5000
    graphql_url: str | None = None
    graphql_image: str = "floci/floci-sidecar-graphql:0.2.0"
    js_runtime_enabled: bool = True
    js_runtime_url: str | None = None
    js_runtime_image: str = "node:22-alpine"
    js_runtime_container_name: str = "appsync-js-runtime"
    js_runtime_port: int = 0
    js_runtime_start_timeout_seconds: int = 60
    js_runtime_evaluation_timeout_seconds: int = 30
    js_runtime_enforce_appsync_subset: bool = True
    js_runtime_keep_running_on_shutdown: bool = False
    js_runtime_docker_network: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_APPSYNC_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_APPSYNC_SCHEMA_WORKER_THREADS", self.schema_worker_threads)
            _env(
                c,
                "FLOCI_SERVICES_APPSYNC_SCHEMA_WORKER_SHUTDOWN_TIMEOUT_SECONDS",
                self.schema_worker_shutdown_timeout_seconds,
            )
            _env(c, "FLOCI_SERVICES_APPSYNC_VTL_MAX_LOOPS", self.vtl_max_loops)
            _env(c, "FLOCI_SERVICES_APPSYNC_VTL_MAX_OUTPUT_CHARS", self.vtl_max_output_chars)
            _env(c, "FLOCI_SERVICES_APPSYNC_VTL_TIMEOUT_MILLIS", self.vtl_timeout_millis)
            if self.graphql_url is not None:
                _env(c, "FLOCI_SERVICES_APPSYNC_GRAPHQL_URL", self.graphql_url)
            _env(c, "FLOCI_SERVICES_APPSYNC_GRAPHQL_IMAGE", self.graphql_image)
            _env(c, "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_ENABLED", self.js_runtime_enabled)
            if self.js_runtime_url is not None:
                _env(c, "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_URL", self.js_runtime_url)
            _env(c, "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_IMAGE", self.js_runtime_image)
            _env(
                c,
                "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_CONTAINER_NAME",
                self.js_runtime_container_name,
            )
            _env(c, "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_PORT", self.js_runtime_port)
            _env(
                c,
                "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_START_TIMEOUT_SECONDS",
                self.js_runtime_start_timeout_seconds,
            )
            _env(
                c,
                "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_EVALUATION_TIMEOUT_SECONDS",
                self.js_runtime_evaluation_timeout_seconds,
            )
            _env(
                c,
                "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_ENFORCE_APPSYNC_SUBSET",
                self.js_runtime_enforce_appsync_subset,
            )
            _env(
                c,
                "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_KEEP_RUNNING_ON_SHUTDOWN",
                self.js_runtime_keep_running_on_shutdown,
            )
            if self.js_runtime_docker_network is not None:
                _env(
                    c,
                    "FLOCI_SERVICES_APPSYNC_JS_RUNTIME_DOCKER_NETWORK",
                    self.js_runtime_docker_network,
                )


@dataclass
class BatchConfig:
    """Batch configuration matching the Java reference settings."""

    enabled: bool = True
    runner_mode: str = "immediate"
    docker_network: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BATCH_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_BATCH_RUNNER_MODE", self.runner_mode)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_BATCH_DOCKER_NETWORK", self.docker_network)


@dataclass
class BcmDataExportsConfig:
    """BcmDataExports configuration matching the Java reference settings."""

    enabled: bool = True
    emit_mode: str = "synchronous"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BCM_DATA_EXPORTS_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_BCM_DATA_EXPORTS_EMIT_MODE", self.emit_mode)


@dataclass
class BedrockAgentCoreConfig:
    """BedrockAgentCore configuration matching the Java reference settings."""

    enabled: bool = True
    invoke_response: str = '{"output":"yes"}'
    validate_runtime_exists: bool = False
    harness_echo_prefix: str = "You said: "
    harness_empty_reply: str = "No user message was supplied."

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_BEDROCK_AGENT_CORE_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_BEDROCK_AGENT_CORE_INVOKE_RESPONSE", self.invoke_response)
            _env(
                c,
                "FLOCI_SERVICES_BEDROCK_AGENT_CORE_VALIDATE_RUNTIME_EXISTS",
                self.validate_runtime_exists,
            )
            _env(
                c, "FLOCI_SERVICES_BEDROCK_AGENT_CORE_HARNESS_ECHO_PREFIX", self.harness_echo_prefix
            )
            _env(
                c, "FLOCI_SERVICES_BEDROCK_AGENT_CORE_HARNESS_EMPTY_REPLY", self.harness_empty_reply
            )


@dataclass
class CostExplorerConfig:
    """CostExplorer configuration matching the Java reference settings."""

    enabled: bool = True
    credit_usd_monthly: float = 0.0

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CE_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_CE_CREDIT_USD_MONTHLY", self.credit_usd_monthly)


@dataclass
class CloudControlConfig:
    """CloudControl configuration matching the Java reference settings."""

    enabled: bool = True
    create_worker_threads: int = 4
    create_queue_capacity: int = 64

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CLOUDCONTROL_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_CLOUDCONTROL_CREATE_WORKER_THREADS", self.create_worker_threads)
            _env(c, "FLOCI_SERVICES_CLOUDCONTROL_CREATE_QUEUE_CAPACITY", self.create_queue_capacity)


@dataclass
class CloudFrontConfig:
    """CloudFront configuration matching the Java reference settings."""

    enabled: bool = True
    domain_suffix: str | None = None
    allowed_private_origin_hosts: tuple[str, ...] | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CLOUDFRONT_ENABLED", self.enabled)
        if self.enabled:
            if self.domain_suffix is not None:
                _env(c, "FLOCI_SERVICES_CLOUDFRONT_DOMAIN_SUFFIX", self.domain_suffix)
            if self.allowed_private_origin_hosts is not None:
                _env(
                    c,
                    "FLOCI_SERVICES_CLOUDFRONT_ALLOWED_PRIVATE_ORIGIN_HOSTS",
                    ",".join(self.allowed_private_origin_hosts),
                )


@dataclass
class CloudMapConfig:
    """CloudMap configuration matching the Java reference settings."""

    enabled: bool = True
    operation_completion_delay_seconds: int = 0

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CLOUDMAP_ENABLED", self.enabled)
        if self.enabled:
            _env(
                c,
                "FLOCI_SERVICES_CLOUDMAP_OPERATION_COMPLETION_DELAY_SECONDS",
                self.operation_completion_delay_seconds,
            )


@dataclass
class CloudTrailConfig:
    """CloudTrail configuration matching the Java reference settings."""

    enabled: bool = True
    flush_interval_seconds: int = 60

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CLOUDTRAIL_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_CLOUDTRAIL_FLUSH_INTERVAL_SECONDS", self.flush_interval_seconds)


@dataclass
class CodeArtifactConfig:
    """CodeArtifact configuration matching the Java reference settings."""

    enabled: bool = True
    maven_url: str | None = None
    maven_token: str | None = None
    maven_image: str = "dzikoysk/reposilite:3.6.3"
    npm_image: str = "verdaccio/verdaccio:6.10.4"
    pypi_image: str = "pypiserver/pypiserver:v2.4.2"
    nuget_image: str = "bagetter/bagetter:1.6.5"
    cargo_image: str = "ghcr.io/kellnr/kellnr:5.14.1"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CODEARTIFACT_ENABLED", self.enabled)
        if self.enabled:
            if self.maven_url is not None:
                _env(c, "FLOCI_SERVICES_CODEARTIFACT_MAVEN_URL", self.maven_url)
            if self.maven_token is not None:
                _env(c, "FLOCI_SERVICES_CODEARTIFACT_MAVEN_TOKEN", self.maven_token)
            _env(c, "FLOCI_SERVICES_CODEARTIFACT_MAVEN_IMAGE", self.maven_image)
            _env(c, "FLOCI_SERVICES_CODEARTIFACT_NPM_IMAGE", self.npm_image)
            _env(c, "FLOCI_SERVICES_CODEARTIFACT_PYPI_IMAGE", self.pypi_image)
            _env(c, "FLOCI_SERVICES_CODEARTIFACT_NUGET_IMAGE", self.nuget_image)
            _env(c, "FLOCI_SERVICES_CODEARTIFACT_CARGO_IMAGE", self.cargo_image)


@dataclass
class CodePipelineConfig:
    """CodePipeline configuration matching the Java reference settings."""

    enabled: bool = True
    source_poll_interval_ms: int = 500
    worker_poll_interval_ms: int = 100

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CODEPIPELINE_ENABLED", self.enabled)
        if self.enabled:
            _env(
                c,
                "FLOCI_SERVICES_CODEPIPELINE_SOURCE_POLL_INTERVAL_MS",
                self.source_poll_interval_ms,
            )
            _env(
                c,
                "FLOCI_SERVICES_CODEPIPELINE_WORKER_POLL_INTERVAL_MS",
                self.worker_poll_interval_ms,
            )


@dataclass
class ControlTowerConfig:
    """ControlTower configuration matching the Java reference settings."""

    enabled: bool = True
    seed_landing_zone: bool = False

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CONTROLTOWER_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_CONTROLTOWER_SEED_LANDING_ZONE", self.seed_landing_zone)


@dataclass
class CurConfig:
    """Cur configuration matching the Java reference settings."""

    enabled: bool = True
    emit_mode: str = "synchronous"
    staging_bucket: str = "floci-cur-staging"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_CUR_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_CUR_EMIT_MODE", self.emit_mode)
            _env(c, "FLOCI_SERVICES_CUR_STAGING_BUCKET", self.staging_bucket)


@dataclass
class DocumentDbConfig:
    """DocumentDb configuration matching the Java reference settings."""

    enabled: bool = True
    mock: bool = False
    default_image: str = "mongo:7.0"
    docker_network: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_DOCDB_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_DOCDB_MOCK", self.mock)
            _env(c, "FLOCI_SERVICES_DOCDB_DEFAULT_IMAGE", self.default_image)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_DOCDB_DOCKER_NETWORK", self.docker_network)


@dataclass
class DsqlConfig:
    """Dsql configuration matching the Java reference settings."""

    enabled: bool = True
    mock: bool = False
    port: int = 5432
    endpoint_suffix: str = "localhost.floci.io"
    image: str = "postgres:16-alpine"
    docker_network: str | None = None
    backend: DsqlBackend = DsqlBackend.DOCKER
    """``docker`` runs a PostgreSQL container per cluster; ``external`` uses the server set by
    ``external_host`` and the other ``external_*`` fields. Only ``docker`` needs the Docker
    socket."""
    external_host: str | None = None
    external_port: int = 5432
    external_database: str = "postgres"
    """Maintenance database Floci connects to in order to create and drop cluster databases."""
    external_username: str = "postgres"
    """Role Floci connects as; it must be a superuser."""
    external_password: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_DSQL_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_DSQL_MOCK", self.mock)
            _env(c, "FLOCI_SERVICES_DSQL_PORT", self.port)
            _env(c, "FLOCI_SERVICES_DSQL_ENDPOINT_SUFFIX", self.endpoint_suffix)
            _env(c, "FLOCI_SERVICES_DSQL_IMAGE", self.image)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_DSQL_DOCKER_NETWORK", self.docker_network)
            _env(c, "FLOCI_SERVICES_DSQL_BACKEND", self.backend)
            if self.external_host is not None:
                _env(c, "FLOCI_SERVICES_DSQL_EXTERNAL_HOST", self.external_host)
            _env(c, "FLOCI_SERVICES_DSQL_EXTERNAL_PORT", self.external_port)
            _env(c, "FLOCI_SERVICES_DSQL_EXTERNAL_DATABASE", self.external_database)
            _env(c, "FLOCI_SERVICES_DSQL_EXTERNAL_USERNAME", self.external_username)
            if self.external_password is not None:
                _env(c, "FLOCI_SERVICES_DSQL_EXTERNAL_PASSWORD", self.external_password)

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        enabled = c.env.get("FLOCI_SERVICES_DSQL_ENABLED", str(self.enabled)).lower() == "true"
        mocked = c.env.get("FLOCI_SERVICES_DSQL_MOCK", str(self.mock)).lower() == "true"
        port = int(c.env.get("FLOCI_SERVICES_DSQL_PORT", str(self.port)))
        if enabled and not mocked and port > 0:
            c.with_exposed_ports(port)


@dataclass
class ElbConfig:
    """Elb configuration matching the Java reference settings."""

    enabled: bool = True
    mock: bool = False

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ELB_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_ELB_MOCK", self.mock)


@dataclass
class EmrConfig:
    """Emr configuration matching the Java reference settings."""

    enabled: bool = True
    default_release_label: str = "emr-7.5.0"
    cluster_startup_delay_seconds: int = 0
    step_duration_seconds: int = 0
    cluster_termination_delay_seconds: int = 0
    runner_mode: str = "immediate"
    docker_network: str | None = None
    image_template: str | None = None
    hive_image_template: str | None = None
    yarn_node_memory_mb: int = 4096
    yarn_node_vcores: int = 4
    yarn_max_worker_nodes: int = 4
    reconcile_containers_on_startup: bool = True
    pig_enabled: bool = False
    pig_urls: tuple[str, ...] = (
        "https://dlcdn.apache.org/pig/pig-0.18.0/pig-0.18.0.tar.gz",
        "https://archive.apache.org/dist/pig/pig-0.18.0/pig-0.18.0.tar.gz",
    )
    """Download URLs of Apache Pig's binary distribution, tried in order."""
    pig_sha256: str = "6845adb936a3c3bcc71451765953cae4103e410ba2f6c5a47cc9becade0a434a"
    trino_enabled: bool = False
    trino_image: str = "trinodb/trino:%s"
    """Trino image template; ``%s`` is replaced by the release's Trino version."""
    trino_memory_mb: int = 2048

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EMR_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_EMR_DEFAULT_RELEASE_LABEL", self.default_release_label)
            _env(
                c,
                "FLOCI_SERVICES_EMR_CLUSTER_STARTUP_DELAY_SECONDS",
                self.cluster_startup_delay_seconds,
            )
            _env(c, "FLOCI_SERVICES_EMR_STEP_DURATION_SECONDS", self.step_duration_seconds)
            _env(
                c,
                "FLOCI_SERVICES_EMR_CLUSTER_TERMINATION_DELAY_SECONDS",
                self.cluster_termination_delay_seconds,
            )
            _env(c, "FLOCI_SERVICES_EMR_RUNNER_MODE", self.runner_mode)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_EMR_DOCKER_NETWORK", self.docker_network)
            if self.image_template is not None:
                _env(c, "FLOCI_SERVICES_EMR_IMAGE_TEMPLATE", self.image_template)
            if self.hive_image_template is not None:
                _env(c, "FLOCI_SERVICES_EMR_HIVE_IMAGE_TEMPLATE", self.hive_image_template)
            _env(c, "FLOCI_SERVICES_EMR_YARN_NODE_MEMORY_MB", self.yarn_node_memory_mb)
            _env(c, "FLOCI_SERVICES_EMR_YARN_NODE_VCORES", self.yarn_node_vcores)
            _env(c, "FLOCI_SERVICES_EMR_YARN_MAX_WORKER_NODES", self.yarn_max_worker_nodes)
            _env(
                c,
                "FLOCI_SERVICES_EMR_RECONCILE_CONTAINERS_ON_STARTUP",
                self.reconcile_containers_on_startup,
            )
            _env(c, "FLOCI_SERVICES_EMR_PIG_ENABLED", self.pig_enabled)
            _env(c, "FLOCI_SERVICES_EMR_PIG_URLS", ",".join(self.pig_urls))
            _env(c, "FLOCI_SERVICES_EMR_PIG_SHA256", self.pig_sha256)
            _env(c, "FLOCI_SERVICES_EMR_TRINO_ENABLED", self.trino_enabled)
            _env(c, "FLOCI_SERVICES_EMR_TRINO_IMAGE", self.trino_image)
            _env(c, "FLOCI_SERVICES_EMR_TRINO_MEMORY_MB", self.trino_memory_mb)


@dataclass
class EmrServerlessConfig:
    """EmrServerless configuration matching the Java reference settings."""

    enabled: bool = True
    job_run_duration_seconds: int = 0
    runner_mode: str = "immediate"
    docker_network: str | None = None
    image_template: str | None = None
    hive_image_template: str | None = None
    executor_containers: int = 0
    honour_architectures: bool = False
    reconcile_containers_on_startup: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EMRSERVERLESS_ENABLED", self.enabled)
        if self.enabled:
            _env(
                c,
                "FLOCI_SERVICES_EMRSERVERLESS_JOB_RUN_DURATION_SECONDS",
                self.job_run_duration_seconds,
            )
            _env(c, "FLOCI_SERVICES_EMRSERVERLESS_RUNNER_MODE", self.runner_mode)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_EMRSERVERLESS_DOCKER_NETWORK", self.docker_network)
            if self.image_template is not None:
                _env(c, "FLOCI_SERVICES_EMRSERVERLESS_IMAGE_TEMPLATE", self.image_template)
            if self.hive_image_template is not None:
                _env(
                    c, "FLOCI_SERVICES_EMRSERVERLESS_HIVE_IMAGE_TEMPLATE", self.hive_image_template
                )
            _env(c, "FLOCI_SERVICES_EMRSERVERLESS_EXECUTOR_CONTAINERS", self.executor_containers)
            _env(c, "FLOCI_SERVICES_EMRSERVERLESS_HONOUR_ARCHITECTURES", self.honour_architectures)
            _env(
                c,
                "FLOCI_SERVICES_EMRSERVERLESS_RECONCILE_CONTAINERS_ON_STARTUP",
                self.reconcile_containers_on_startup,
            )


@dataclass
class EmrContainersConfig:
    """EMR on EKS (EMR Containers) configuration matching the Java reference settings."""

    enabled: bool = True
    job_run_duration_seconds: int = 0
    runner_mode: str = "immediate"
    """``immediate`` follows the job run states without running anything; ``docker`` runs each job
    run in a container (and then needs the Docker socket, which the container mounts on its own)."""
    docker_network: str | None = None
    image_template: str | None = None
    gateway_image_template: str | None = None
    reconcile_containers_on_startup: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_EMRCONTAINERS_ENABLED", self.enabled)
        if self.enabled:
            _env(
                c,
                "FLOCI_SERVICES_EMRCONTAINERS_JOB_RUN_DURATION_SECONDS",
                self.job_run_duration_seconds,
            )
            _env(c, "FLOCI_SERVICES_EMRCONTAINERS_RUNNER_MODE", self.runner_mode)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_EMRCONTAINERS_DOCKER_NETWORK", self.docker_network)
            if self.image_template is not None:
                _env(c, "FLOCI_SERVICES_EMRCONTAINERS_IMAGE_TEMPLATE", self.image_template)
            if self.gateway_image_template is not None:
                _env(
                    c,
                    "FLOCI_SERVICES_EMRCONTAINERS_GATEWAY_IMAGE_TEMPLATE",
                    self.gateway_image_template,
                )
            _env(
                c,
                "FLOCI_SERVICES_EMRCONTAINERS_RECONCILE_CONTAINERS_ON_STARTUP",
                self.reconcile_containers_on_startup,
            )


@dataclass
class IdentityStoreConfig:
    """IdentityStore configuration matching the Java reference settings."""

    enabled: bool = True
    scim_bearer_token: str = "floci-scim-token"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_IDENTITYSTORE_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_IDENTITYSTORE_SCIM_BEARER_TOKEN", self.scim_bearer_token)


@dataclass
class IotConfig:
    """Iot configuration matching the Java reference settings."""

    enabled: bool = True
    mqtt_enabled: bool = True
    mqtt_auto_start: bool = False
    mqtt_host: str = "0.0.0.0"
    mqtt_port: int = 1883
    rule_sql_strict: bool = False
    endpoint_address: str | None = None
    mqtt_tls_port: int = 8883

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_IOT_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_IOT_MQTT_ENABLED", self.mqtt_enabled)
            _env(c, "FLOCI_SERVICES_IOT_MQTT_AUTO_START", self.mqtt_auto_start)
            _env(c, "FLOCI_SERVICES_IOT_MQTT_HOST", self.mqtt_host)
            _env(c, "FLOCI_SERVICES_IOT_MQTT_PORT", self.mqtt_port)
            _env(c, "FLOCI_SERVICES_IOT_RULE_SQL_STRICT", self.rule_sql_strict)
            if self.endpoint_address is not None:
                _env(c, "FLOCI_SERVICES_IOT_ENDPOINT_ADDRESS", self.endpoint_address)
            _env(c, "FLOCI_SERVICES_IOT_MQTT_TLS_PORT", self.mqtt_tls_port)

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        enabled = c.env.get("FLOCI_SERVICES_IOT_ENABLED", str(self.enabled)).lower() == "true"
        mqtt = (
            c.env.get("FLOCI_SERVICES_IOT_MQTT_ENABLED", str(self.mqtt_enabled)).lower() == "true"
        )
        if enabled and mqtt:
            c.with_exposed_ports(
                int(c.env.get("FLOCI_SERVICES_IOT_MQTT_PORT", str(self.mqtt_port)))
            )
            if c.env.get("FLOCI_TLS_ENABLED", "false").lower() == "true":
                c.with_exposed_ports(
                    int(c.env.get("FLOCI_SERVICES_IOT_MQTT_TLS_PORT", str(self.mqtt_tls_port)))
                )


@dataclass
class KinesisAnalyticsConfig:
    """KinesisAnalytics configuration matching the Java reference settings."""

    enabled: bool = True
    mock: bool = False
    default_image: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_KINESIS_ANALYTICS_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_KINESIS_ANALYTICS_MOCK", self.mock)
            if self.default_image is not None:
                _env(c, "FLOCI_SERVICES_KINESIS_ANALYTICS_DEFAULT_IMAGE", self.default_image)


@dataclass
class MemoryDbConfig:
    """MemoryDb configuration matching the Java reference settings."""

    enabled: bool = True
    mock: bool = False
    proxy_base_port: int = 6400
    proxy_ports_count: int = 10
    default_image: str = "valkey/valkey:8"
    docker_network: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_MEMORYDB_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_MEMORYDB_MOCK", self.mock)
            _env(c, "FLOCI_SERVICES_MEMORYDB_PROXY_BASE_PORT", self.proxy_base_port)
            _env(
                c,
                "FLOCI_SERVICES_MEMORYDB_PROXY_MAX_PORT",
                self.proxy_base_port + self.proxy_ports_count - 1,
            )
            _env(c, "FLOCI_SERVICES_MEMORYDB_DEFAULT_IMAGE", self.default_image)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_MEMORYDB_DOCKER_NETWORK", self.docker_network)

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if c.env.get("FLOCI_SERVICES_MEMORYDB_ENABLED", str(self.enabled)).lower() != "true":
            return
        base = int(c.env.get("FLOCI_SERVICES_MEMORYDB_PROXY_BASE_PORT", str(self.proxy_base_port)))
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_MEMORYDB_PROXY_MAX_PORT", str(base + self.proxy_ports_count - 1)
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class MwaaConfig:
    """Mwaa configuration matching the Java reference settings."""

    enabled: bool = True
    mock: bool = False
    default_postgres_image: str = "postgres:16-alpine"
    supported_versions: tuple[str, ...] | None = None
    default_version: str = "2.10.5"
    proxy_base_port: int = 8700
    proxy_ports_count: int = 10
    data_path: str = "./data/mwaa"
    docker_network: str | None = None
    dag_sync_interval_seconds: int = 30
    install_requirements: bool = True

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_MWAA_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_MWAA_MOCK", self.mock)
            _env(c, "FLOCI_SERVICES_MWAA_DEFAULT_POSTGRES_IMAGE", self.default_postgres_image)
            _env(c, "FLOCI_SERVICES_MWAA_DEFAULT_VERSION", self.default_version)
            _env(c, "FLOCI_SERVICES_MWAA_PROXY_BASE_PORT", self.proxy_base_port)
            _env(
                c,
                "FLOCI_SERVICES_MWAA_PROXY_MAX_PORT",
                self.proxy_base_port + self.proxy_ports_count - 1,
            )
            _env(c, "FLOCI_SERVICES_MWAA_DATA_PATH", self.data_path)
            _env(c, "FLOCI_SERVICES_MWAA_DAG_SYNC_INTERVAL_SECONDS", self.dag_sync_interval_seconds)
            _env(c, "FLOCI_SERVICES_MWAA_INSTALL_REQUIREMENTS", self.install_requirements)
            if self.supported_versions is not None:
                _env(c, "FLOCI_SERVICES_MWAA_SUPPORTED_VERSIONS", ",".join(self.supported_versions))
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_MWAA_DOCKER_NETWORK", self.docker_network)

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if c.env.get("FLOCI_SERVICES_MWAA_ENABLED", str(self.enabled)).lower() != "true":
            return
        base = int(c.env.get("FLOCI_SERVICES_MWAA_PROXY_BASE_PORT", str(self.proxy_base_port)))
        maximum = int(
            c.env.get("FLOCI_SERVICES_MWAA_PROXY_MAX_PORT", str(base + self.proxy_ports_count - 1))
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class NeptuneConfig:
    """Neptune configuration matching the Java reference settings."""

    enabled: bool = True
    proxy_base_port: int = 8182
    proxy_ports_count: int = 10
    db_type: str = "gremlin"
    default_image: str = "tinkerpop/gremlin-server:3.7.3"
    default_neo4j_image: str = "neo4j:5-community"
    docker_network: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_NEPTUNE_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_NEPTUNE_PROXY_BASE_PORT", self.proxy_base_port)
            _env(
                c,
                "FLOCI_SERVICES_NEPTUNE_PROXY_MAX_PORT",
                self.proxy_base_port + self.proxy_ports_count - 1,
            )
            _env(c, "FLOCI_SERVICES_NEPTUNE_DB_TYPE", self.db_type)
            _env(c, "FLOCI_SERVICES_NEPTUNE_DEFAULT_IMAGE", self.default_image)
            _env(c, "FLOCI_SERVICES_NEPTUNE_DEFAULT_NEO4J_IMAGE", self.default_neo4j_image)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_NEPTUNE_DOCKER_NETWORK", self.docker_network)

    def apply_exposed_ports(self, c: FlociContainer) -> None:
        if c.env.get("FLOCI_SERVICES_NEPTUNE_ENABLED", str(self.enabled)).lower() != "true":
            return
        base = int(c.env.get("FLOCI_SERVICES_NEPTUNE_PROXY_BASE_PORT", str(self.proxy_base_port)))
        maximum = int(
            c.env.get(
                "FLOCI_SERVICES_NEPTUNE_PROXY_MAX_PORT", str(base + self.proxy_ports_count - 1)
            )
        )
        c.with_exposed_ports(*range(base, maximum + 1))


@dataclass
class OrganizationsConfig:
    """Organizations configuration matching the Java reference settings."""

    enabled: bool = True
    scp_enforcement_enabled: bool = False
    management_account_email: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_ORGANIZATIONS_ENABLED", self.enabled)
        if self.enabled:
            _env(
                c,
                "FLOCI_SERVICES_ORGANIZATIONS_SCP_ENFORCEMENT_ENABLED",
                self.scp_enforcement_enabled,
            )
            if self.management_account_email is not None:
                _env(
                    c,
                    "FLOCI_SERVICES_ORGANIZATIONS_MANAGEMENT_ACCOUNT_EMAIL",
                    self.management_account_email,
                )


@dataclass
class PricingConfig:
    """Pricing configuration matching the Java reference settings."""

    enabled: bool = True
    snapshot_path: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_PRICING_ENABLED", self.enabled)
        if self.enabled:
            if self.snapshot_path is not None:
                _env(c, "FLOCI_SERVICES_PRICING_SNAPSHOT_PATH", self.snapshot_path)


@dataclass
class QuickSightConfig:
    """QuickSight configuration matching the Java reference settings."""

    enabled: bool = True
    embed_base_url: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_QUICKSIGHT_ENABLED", self.enabled)
        if self.enabled:
            if self.embed_base_url is not None:
                _env(c, "FLOCI_SERVICES_QUICKSIGHT_EMBED_BASE_URL", self.embed_base_url)


@dataclass
class RdsDataConfig:
    """RdsData configuration matching the Java reference settings."""

    enabled: bool = True
    transaction_ttl_seconds: int = 180
    database_resuming_exception_enabled: bool = False

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_RDS_DATA_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_RDS_DATA_TRANSACTION_TTL_SECONDS", self.transaction_ttl_seconds)
            _env(
                c,
                "FLOCI_SERVICES_RDS_DATA_DATABASE_RESUMING_EXCEPTION_ENABLED",
                self.database_resuming_exception_enabled,
            )


@dataclass
class RedshiftConfig:
    """Redshift configuration matching the Java reference settings."""

    enabled: bool = True
    default_port: int = 5439
    image_version: str = "postgres:15-alpine"
    docker_network: str | None = None
    poll_interval_ms: int = 1000
    default_credential_duration_seconds: int = 900
    proxy_handshake_timeout_millis: int = 10000
    proxy_backend_connect_timeout_millis: int = 5000
    proxy_max_connections: int = 2000
    spectrum_max_rows: int = 1000000
    automated_snapshots_enabled: bool = True
    cloudwatch_metrics_enabled: bool = True
    snapshot_sweep_interval_seconds: int = 60
    snapshot_copy_enabled: bool = True
    snapshot_copy_sweep_interval_seconds: int = 60
    scheduled_actions_enabled: bool = True
    scheduled_action_sweep_interval_seconds: int = 60
    spectrum_lake_formation_enforcement: bool = False

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_REDSHIFT_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_REDSHIFT_DEFAULT_PORT", self.default_port)
            _env(c, "FLOCI_SERVICES_REDSHIFT_IMAGE_VERSION", self.image_version)
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_REDSHIFT_DOCKER_NETWORK", self.docker_network)
            _env(c, "FLOCI_SERVICES_REDSHIFT_POLL_INTERVAL_MS", self.poll_interval_ms)
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_DEFAULT_CREDENTIAL_DURATION_SECONDS",
                self.default_credential_duration_seconds,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_PROXY_HANDSHAKE_TIMEOUT_MILLIS",
                self.proxy_handshake_timeout_millis,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_PROXY_BACKEND_CONNECT_TIMEOUT_MILLIS",
                self.proxy_backend_connect_timeout_millis,
            )
            _env(c, "FLOCI_SERVICES_REDSHIFT_PROXY_MAX_CONNECTIONS", self.proxy_max_connections)
            _env(c, "FLOCI_SERVICES_REDSHIFT_SPECTRUM_MAX_ROWS", self.spectrum_max_rows)
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_AUTOMATED_SNAPSHOTS_ENABLED",
                self.automated_snapshots_enabled,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_CLOUDWATCH_METRICS_ENABLED",
                self.cloudwatch_metrics_enabled,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SNAPSHOT_SWEEP_INTERVAL_SECONDS",
                self.snapshot_sweep_interval_seconds,
            )
            _env(c, "FLOCI_SERVICES_REDSHIFT_SNAPSHOT_COPY_ENABLED", self.snapshot_copy_enabled)
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SNAPSHOT_COPY_SWEEP_INTERVAL_SECONDS",
                self.snapshot_copy_sweep_interval_seconds,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SCHEDULED_ACTIONS_ENABLED",
                self.scheduled_actions_enabled,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SCHEDULED_ACTION_SWEEP_INTERVAL_SECONDS",
                self.scheduled_action_sweep_interval_seconds,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SPECTRUM_LAKE_FORMATION_ENFORCEMENT",
                self.spectrum_lake_formation_enforcement,
            )


@dataclass
class RedshiftDataConfig:
    """RedshiftData configuration matching the Java reference settings."""

    enabled: bool = True
    result_ttl_hours: int = 24
    max_concurrent_statements: int = 10
    queue_capacity: int = 100
    shutdown_timeout_seconds: int = 10

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_REDSHIFT_DATA_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_REDSHIFT_DATA_RESULT_TTL_HOURS", self.result_ttl_hours)
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_DATA_MAX_CONCURRENT_STATEMENTS",
                self.max_concurrent_statements,
            )
            _env(c, "FLOCI_SERVICES_REDSHIFT_DATA_QUEUE_CAPACITY", self.queue_capacity)
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_DATA_SHUTDOWN_TIMEOUT_SECONDS",
                self.shutdown_timeout_seconds,
            )


@dataclass
class RedshiftServerlessConfig:
    """RedshiftServerless configuration matching the Java reference settings."""

    enabled: bool = True
    snapshot_expiration_enabled: bool = True
    snapshot_expiration_sweep_interval_seconds: int = 60
    snapshot_copy_enabled: bool = True
    snapshot_copy_sweep_interval_seconds: int = 60
    scheduled_actions_enabled: bool = True
    scheduled_action_sweep_interval_seconds: int = 60

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_REDSHIFT_SERVERLESS_ENABLED", self.enabled)
        if self.enabled:
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SERVERLESS_SNAPSHOT_EXPIRATION_ENABLED",
                self.snapshot_expiration_enabled,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SERVERLESS_SNAPSHOT_EXPIRATION_SWEEP_INTERVAL_SECONDS",
                self.snapshot_expiration_sweep_interval_seconds,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SERVERLESS_SNAPSHOT_COPY_ENABLED",
                self.snapshot_copy_enabled,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SERVERLESS_SNAPSHOT_COPY_SWEEP_INTERVAL_SECONDS",
                self.snapshot_copy_sweep_interval_seconds,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SERVERLESS_SCHEDULED_ACTIONS_ENABLED",
                self.scheduled_actions_enabled,
            )
            _env(
                c,
                "FLOCI_SERVICES_REDSHIFT_SERVERLESS_SCHEDULED_ACTION_SWEEP_INTERVAL_SECONDS",
                self.scheduled_action_sweep_interval_seconds,
            )


@dataclass
class SageMakerConfig:
    """SageMaker configuration matching the Java reference settings."""

    enabled: bool = True
    docker_network: str | None = None
    gpu_enabled: bool = False
    gpu_mode: str = "cdi"
    gpu_devices: tuple[str, ...] | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SAGEMAKER_ENABLED", self.enabled)
        if self.enabled:
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_SAGEMAKER_DOCKER_NETWORK", self.docker_network)
            _env(c, "FLOCI_SERVICES_SAGEMAKER_GPU_ENABLED", self.gpu_enabled)
            _env(c, "FLOCI_SERVICES_SAGEMAKER_GPU_MODE", self.gpu_mode)
            if self.gpu_devices is not None:
                _env(c, "FLOCI_SERVICES_SAGEMAKER_GPU_DEVICES", ",".join(self.gpu_devices))


@dataclass
class ServiceQuotasConfig:
    """ServiceQuotas configuration matching the Java reference settings."""

    enabled: bool = True
    standard_on_demand_vcpus: int = 5

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SERVICEQUOTAS_ENABLED", self.enabled)
        if self.enabled:
            _env(
                c,
                "FLOCI_SERVICES_SERVICEQUOTAS_STANDARD_ON_DEMAND_VCPUS",
                self.standard_on_demand_vcpus,
            )


@dataclass
class SignerConfig:
    """Signer configuration matching the Java reference settings."""

    enabled: bool = True
    mock_signing_jobs: bool = False

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SIGNER_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_SIGNER_MOCK_SIGNING_JOBS", self.mock_signing_jobs)


@dataclass
class SsoOidcConfig:
    """SsoOidc configuration matching the Java reference settings."""

    enabled: bool = True
    local_principal_id: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SSOOIDC_ENABLED", self.enabled)
        if self.enabled:
            if self.local_principal_id is not None:
                _env(c, "FLOCI_SERVICES_SSOOIDC_LOCAL_PRINCIPAL_ID", self.local_principal_id)


@dataclass
class SwfConfig:
    """Swf configuration matching the Java reference settings."""

    enabled: bool = True
    timeout_sweep_enabled: bool = True
    timeout_sweep_interval_seconds: int = 1

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_SWF_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_SWF_TIMEOUT_SWEEP_ENABLED", self.timeout_sweep_enabled)
            _env(
                c,
                "FLOCI_SERVICES_SWF_TIMEOUT_SWEEP_INTERVAL_SECONDS",
                self.timeout_sweep_interval_seconds,
            )


@dataclass
class TimestreamInfluxDbConfig:
    """TimestreamInfluxDb configuration matching the Java reference settings."""

    enabled: bool = True
    mock: bool = False
    default_image: str = "influxdb:2.7"
    host_port_base: int = 8086
    host_ports_count: int = 10
    readiness_timeout_seconds: int = 120
    docker_network: str | None = None

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_TIMESTREAM_INFLUXDB_ENABLED", self.enabled)
        if self.enabled:
            _env(c, "FLOCI_SERVICES_TIMESTREAM_INFLUXDB_MOCK", self.mock)
            _env(c, "FLOCI_SERVICES_TIMESTREAM_INFLUXDB_DEFAULT_IMAGE", self.default_image)
            _env(c, "FLOCI_SERVICES_TIMESTREAM_INFLUXDB_HOST_PORT_BASE", self.host_port_base)
            _env(
                c,
                "FLOCI_SERVICES_TIMESTREAM_INFLUXDB_HOST_PORT_MAX",
                self.host_port_base + self.host_ports_count - 1,
            )
            _env(
                c,
                "FLOCI_SERVICES_TIMESTREAM_INFLUXDB_READINESS_TIMEOUT_SECONDS",
                self.readiness_timeout_seconds,
            )
            if self.docker_network is not None:
                _env(c, "FLOCI_SERVICES_TIMESTREAM_INFLUXDB_DOCKER_NETWORK", self.docker_network)


@dataclass
class VerifiedPermissionsConfig:
    """VerifiedPermissions configuration matching the Java reference settings."""

    enabled: bool = True
    cedar_url: str | None = None
    cedar_image: str = "floci/floci-sidecar-cedar:1.1.0"

    def apply_to(self, c: FlociContainer) -> None:
        _env(c, "FLOCI_SERVICES_VERIFIEDPERMISSIONS_ENABLED", self.enabled)
        if self.enabled:
            if self.cedar_url is not None:
                _env(c, "FLOCI_SERVICES_VERIFIEDPERMISSIONS_CEDAR_URL", self.cedar_url)
            _env(c, "FLOCI_SERVICES_VERIFIEDPERMISSIONS_CEDAR_IMAGE", self.cedar_image)
