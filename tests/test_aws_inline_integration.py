"""The AWS SDK consumes the files installed before the emulator process starts."""

from __future__ import annotations

import json
import time
import uuid
from contextlib import closing
from typing import Any

import pytest
from docker.errors import ImageNotFound

from floci.aws import FlociContainer
from floci.aws.config import Ec2Config, StepFunctionsConfig
from tests.images import TEST_IMAGE
from tests.test_followups import _client

pytestmark = pytest.mark.integration


def checked_launcher(path: str, caller_content: str | None = None) -> FlociContainer:
    """Check a copied file before exec, or create the caller's independently owned file."""
    probe = FlociContainer(TEST_IMAGE)
    docker = probe.get_docker_client().client
    try:
        image = docker.images.get(TEST_IMAGE)
    except ImageNotFound:
        image = docker.images.pull(TEST_IMAGE)
    config = image.attrs["Config"]
    original = (config.get("Entrypoint") or []) + (config.get("Cmd") or [])
    assert original, "Pinned image must declare a startup command"
    if caller_content is None:
        script = 'test -s "$FLOCI_TEST_FILE" || exit 79; exec "$@"'
    else:
        script = (
            "test ! -e /tmp/floci-stepfunctions-mock-config.json || exit 80; "
            'printf %s "$FLOCI_TEST_CONTENT" > "$FLOCI_TEST_FILE" || exit 81; exec "$@"'
        )
    container = FlociContainer(
        TEST_IMAGE, entrypoint=["/bin/sh", "-c", script, "file-probe", *original]
    ).disable_all_services()
    container.with_env("FLOCI_TEST_FILE", path)
    if caller_content is not None:
        container.with_env("FLOCI_TEST_CONTENT", caller_content)
    return container


def test_ec2_describe_images_reads_inline_catalog_before_exec() -> None:
    image_id = "ami-" + uuid.uuid4().hex[:17]
    catalog = (
        "defaultDockerImage: alpine:3.21\nimages:\n"
        f"  - imageId: {image_id}\n    name: inline-catalog-probe\n"
        "    description: Inline catalog SDK probe\n    creationDate: '2026-01-01T00:00:00Z'\n"
        "    architecture: x86_64\n    dockerImage: alpine:3.21\n"
    )
    path = "/tmp/floci-ec2-image-catalog.yaml"
    container = checked_launcher(path).with_ec2_config(
        Ec2Config(
            image_catalog=catalog,
            mock=False,
            auto_scaling_enabled=False,
            publish_security_group_ports=False,
        )
    )
    with container, closing(_client(container, "ec2")) as ec2:
        images = ec2.describe_images(ImageIds=[image_id])["Images"]
        assert len(images) == 1
        assert images[0]["ImageId"] == image_id
        assert images[0]["Name"] == "inline-catalog-probe"


@pytest.mark.parametrize("caller_override", [False, True])
def test_stepfunctions_executes_task_from_inline_or_caller_file(caller_override: bool) -> None:
    name = "mock-" + uuid.uuid4().hex[:12]
    marker = "caller-file" if caller_override else "inline-file"
    content = json.dumps(
        {
            "StateMachines": {name: {"TestCases": {"Happy": {"Probe": "Response"}}}},
            "MockedResponses": {"Response": {"0": {"Return": {"marker": marker}}}},
        }
    )
    path = (
        "/tmp/caller-sfn.json" if caller_override else "/tmp/floci-stepfunctions-mock-config.json"
    )
    container = checked_launcher(path, content if caller_override else None)
    container.with_step_functions_config(
        StepFunctionsConfig(
            mock_config='{"invalid":"must not be copied"}' if caller_override else content
        )
    ).with_docker_socket(False)
    if caller_override:
        container.with_env("FLOCI_SERVICES_STEPFUNCTIONS_MOCK_CONFIG_FILE", path)
    definition = {
        "StartAt": "Probe",
        "States": {
            "Probe": {"Type": "Task", "Resource": "arn:aws:states:::lambda:invoke", "End": True}
        },
    }
    with container, closing(_client(container, "stepfunctions")) as sfn:
        arn = sfn.create_state_machine(
            name=name,
            definition=json.dumps(definition),
            roleArn="arn:aws:iam::000000000000:role/test",
        )["stateMachineArn"]
        try:
            execution = sfn.start_execution(stateMachineArn=arn + "#Happy")["executionArn"]
            deadline = time.monotonic() + 30
            result: dict[str, Any]
            while True:
                result = sfn.describe_execution(executionArn=execution)
                if result["status"] != "RUNNING":
                    break
                assert time.monotonic() < deadline, result
                time.sleep(0.2)
            assert result["status"] == "SUCCEEDED", result
            assert json.loads(result["output"]) == {"marker": marker}
        finally:
            sfn.delete_state_machine(stateMachineArn=arn)
