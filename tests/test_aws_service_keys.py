"""Accepted AWS service settings, including their real routing effect."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from floci.aws import FlociContainer
from floci.aws.config import (
    CloudWatchLogsConfig,
    CloudWatchMetricsConfig,
    ResourceGroupsTaggingConfig,
    SecretsManagerConfig,
    SesV2Config,
)
from tests.images import TEST_IMAGE

CASES = (
    (CloudWatchLogsConfig, "CLOUDWATCHLOGS", "logs", "describe_log_groups"),
    (CloudWatchMetricsConfig, "CLOUDWATCHMETRICS", "cloudwatch", "list_metrics"),
    (SecretsManagerConfig, "SECRETSMANAGER", "secretsmanager", "list_secrets"),
    (ResourceGroupsTaggingConfig, "TAGGING", "resourcegroupstaggingapi", "get_resources"),
    (SesV2Config, "SES", "sesv2", "list_email_identities"),
)


@pytest.mark.parametrize("config_type,token,_sdk,_operation", CASES)
def test_service_switch_uses_emulator_config_mapping(
    config_type: Any, token: str, _sdk: str, _operation: str
) -> None:
    container = FlociContainer().with_service_config(config_type(enabled=False))
    assert container.env[f"FLOCI_SERVICES_{token}_ENABLED"] == "false"
    assert {key for key in container.env if key.startswith(f"FLOCI_SERVICES_{token}_")} == {
        f"FLOCI_SERVICES_{token}_ENABLED"
    }


@pytest.fixture(scope="module")
def disabled_services() -> Iterator[FlociContainer]:
    container = FlociContainer(TEST_IMAGE).with_docker_socket(False)
    for config_type, _token, _sdk, _operation in CASES:
        container.with_service_config(config_type(enabled=False))
    with container:
        yield container


@pytest.mark.integration
@pytest.mark.parametrize("_config,_token,sdk,operation", CASES)
def test_disabled_service_is_rejected_by_the_emulator(
    disabled_services: FlociContainer, _config: Any, _token: str, sdk: str, operation: str
) -> None:
    import boto3
    from botocore.config import Config
    from botocore.exceptions import ClientError

    client = boto3.client(
        sdk,
        endpoint_url=disabled_services.get_endpoint(),
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=Config(retries={"max_attempts": 0}),
    )
    try:
        with pytest.raises(ClientError) as failure:
            getattr(client, operation)()
        assert failure.value.response["ResponseMetadata"]["HTTPStatusCode"] == 400
        assert failure.value.response["Error"]["Code"] == "ServiceNotAvailableException"
    finally:
        client.close()
