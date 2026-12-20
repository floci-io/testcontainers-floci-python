"""Resource ownership of service configurations without starting Docker."""

from __future__ import annotations

import pytest

from floci.aws import FlociContainer
from floci.aws.config import IotConfig, MwaaConfig, TlsConfig
from floci.az import FlociAzContainer
from floci.az.config import CosmosConfig, EntraConfig, FunctionsConfig, ServiceBusConfig
from floci.gcp import FlociGcpContainer
from floci.gcp.config import ComputeConfig
from floci.oci import FlociOciContainer


def test_replacing_service_ports_removes_only_owned_ports() -> None:
    container = FlociContainer().with_mwaa_config(
        MwaaConfig(proxy_base_port=28100, proxy_ports_count=2)
    )
    assert {"28100", "28101"} <= set(container.ports)
    container.with_exposed_ports(28100)
    container.with_mwaa_config(MwaaConfig(enabled=False))
    assert "28100" in container.ports
    assert "28101" not in container.ports
    assert "4566" in container.ports


def test_iot_tls_ports_follow_final_tls_state() -> None:
    container = FlociContainer().with_iot_config(IotConfig(mqtt_port=28183, mqtt_tls_port=28883))
    assert "28183" in container.ports
    assert "28883" not in container.ports
    container.with_tls_config(TlsConfig(enabled=True))
    assert "28883" in container.ports
    container.with_tls_config(TlsConfig(enabled=False))
    assert "28883" not in container.ports


@pytest.mark.parametrize("port", [28100, "28100", "28100/tcp"])
@pytest.mark.parametrize("host", [None, 38100, "38100/tcp"])
def test_caller_bound_managed_port_survives_service_disable(
    port: int | str, host: int | str | None
) -> None:
    container = FlociContainer().with_mwaa_config(MwaaConfig(proxy_base_port=28100))
    container.with_bind_ports(port, host)
    container.with_mwaa_config(MwaaConfig(enabled=False))
    assert container.ports["28100"] == (38100 if host == "38100/tcp" else host)
    assert 28100 not in container.ports


def test_exposed_ports_are_normalized_for_older_testcontainers() -> None:
    container = FlociContainer().with_exposed_ports(28100)
    assert "28100" in container.ports
    assert all(isinstance(port, str) for port in container.ports)


@pytest.mark.parametrize("api", ["nosql", "mongodb", "postgresql", "cassandra", "gremlin", "table"])
def test_cosmos_engine_image_port_and_disabled_cleanup(api: str) -> None:
    config = CosmosConfig(**{f"{api}_image": "image:test", f"{api}_port": 28199})
    container = FlociAzContainer().with_cosmos_config(config)
    prefix = f"FLOCI_AZ_SERVICES_COSMOS_ENGINES_{api.upper()}_"
    assert container.env[prefix + "IMAGE"] == "image:test"
    assert container.env[prefix + "PORT"] == "28199"
    container.with_cosmos_config(CosmosConfig(enabled=False))
    assert prefix + "IMAGE" not in container.env
    assert prefix + "PORT" not in container.env


def test_functions_host_aliases_respect_existing_caller() -> None:
    container = FlociAzContainer().with_env(
        "FLOCI_AZ_SERVICES_FUNCTIONS_DOCKER_HOST_OVERRIDE", "tcp://caller:2375"
    )
    container.with_functions_config(FunctionsConfig(docker_host_override="tcp://config:2375"))
    assert container.env["FLOCI_AZ_SERVICES_FUNCTIONS_DOCKER_HOST_OVERRIDE"] == "tcp://caller:2375"
    assert container.env["FLOCI_AZ_DOCKER_HOST_OVERRIDE"] == "tcp://caller:2375"


def test_inline_compute_replacement_and_caller_path_ownership() -> None:
    container = FlociGcpContainer().with_compute_config(ComputeConfig(image_catalog='{"one":1}'))
    files = container._active_config_files()
    assert len(files) == 1
    assert files[0].content == '{"one":1}'
    key = files[0].environment_key
    container.with_compute_config(ComputeConfig(image_catalog='{"two":2}'))
    assert container._active_config_files()[0].content == '{"two":2}'
    container.with_env(key, files[0].path)
    container.with_compute_config(ComputeConfig(image_catalog='{"three":3}'))
    assert container._active_config_files() == []
    container.with_compute_config(ComputeConfig(enabled=False))
    assert container.env[key] == files[0].path


def test_inline_seed_and_topology_files_are_configuration_owned() -> None:
    container = FlociAzContainer().with_entra_config(EntraConfig(seed='{"users":[]}'))
    container.with_service_bus_config(ServiceBusConfig(topology='{"queues":[]}'))
    assert len(container._active_config_files()) == 2
    container.with_entra_config(EntraConfig(enabled=False))
    assert len(container._active_config_files()) == 1
    container.with_service_bus_config(ServiceBusConfig(enabled=False))
    assert container._active_config_files() == []


@pytest.mark.parametrize(
    "container_type", [FlociContainer, FlociAzContainer, FlociGcpContainer, FlociOciContainer]
)
def test_disable_all_services_disables_sockets_and_owned_ports(container_type: type) -> None:
    container = container_type().disable_all_services()
    assert not container.needs_docker_socket()
    assert set(container.ports) == {str(container.DESCRIPTOR.port)}


def test_protocol_qualified_bind_before_service_keeps_fixed_tcp_and_distinct_udp() -> None:
    container = FlociContainer().with_bind_ports("28100/tcp", 38100)
    container.with_bind_ports("28100/udp", 38101)
    container.with_mwaa_config(MwaaConfig(proxy_base_port=28100))
    assert container.ports["28100"] == 38100
    assert container.ports["28100/udp"] == 38101
    assert "28100/tcp" not in container.ports
    container.with_mwaa_config(MwaaConfig(enabled=False))
    assert container.ports["28100"] == 38100
    assert container.ports["28100/udp"] == 38101


def test_host_udp_protocol_is_distinct_and_mismatches_are_rejected() -> None:
    container = FlociContainer().with_bind_ports("28100", "38101/udp")
    assert container.ports["28100/udp"] == 38101
    with pytest.raises(Exception, match="protocol"):
        container.with_bind_ports("28100/tcp", "38101/udp")


@pytest.mark.parametrize("command", [None, [], ["--caller-argument"]])
def test_inline_file_wrapper_keeps_explicit_launcher_command_semantics(
    monkeypatch: pytest.MonkeyPatch, command: list[str] | None
) -> None:
    def unexpected_inspection(self: object) -> object:
        raise AssertionError("An explicit launcher must not inherit the image command")

    monkeypatch.setattr(FlociGcpContainer, "get_docker_client", unexpected_inspection)
    container = FlociGcpContainer(entrypoint=["/bin/caller-launcher"], command=command)
    container.with_compute_config(ComputeConfig(image_catalog='{"images":[]}'))
    assert container._active_config_files()
    container._prepare_base_url_wrapper()
    assert container._start_script_command == ["/bin/caller-launcher", *(command or [])]
