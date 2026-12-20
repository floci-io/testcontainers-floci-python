"""Public service configuration properties from the pinned Java reference."""

from __future__ import annotations

import importlib
import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from floci.az import FlociAzContainer
from floci.gcp import FlociGcpContainer
from floci.oci import FlociOciContainer

CASES = json.loads((Path(__file__).parent / "fixtures/java-service-properties.json").read_text())
CONTAINERS = {"az": FlociAzContainer, "gcp": FlociGcpContainer, "oci": FlociOciContainer}


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c['cloud']}-{c['class']}-{c['field']}")
def test_public_config_property_emission_and_disabled_cleanup(case: dict[str, Any]) -> None:
    module = importlib.import_module(f"floci.{case['cloud']}.config")
    config_type = getattr(module, case["class"])
    value = case["value"]
    if value == "duration":
        value = timedelta(milliseconds=1234)
    elif isinstance(value, list):
        value = tuple(value)
    config = config_type(**{case["field"]: value})
    container = CONTAINERS[case["cloud"]]()
    fluent = getattr(container, f"with_{config.TOKEN.lower()}_config")
    assert fluent(config) is container
    key = f"{container.DESCRIPTOR.env_prefix}SERVICES_{config.TOKEN}_{case['setting']}"
    if case["field"].endswith("ports_count"):
        prefix = case["field"][: -len("ports_count")]
        expected = getattr(config, prefix + "base_port") + value - 1
    elif case["field"].endswith("base_port") and case["setting"].endswith("MAX_PORT"):
        prefix = case["field"][: -len("base_port")]
        expected = value + getattr(config, prefix + "ports_count") - 1
    elif isinstance(value, timedelta):
        expected = "1234ms"
    elif isinstance(value, tuple):
        expected = ",".join(value)
    else:
        expected = str(value).lower() if isinstance(value, bool) else str(value)
    assert container.env[key] == str(expected)
    fluent(config_type(enabled=False))
    assert (
        container.env[f"{container.DESCRIPTOR.env_prefix}SERVICES_{config.TOKEN}_ENABLED"]
        == "false"
    )
    assert key not in container.env


def test_psql_defaults_and_effective_socket() -> None:
    from floci.oci.config import PsqlConfig

    container = FlociOciContainer().with_psql_config(PsqlConfig())
    assert container.env["FLOCI_OCI_SERVICES_PSQL_IMAGE"] == "postgres:{major}-alpine"
    assert container.env["FLOCI_OCI_SERVICES_PSQL_MAX_PORT"] == "15441"
    for config in module_configs("oci"):
        container.with_service_config(config(enabled=False))
    container.with_psql_config(PsqlConfig(mock=False))
    assert container.needs_docker_socket()
    container.with_psql_config(PsqlConfig(mock=True))
    assert not container.needs_docker_socket()


def module_configs(cloud: str) -> Any:
    return importlib.import_module(f"floci.{cloud}.config").SERVICE_CONFIGS
