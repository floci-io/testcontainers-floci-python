"""Regression coverage for the original AWS configs expanded from Java settings."""

from __future__ import annotations

import importlib
import inspect
import json
from pathlib import Path
from typing import Any

import pytest

from floci.aws import FlociContainer
from floci.aws.config import (
    Ec2Config,
    Ec2MockPublicAddresses,
    EcrConfig,
    EksConfig,
    ElastiCacheConfig,
    LambdaConfig,
    MskConfig,
    OpenSearchConfig,
    PipesConfig,
    RdsConfig,
    Route53Config,
    SqsConfig,
    SqsEndpointStrategy,
)

REFERENCE = json.loads(
    (Path(__file__).parent / "fixtures/aws-existing-properties.json").read_text()
)


@pytest.mark.parametrize(
    "case", REFERENCE["new_properties"], ids=lambda c: f"{c['class']}-{c['property']}"
)
def test_java_property_is_wired_and_disabled_replacement_drops_it(case: dict[str, Any]) -> None:
    config_type = getattr(importlib.import_module("floci.aws.config"), case["class"])
    container = FlociContainer()
    container.with_service_config(config_type(**{case["property"]: case["value"]}))
    assert container.env[case["key"]] == case["expected"]
    container.with_service_config(config_type(enabled=False))
    assert case["key"] not in container.env


@pytest.mark.parametrize("name,fields", REFERENCE["legacy_constructor_fields"].items())
def test_existing_positional_constructor_parameters_keep_their_order(
    name: str, fields: list[str]
) -> None:
    config_type = getattr(importlib.import_module("floci.aws.config"), name)
    assert list(inspect.signature(config_type).parameters)[: len(fields)] == fields


def test_legacy_lambda_arguments_and_plural_port_count_alias() -> None:
    config = LambdaConfig(True, 256, 7, True, True, 13000, 3, True, "workers")
    container = FlociContainer().with_lambda_config(config)
    assert container.env["FLOCI_SERVICES_LAMBDA_DEFAULT_MEMORY_MB"] == "256"
    assert container.env["FLOCI_SERVICES_LAMBDA_RUNTIME_API_MAX_PORT"] == "13002"
    assert {str(port) for port in range(13000, 13003)} <= set(container.ports)
    replacement = LambdaConfig(runtime_api_base_port=14000, runtime_api_ports_count=2)
    container.with_lambda_config(replacement)
    assert container.env["FLOCI_SERVICES_LAMBDA_RUNTIME_API_MAX_PORT"] == "14001"
    assert not ({str(port) for port in range(13000, 13003)} & set(container.ports))


@pytest.mark.parametrize(
    "config,key,expected",
    [
        (
            EcrConfig(registry_base_port=15000, registry_port_count=3),
            "ECR_REGISTRY_MAX_PORT",
            15002,
        ),
        (
            EksConfig(api_server_base_port=16000, api_server_port_count=2),
            "EKS_API_SERVER_MAX_PORT",
            16001,
        ),
        (
            ElastiCacheConfig(proxy_base_port=17000, proxy_port_count=3),
            "ELASTICACHE_PROXY_MAX_PORT",
            17002,
        ),
        (
            OpenSearchConfig(proxy_base_port=18000, proxy_ports_count=2),
            "OPENSEARCH_PROXY_MAX_PORT",
            18001,
        ),
        (RdsConfig(proxy_base_port=19000, proxy_port_count=2), "RDS_PROXY_MAX_PORT", 19001),
        (
            MskConfig(kafka_host_port_base=20000, kafka_host_ports_count=2),
            "MSK_KAFKA_HOST_PORT_MAX",
            20001,
        ),
        (
            PipesConfig(
                kafka_rest_bridge_host_port_base=21000, kafka_rest_bridge_host_ports_count=2
            ),
            "PIPES_KAFKA_REST_BRIDGE_HOST_PORT_MAX",
            21001,
        ),
    ],
)
def test_derived_inclusive_maximum_and_port_replacement(
    config: Any, key: str, expected: int
) -> None:
    container = FlociContainer().with_service_config(config)
    assert container.env["FLOCI_SERVICES_" + key] == str(expected)
    assert (str(expected) in container.ports) is not isinstance(config, PipesConfig)
    container.with_service_config(type(config)(enabled=False))
    assert "FLOCI_SERVICES_" + key not in container.env
    assert str(expected) not in container.ports


def test_enum_exports_and_nested_lambda_settings_are_emitted_and_removed() -> None:
    assert importlib.import_module("floci.config").SqsEndpointStrategy is SqsEndpointStrategy
    assert (
        importlib.import_module("floci.config.services").Ec2MockPublicAddresses
        is Ec2MockPublicAddresses
    )
    container = FlociContainer().with_sqs_config(
        SqsConfig(endpoint_strategy=SqsEndpointStrategy.AWS)
    )
    assert container.env["FLOCI_SERVICES_SQS_ENDPOINT_STRATEGY"] == "aws"
    container.with_lambda_config(
        LambdaConfig(
            hot_reload_allowed_paths=["/src", "/opt/app"],
            reactive_s3_sync_enabled=False,
            reactive_s3_sync_async=True,
            runtime_images={"python3.12": "python:test", "nodejs20.x": "node:test"},
        )
    )
    assert container.env["FLOCI_SERVICES_LAMBDA_HOT_RELOAD_ALLOWED_PATHS"] == "/src,/opt/app"
    assert container.env["FLOCI_SERVICES_LAMBDA_REACTIVE_S3_SYNC_ENABLED"] == "false"
    assert container.env["FLOCI_SERVICES_LAMBDA_REACTIVE_S3_SYNC_ASYNC"] == "true"
    assert container.env["FLOCI_SERVICES_LAMBDA_RUNTIME_IMAGES__PYTHON3_12__"] == "python:test"
    assert container.env["FLOCI_SERVICES_LAMBDA_RUNTIME_IMAGES__NODEJS20_X__"] == "node:test"
    container.with_lambda_config(LambdaConfig())
    assert "FLOCI_SERVICES_LAMBDA_RUNTIME_IMAGES__PYTHON3_12__" not in container.env
    assert "FLOCI_SERVICES_LAMBDA_HOT_RELOAD_ALLOWED_PATHS" not in container.env


def test_ec2_nested_settings_ports_and_independent_autoscaling_switch() -> None:
    container = FlociContainer().with_ec2_config(
        Ec2Config(
            mock=True,
            mock_public_addresses=Ec2MockPublicAddresses.DOCUMENTATION,
            app_port_range_start=25000,
            app_ports_count=2,
            imds_port=25003,
            image_catalog_file="/etc/ec2/images.json",
            container_ips_routable=False,
        )
    )
    assert container.env["FLOCI_SERVICES_EC2_MOCK_PUBLIC_ADDRESSES"] == "documentation"
    assert container.env["FLOCI_SERVICES_EC2_APP_PORT_RANGE_END"] == "25001"
    assert container.env["FLOCI_SERVICES_EC2_CONTAINER_IPS_ROUTABLE"] == "false"
    assert container.env["FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH"] == "/etc/ec2/images.json"
    assert {"25000", "25001", "25003"} <= set(container.ports)
    container.with_ec2_config(Ec2Config(enabled=False, auto_scaling_enabled=True))
    assert container.env["FLOCI_SERVICES_EC2_ENABLED"] == "false"
    assert container.env["FLOCI_SERVICES_AUTOSCALING_ENABLED"] == "true"
    assert "FLOCI_SERVICES_EC2_APP_PORT_RANGE_END" not in container.env
    assert not ({"25000", "25001", "25003"} & set(container.ports))


def test_route53_legacy_nameserver_arguments_remain_authoritative() -> None:
    config = Route53Config(True, "one", "two", "three", "four")
    container = FlociContainer().with_route53_config(config)
    for index, value in enumerate(["one", "two", "three", "four"], start=1):
        assert container.env[f"FLOCI_SERVICES_ROUTE53_DEFAULT_NAMESERVER_{index}"] == value


def test_sqs_default_accepts_current_emulator_message_limit() -> None:
    container = FlociContainer().with_sqs_config(SqsConfig())
    assert container.env["FLOCI_SERVICES_SQS_MAX_MESSAGE_SIZE"] == "1048576"
