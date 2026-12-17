"""Socket mounts follow each start's configuration without replacing caller mounts."""

from __future__ import annotations

import pytest

from floci.aws import AWS, FlociContainer
from floci.core.container import DOCKER_SOCKET
from tests.images import TEST_IMAGE


def test_managed_socket_is_removed_when_the_override_changes() -> None:
    container = FlociContainer().with_docker_socket(True)
    container._configure_docker_socket()
    assert container.volumes[DOCKER_SOCKET] == {"bind": DOCKER_SOCKET, "mode": "rw"}

    container.with_docker_socket(False)._configure_docker_socket()
    assert DOCKER_SOCKET not in container.volumes

    container.with_docker_socket(True)._configure_docker_socket()
    assert container.volumes[DOCKER_SOCKET] == {"bind": DOCKER_SOCKET, "mode": "rw"}


def test_managed_socket_is_removed_when_services_stop_requiring_it() -> None:
    container = FlociContainer()
    container._configure_docker_socket()
    assert DOCKER_SOCKET in container.volumes

    for service in AWS.socket_services:
        container.with_env(AWS.service_env(service.token, "ENABLED"), "false")
    container._configure_docker_socket()
    assert DOCKER_SOCKET not in container.volumes


@pytest.mark.parametrize("host_path", [DOCKER_SOCKET, "/run/podman/podman.sock"])
def test_caller_socket_mapping_is_preserved(host_path: str) -> None:
    container = FlociContainer().with_volume_mapping(host_path, DOCKER_SOCKET, "ro")
    container._configure_docker_socket()
    assert container.volumes == {host_path: {"bind": DOCKER_SOCKET, "mode": "ro"}}

    container.with_docker_socket(False)._configure_docker_socket()
    assert container.volumes == {host_path: {"bind": DOCKER_SOCKET, "mode": "ro"}}


def test_replacing_a_managed_mapping_transfers_ownership_to_the_caller() -> None:
    container = FlociContainer().with_volume_mapping("/fixtures", "/fixtures", "ro")
    container._configure_docker_socket()

    container.with_volume_mapping(DOCKER_SOCKET, DOCKER_SOCKET, "ro")
    container.with_docker_socket(False)._configure_docker_socket()
    assert container.volumes == {
        "/fixtures": {"bind": "/fixtures", "mode": "ro"},
        DOCKER_SOCKET: {"bind": DOCKER_SOCKET, "mode": "ro"},
    }


@pytest.mark.integration
def test_restarted_container_drops_the_managed_socket() -> None:
    container = FlociContainer(TEST_IMAGE).with_docker_socket(True)
    for service in AWS.socket_services:
        container.with_env(AWS.service_env(service.token, "ENABLED"), "false")
    with container:
        container.get_wrapped_container().reload()
        assert any(
            mount["Destination"] == DOCKER_SOCKET
            for mount in container.get_wrapped_container().attrs["Mounts"]
        )

    container.with_docker_socket(False)
    with container:
        container.get_wrapped_container().reload()
        assert not any(
            mount["Destination"] == DOCKER_SOCKET
            for mount in container.get_wrapped_container().attrs["Mounts"]
        )
