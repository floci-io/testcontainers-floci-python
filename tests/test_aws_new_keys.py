"""The AWS settings Java added for Floci AWS 2.6.0, and EMR on EKS (EMR Containers).

Mirrors the Java ``*ConfigTest`` cases: the Java default is emitted (or nothing, where Java emits
nothing by default), each value is emitted when set, and a disabled service emits only
``_ENABLED``. No Docker needed.
"""

from __future__ import annotations

from typing import Any

import pytest

from floci.aws import AWS, FlociContainer
from floci.aws.config import (
    SERVICE_CONFIGS,
    CloudWatchMetricsConfig,
    DsqlBackend,
    DsqlConfig,
    DynamoDbConfig,
    EcrConfig,
    EcsConfig,
    EksConfig,
    ElastiCacheConfig,
    ElbV2AlbZoneRule,
    ElbV2Config,
    EmrConfig,
    EmrContainersConfig,
    FisConfig,
    GlueConfig,
    IamConfig,
    LambdaConfig,
    RdsConfig,
    S3Config,
)

PIG_URLS = (
    "https://dlcdn.apache.org/pig/pig-0.18.0/pig-0.18.0.tar.gz,"
    "https://archive.apache.org/dist/pig/pig-0.18.0/pig-0.18.0.tar.gz"
)

# (config type, Java default env, custom fields, env for the custom fields)
CASES: list[tuple[Any, dict[str, str], dict[str, Any], dict[str, str]]] = [
    (
        CloudWatchMetricsConfig,
        {"FLOCI_SERVICES_CLOUDWATCHMETRICS_MAX_STORED_DATAPOINTS": "100000"},
        {"max_stored_datapoints": 5000},
        {"FLOCI_SERVICES_CLOUDWATCHMETRICS_MAX_STORED_DATAPOINTS": "5000"},
    ),
    (
        DsqlConfig,
        {
            "FLOCI_SERVICES_DSQL_BACKEND": "docker",
            "FLOCI_SERVICES_DSQL_EXTERNAL_PORT": "5432",
            "FLOCI_SERVICES_DSQL_EXTERNAL_DATABASE": "postgres",
            "FLOCI_SERVICES_DSQL_EXTERNAL_USERNAME": "postgres",
        },
        {
            "backend": DsqlBackend.EXTERNAL,
            "external_host": "db.internal",
            "external_port": 6543,
            "external_database": "maintenance",
            "external_username": "admin",
            "external_password": "secret",
        },
        {
            "FLOCI_SERVICES_DSQL_BACKEND": "external",
            "FLOCI_SERVICES_DSQL_EXTERNAL_HOST": "db.internal",
            "FLOCI_SERVICES_DSQL_EXTERNAL_PORT": "6543",
            "FLOCI_SERVICES_DSQL_EXTERNAL_DATABASE": "maintenance",
            "FLOCI_SERVICES_DSQL_EXTERNAL_USERNAME": "admin",
            "FLOCI_SERVICES_DSQL_EXTERNAL_PASSWORD": "secret",
        },
    ),
    (
        DynamoDbConfig,
        {
            "FLOCI_SERVICES_DYNAMODB_STREAM_SHARD_COUNT": "1",
            "FLOCI_SERVICES_DYNAMODB_STREAM_SHARD_ROLLOVER_SECONDS": "0",
            "FLOCI_SERVICES_DYNAMODB_STREAM_ITERATOR_EXPIRY_ENABLED": "false",
            "FLOCI_SERVICES_DYNAMODB_STREAM_RETENTION_ENABLED": "false",
            "FLOCI_SERVICES_DYNAMODB_STREAM_MAX_RECORDS": "1000",
            "FLOCI_SERVICES_DYNAMODB_TRANSACTION_CONFLICTS_ENABLED": "false",
            "FLOCI_SERVICES_DYNAMODB_RANDOMIZE_ATTRIBUTE_ORDER": "true",
        },
        {
            "stream_shard_count": 4,
            "stream_shard_rollover_seconds": 3600,
            "stream_iterator_expiry_enabled": True,
            "stream_retention_enabled": True,
            "stream_max_records": 5000,
            "transaction_conflicts_enabled": True,
            "randomize_attribute_order": False,
        },
        {
            "FLOCI_SERVICES_DYNAMODB_STREAM_SHARD_COUNT": "4",
            "FLOCI_SERVICES_DYNAMODB_STREAM_SHARD_ROLLOVER_SECONDS": "3600",
            "FLOCI_SERVICES_DYNAMODB_STREAM_ITERATOR_EXPIRY_ENABLED": "true",
            "FLOCI_SERVICES_DYNAMODB_STREAM_RETENTION_ENABLED": "true",
            "FLOCI_SERVICES_DYNAMODB_STREAM_MAX_RECORDS": "5000",
            "FLOCI_SERVICES_DYNAMODB_TRANSACTION_CONFLICTS_ENABLED": "true",
            "FLOCI_SERVICES_DYNAMODB_RANDOMIZE_ATTRIBUTE_ORDER": "false",
        },
    ),
    (
        EcrConfig,
        {
            "FLOCI_SERVICES_ECR_LIFECYCLE_SWEEP_ENABLED": "true",
            "FLOCI_SERVICES_ECR_LIFECYCLE_SWEEP_INTERVAL_SECONDS": "60",
        },
        {"lifecycle_sweep_enabled": False, "lifecycle_sweep_interval_seconds": 300},
        {
            "FLOCI_SERVICES_ECR_LIFECYCLE_SWEEP_ENABLED": "false",
            "FLOCI_SERVICES_ECR_LIFECYCLE_SWEEP_INTERVAL_SECONDS": "300",
        },
    ),
    (
        EcsConfig,
        {"FLOCI_SERVICES_ECS_SHARED_TASK_NETWORK": "false"},
        {"shared_task_network": True},
        {"FLOCI_SERVICES_ECS_SHARED_TASK_NETWORK": "true"},
    ),
    (
        EksConfig,
        {
            "FLOCI_SERVICES_EKS_BLOCK_STORAGE_PROVISIONER_IMAGE": (
                "rancher/local-path-provisioner:v0.0.35"
            ),
            "FLOCI_SERVICES_EKS_BLOCK_STORAGE_HELPER_IMAGE": (
                "rancher/mirrored-library-busybox:1.37.0"
            ),
            "FLOCI_SERVICES_EKS_VPC_POD_NETWORK": "false",
            "FLOCI_SERVICES_EKS_VPC_POD_PREFIXES": "2",
        },
        {
            "block_storage_provisioner_image": "registry.internal/local-path-provisioner:v1",
            "block_storage_helper_image": "registry.internal/busybox:1",
            "vpc_pod_network": True,
            "vpc_pod_prefixes": 4,
        },
        {
            "FLOCI_SERVICES_EKS_BLOCK_STORAGE_PROVISIONER_IMAGE": (
                "registry.internal/local-path-provisioner:v1"
            ),
            "FLOCI_SERVICES_EKS_BLOCK_STORAGE_HELPER_IMAGE": "registry.internal/busybox:1",
            "FLOCI_SERVICES_EKS_VPC_POD_NETWORK": "true",
            "FLOCI_SERVICES_EKS_VPC_POD_PREFIXES": "4",
        },
    ),
    (
        ElastiCacheConfig,
        {
            "FLOCI_SERVICES_ELASTICACHE_SHELL_LESS_BACKEND": "false",
            "FLOCI_SERVICES_ELASTICACHE_SHELL_LESS_BACKEND_DBFILENAME": "dump.rdb",
        },
        {"shell_less_backend": True, "shell_less_backend_dbfilename": "cache.rdb"},
        {
            "FLOCI_SERVICES_ELASTICACHE_SHELL_LESS_BACKEND": "true",
            "FLOCI_SERVICES_ELASTICACHE_SHELL_LESS_BACKEND_DBFILENAME": "cache.rdb",
        },
    ),
    (
        ElbV2Config,
        {"FLOCI_SERVICES_ELBV2_ALB_ZONE_RULE": "aws"},
        {"alb_zone_rule": ElbV2AlbZoneRule.ALLOW_SINGLE_ZONE},
        {"FLOCI_SERVICES_ELBV2_ALB_ZONE_RULE": "allow-single-zone"},
    ),
    (
        EmrConfig,
        {
            "FLOCI_SERVICES_EMR_PIG_ENABLED": "false",
            "FLOCI_SERVICES_EMR_PIG_URLS": PIG_URLS,
            "FLOCI_SERVICES_EMR_PIG_SHA256": (
                "6845adb936a3c3bcc71451765953cae4103e410ba2f6c5a47cc9becade0a434a"
            ),
            "FLOCI_SERVICES_EMR_TRINO_ENABLED": "false",
            "FLOCI_SERVICES_EMR_TRINO_IMAGE": "trinodb/trino:%s",
            "FLOCI_SERVICES_EMR_TRINO_MEMORY_MB": "2048",
        },
        {
            "pig_enabled": True,
            "pig_urls": ("https://mirror.internal/pig.tar.gz",),
            "pig_sha256": "abc123",
            "trino_enabled": True,
            "trino_image": "registry.internal/trino:%s",
            "trino_memory_mb": 4096,
        },
        {
            "FLOCI_SERVICES_EMR_PIG_ENABLED": "true",
            "FLOCI_SERVICES_EMR_PIG_URLS": "https://mirror.internal/pig.tar.gz",
            "FLOCI_SERVICES_EMR_PIG_SHA256": "abc123",
            "FLOCI_SERVICES_EMR_TRINO_ENABLED": "true",
            "FLOCI_SERVICES_EMR_TRINO_IMAGE": "registry.internal/trino:%s",
            "FLOCI_SERVICES_EMR_TRINO_MEMORY_MB": "4096",
        },
    ),
    (
        EmrContainersConfig,
        {
            "FLOCI_SERVICES_EMRCONTAINERS_JOB_RUN_DURATION_SECONDS": "0",
            "FLOCI_SERVICES_EMRCONTAINERS_RUNNER_MODE": "immediate",
            "FLOCI_SERVICES_EMRCONTAINERS_RECONCILE_CONTAINERS_ON_STARTUP": "true",
        },
        {
            "job_run_duration_seconds": 5,
            "runner_mode": "docker",
            "docker_network": "my-emr-network",
            "image_template": "registry.internal/emr-on-eks/spark/%s",
            "gateway_image_template": "registry.internal/emr-on-eks/notebook-spark/%s",
            "reconcile_containers_on_startup": False,
        },
        {
            "FLOCI_SERVICES_EMRCONTAINERS_JOB_RUN_DURATION_SECONDS": "5",
            "FLOCI_SERVICES_EMRCONTAINERS_RUNNER_MODE": "docker",
            "FLOCI_SERVICES_EMRCONTAINERS_DOCKER_NETWORK": "my-emr-network",
            "FLOCI_SERVICES_EMRCONTAINERS_IMAGE_TEMPLATE": "registry.internal/emr-on-eks/spark/%s",
            "FLOCI_SERVICES_EMRCONTAINERS_GATEWAY_IMAGE_TEMPLATE": (
                "registry.internal/emr-on-eks/notebook-spark/%s"
            ),
            "FLOCI_SERVICES_EMRCONTAINERS_RECONCILE_CONTAINERS_ON_STARTUP": "false",
        },
    ),
    (
        FisConfig,
        {"FLOCI_SERVICES_FIS_INJECT_API_ANY_SERVICE": "false"},
        {"inject_api_any_service": True},
        {"FLOCI_SERVICES_FIS_INJECT_API_ANY_SERVICE": "true"},
    ),
    (
        GlueConfig,
        {
            "FLOCI_SERVICES_GLUE_RUNNER_MODE": "immediate",
            "FLOCI_SERVICES_GLUE_IMAGE": "public.ecr.aws/glue/aws-glue-libs:5",
        },
        {
            "runner_mode": "docker",
            "image": "registry.internal/glue/aws-glue-libs:5",
            "docker_network": "my-network",
        },
        {
            "FLOCI_SERVICES_GLUE_RUNNER_MODE": "docker",
            "FLOCI_SERVICES_GLUE_IMAGE": "registry.internal/glue/aws-glue-libs:5",
            "FLOCI_SERVICES_GLUE_DOCKER_NETWORK": "my-network",
        },
    ),
    (
        IamConfig,
        {"FLOCI_SERVICES_IAM_SEED_DEPLOYER_ACCESS_KEY_ID": "floci"},
        {
            "seed_deployer_access_key_id": "deployer",
            "partner_permission_boundaries_path": "/opt/floci/boundaries.json",
        },
        {
            "FLOCI_SERVICES_IAM_SEED_DEPLOYER_ACCESS_KEY_ID": "deployer",
            "FLOCI_SERVICES_IAM_PARTNER_PERMISSION_BOUNDARIES_PATH": "/opt/floci/boundaries.json",
        },
    ),
    (
        RdsConfig,
        {
            "FLOCI_SERVICES_RDS_ADVERTISE_REQUESTED_PORT": "false",
            "FLOCI_SERVICES_RDS_ENDPOINTS_IN_VPC": "false",
        },
        {"advertise_requested_port": True, "endpoints_in_vpc": True},
        {
            "FLOCI_SERVICES_RDS_ADVERTISE_REQUESTED_PORT": "true",
            "FLOCI_SERVICES_RDS_ENDPOINTS_IN_VPC": "true",
        },
    ),
    (
        S3Config,
        {"FLOCI_SERVICES_S3_REGION_REDIRECT": "true"},
        {"region_redirect": False},
        {"FLOCI_SERVICES_S3_REGION_REDIRECT": "false"},
    ),
]

# Keys Java leaves out by default (optional settings): never emitted until set.
UNSET_BY_DEFAULT = {
    "FLOCI_SERVICES_DSQL_EXTERNAL_HOST",
    "FLOCI_SERVICES_DSQL_EXTERNAL_PASSWORD",
    "FLOCI_SERVICES_EMRCONTAINERS_DOCKER_NETWORK",
    "FLOCI_SERVICES_EMRCONTAINERS_IMAGE_TEMPLATE",
    "FLOCI_SERVICES_EMRCONTAINERS_GATEWAY_IMAGE_TEMPLATE",
    "FLOCI_SERVICES_GLUE_DOCKER_NETWORK",
    "FLOCI_SERVICES_IAM_PARTNER_PERMISSION_BOUNDARIES_PATH",
}

IDS = [case[0].__name__ for case in CASES]


def _token(defaults: dict[str, str]) -> str:
    return next(iter(defaults)).split("_")[2]


@pytest.mark.parametrize("config_type,defaults,_fields,_custom", CASES, ids=IDS)
def test_java_defaults_are_emitted(
    config_type: Any, defaults: dict[str, str], _fields: dict[str, Any], _custom: dict[str, str]
) -> None:
    container = FlociContainer().with_service_config(config_type())
    for key, value in defaults.items():
        assert container.env[key] == value, key
    prefix = f"FLOCI_SERVICES_{_token(defaults)}_"
    assert not {key for key in UNSET_BY_DEFAULT if key.startswith(prefix)} & set(container.env)


@pytest.mark.parametrize("config_type,_defaults,fields,custom", CASES, ids=IDS)
def test_custom_values_are_emitted_and_dropped_on_disable(
    config_type: Any, _defaults: dict[str, str], fields: dict[str, Any], custom: dict[str, str]
) -> None:
    container = FlociContainer().with_service_config(config_type(**fields))
    for key, value in custom.items():
        assert container.env[key] == value, key
    container.with_service_config(config_type(enabled=False))
    for key in custom:
        assert key not in container.env, key


@pytest.mark.parametrize("config_type,defaults,_fields,_custom", CASES, ids=IDS)
def test_disabled_service_emits_only_enabled(
    config_type: Any, defaults: dict[str, str], _fields: dict[str, Any], _custom: dict[str, str]
) -> None:
    container = FlociContainer()
    prefix = f"FLOCI_SERVICES_{_token(defaults)}_"
    for key in [key for key in container.env if key.startswith(prefix)]:
        container.env.pop(key)
    container.with_service_config(config_type(enabled=False))
    assert {key: v for key, v in container.env.items() if key.startswith(prefix)} == {
        prefix + "ENABLED": "false"
    }


def test_new_fields_append_after_existing_positional_parameters() -> None:
    # Positional construction from before the new fields still lands on the same settings.
    assert DynamoDbConfig(True, 4, 10, "native").backend == "native"
    assert DsqlConfig(True, False, 6000).port == 6000
    assert GlueConfig(True, 3, 4).crawler_run_duration_seconds == 4
    assert FisConfig(False).enabled is False


def test_emr_containers_is_registered() -> None:
    assert EmrContainersConfig in SERVICE_CONFIGS
    container = FlociContainer()
    assert container.with_emr_containers_config(EmrContainersConfig()) is container
    assert container.env["FLOCI_SERVICES_EMRCONTAINERS_ENABLED"] == "true"
    container.disable_all_services()
    assert container.env["FLOCI_SERVICES_EMRCONTAINERS_ENABLED"] == "false"
    assert "FLOCI_SERVICES_EMRCONTAINERS_RUNNER_MODE" not in container.env


def _only(config: Any) -> FlociContainer:
    container = FlociContainer()
    for service in AWS.socket_services:
        container.with_env(f"FLOCI_SERVICES_{service.token}_ENABLED", "false")
    return container.with_service_config(config)


@pytest.mark.parametrize("config_type", [EmrContainersConfig, GlueConfig])
def test_socket_only_in_docker_runner_mode(config_type: Any) -> None:
    assert not _only(config_type()).needs_docker_socket()
    assert _only(config_type(runner_mode="docker")).needs_docker_socket()
    assert not _only(config_type(runner_mode="docker", enabled=False)).needs_docker_socket()


def test_dsql_socket_only_on_the_docker_backend_unmocked() -> None:
    assert _only(DsqlConfig()).needs_docker_socket()
    assert not _only(DsqlConfig(mock=True)).needs_docker_socket()
    assert not _only(DsqlConfig(enabled=False)).needs_docker_socket()
    assert not _only(DsqlConfig(backend=DsqlBackend.EXTERNAL)).needs_docker_socket()


def test_lambda_warm_pool_max_total_defaults_to_the_java_bound() -> None:
    container = FlociContainer().with_service_config(LambdaConfig())
    assert container.env["FLOCI_SERVICES_LAMBDA_WARM_POOL_MAX_TOTAL"] == "128"
    container.with_service_config(LambdaConfig(warm_pool_max_total=0))
    assert container.env["FLOCI_SERVICES_LAMBDA_WARM_POOL_MAX_TOTAL"] == "0"
