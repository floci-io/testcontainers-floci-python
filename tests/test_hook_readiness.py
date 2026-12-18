"""Startup must wait for user READY scripts, not only the HTTP health endpoint."""

from __future__ import annotations

from pathlib import Path

import pytest

from floci.aws import FlociContainer
from floci.gcp import FlociGcpContainer
from floci.oci import FlociOciContainer
from tests.images import GCP_TEST_IMAGE, OCI_TEST_IMAGE, TEST_IMAGE


@pytest.mark.integration
@pytest.mark.parametrize("cloud", ["aws", "gcp", "oci"])
def test_start_waits_for_a_delayed_ready_hook(cloud: str, tmp_path: Path) -> None:
    hooks = tmp_path / "hooks"
    ready = hooks / "ready.d"
    ready.mkdir(parents=True)
    hooks.chmod(0o755)
    ready.chmod(0o755)
    script = ready / "01-delayed.sh"
    script.write_text(
        "#!/bin/sh\nset -eu\nsleep 2\ntouch /tmp/testcontainers-ready-hook-completed\n"
    )
    script.chmod(0o755)
    if cloud == "aws":
        container = FlociContainer(TEST_IMAGE)
    elif cloud == "gcp":
        container = FlociGcpContainer(GCP_TEST_IMAGE)
    else:
        container = FlociOciContainer(OCI_TEST_IMAGE)
    container.with_volume_mapping(
        str(hooks), f"/etc/{container.DESCRIPTOR.emulator_name}/init", "ro"
    )
    with container:
        result = container.exec(["test", "-f", "/tmp/testcontainers-ready-hook-completed"])
        assert result.exit_code == 0
