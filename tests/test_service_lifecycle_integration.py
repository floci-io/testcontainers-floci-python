"""Real lifecycle regressions for owned networks and final exposed-port settings."""

from __future__ import annotations

import pytest
from docker.errors import NotFound

from floci.aws import FlociContainer
from floci.aws.config import IotConfig
from floci.gcp import FlociGcpContainer
from floci.gcp.config import TlsConfig
from tests.images import GCP_TEST_IMAGE, TEST_IMAGE

pytestmark = pytest.mark.integration


def test_failed_tls_readiness_removes_parent_and_owned_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    container = (
        FlociGcpContainer(GCP_TEST_IMAGE)
        .disable_all_services()
        .with_dedicated_network()
        .with_tls_config(TlsConfig(enabled=True))
    )
    name = container.get_dedicated_network_name()
    assert name is not None
    docker = container.get_docker_client().client
    created: list[str] = []

    def fail_tls_wait() -> None:
        created.append(container.get_wrapped_container().id)
        raise TimeoutError("Controlled TLS-readiness failure")

    monkeypatch.setattr(container, "_wait_for_https", fail_tls_wait)
    with pytest.raises(TimeoutError, match="Controlled TLS"):
        container.start()
    assert len(created) == 1
    with pytest.raises(NotFound):
        docker.containers.get(created[0])
    with pytest.raises(NotFound):
        docker.networks.get(name)


def test_raw_env_port_edit_is_reconciled_before_docker_creation() -> None:
    container = (
        FlociContainer(TEST_IMAGE)
        .disable_all_services()
        .with_iot_config(IotConfig(mqtt_port=28183))
        .with_docker_socket(False)
    )
    assert "28183" in container.ports
    container.env["FLOCI_SERVICES_IOT_MQTT_PORT"] = "28184"
    with container:
        wrapped = container.get_wrapped_container()
        wrapped.reload()
        ports = wrapped.attrs["NetworkSettings"]["Ports"]
        assert "28184/tcp" in ports
        assert "28183/tcp" not in ports
