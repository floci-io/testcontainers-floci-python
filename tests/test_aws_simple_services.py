"""Public construction and compatibility exports for the enabled-only AWS tranche."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any

import pytest

from floci.aws import FlociContainer

SERVICES = json.loads((Path(__file__).parent / "fixtures/aws-simple-services.json").read_text())
SERVICES.update(json.loads((Path(__file__).parent / "fixtures/aws-rich-services.json").read_text()))
PROPERTIES = json.loads((Path(__file__).parent / "fixtures/aws-rich-properties.json").read_text())


@pytest.mark.parametrize("name,reference", SERVICES.items(), ids=SERVICES.keys())
def test_service_exports_public_builder_and_disabled_replacement(
    name: str, reference: dict[str, Any]
) -> None:
    config_type = getattr(importlib.import_module("floci.aws.config"), name)
    assert getattr(importlib.import_module("floci.config"), name) is config_type
    assert getattr(importlib.import_module("floci.config.services"), name) is config_type
    container = FlociContainer()
    fluent = getattr(container, reference["method"])
    key = f"FLOCI_SERVICES_{reference['token']}_ENABLED"
    assert fluent(config_type()) is container
    assert container.env[key] == "true"
    assert fluent(config_type(enabled=False)) is container
    assert container.env[key] == "false"
    once = dict(container.env)
    fluent(config_type(enabled=False))
    assert container.env == once


@pytest.mark.parametrize("case", PROPERTIES, ids=lambda c: f"{c['class']}-{c['field']}")
def test_rich_aws_property_and_replacement_cleanup(case: dict[str, Any]) -> None:
    config_type = getattr(importlib.import_module("floci.aws.config"), case["class"])
    kind = case["java_type"]
    if kind == "boolean":
        value: Any = case["default"] != "True"
    elif kind in {"int", "long"}:
        value = 1234
    elif kind == "double":
        value = 1.25
    elif kind == "List<String>":
        value = ("first", "second")
    else:
        value = "configured-value"
    container = FlociContainer()
    method = getattr(container, case["method"])
    method(config_type(**{case["field"]: value}))
    expected = ",".join(value) if isinstance(value, tuple) else str(value)
    if isinstance(value, bool):
        expected = expected.lower()
    assert container.env[case["env"]] == expected
    method(config_type(enabled=False))
    assert case["env"] not in container.env


def test_legacy_configuration_package_exports_the_aws_service_registry() -> None:
    aws = importlib.import_module("floci.aws.config")
    legacy = importlib.import_module("floci.config")
    assert legacy.SERVICE_CONFIGS is aws.SERVICE_CONFIGS
    assert set(legacy.__all__) == set(aws.__all__)
