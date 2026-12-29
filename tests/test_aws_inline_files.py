"""Inline AWS service files preserve caller ownership and legacy constructors."""

from __future__ import annotations

from typing import Any

import pytest

from floci.aws import FlociContainer
from floci.aws.config import Ec2Config, StepFunctionsConfig

CASES = [
    (Ec2Config, "image_catalog", "image_catalog_file", "FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH"),
    (
        StepFunctionsConfig,
        "mock_config",
        "mock_config_file",
        "FLOCI_SERVICES_STEPFUNCTIONS_MOCK_CONFIG_FILE",
    ),
]


@pytest.mark.parametrize("config_type,content_field,path_field,key", CASES)
@pytest.mark.parametrize("override_first", [False, True])
def test_explicit_caller_path_suppresses_inline_copy_in_both_orders(
    config_type: Any, content_field: str, path_field: str, key: str, override_first: bool
) -> None:
    container = FlociContainer().disable_all_services()
    config = config_type(**{content_field: '{"marker":"owned"}'})
    caller_path = "/caller/owned.json"
    if override_first:
        container.with_env(key, caller_path)
    container.with_service_config(config)
    if not override_first:
        container.with_env(key, caller_path)
    assert container.env[key] == caller_path
    assert container._active_config_files() == []
    container.with_service_config(config_type(enabled=False))
    assert container.env[key] == caller_path


@pytest.mark.parametrize("config_type,content_field,path_field,key", CASES)
def test_raw_caller_path_after_disable_is_not_overwritten_on_reenable(
    config_type: Any, content_field: str, path_field: str, key: str
) -> None:
    container = FlociContainer().disable_all_services()
    container.with_service_config(config_type(**{content_field: "generated"}))
    generated_path = container.env[key]
    container.with_service_config(config_type(enabled=False))
    assert key not in container.env
    container.env[key] = generated_path
    container.with_service_config(config_type(**{content_field: "inline again"}))
    assert container.env[key] == generated_path
    assert container._active_config_files() == []


@pytest.mark.parametrize("config_type,content_field,path_field,key", CASES)
def test_equal_caller_path_is_owned_and_clearing_it_restores_inline_copy(
    config_type: Any, content_field: str, path_field: str, key: str
) -> None:
    container = FlociContainer().disable_all_services()
    container.with_service_config(config_type(**{content_field: "first"}))
    generated_path = container.env[key]
    container.with_env(key, generated_path)
    container.with_service_config(config_type(**{content_field: "replacement"}))
    assert container._active_config_files() == []
    del container.env[key]
    container.with_service_config(config_type(**{content_field: "restored"}))
    files = container._active_config_files()
    assert len(files) == 1
    assert files[0].content == "restored"
    assert container.env[key] == files[0].path


@pytest.mark.parametrize("config_type,content_field,path_field,key", CASES)
def test_configured_destination_and_empty_content_are_copied_without_host_files(
    config_type: Any, content_field: str, path_field: str, key: str
) -> None:
    container = FlociContainer().disable_all_services()
    container.with_service_config(
        config_type(**{content_field: "", path_field: "/tmp/custom.json"})
    )
    files = container._active_config_files()
    assert len(files) == 1
    assert files[0].path == "/tmp/custom.json"
    assert files[0].content == ""
    assert container.env[key] == "/tmp/custom.json"
    container.with_service_config(config_type(enabled=False))
    assert key not in container.env
    assert container._active_config_files() == []


@pytest.mark.parametrize("config_type,content_field,path_field,key", CASES)
def test_raw_changed_path_suppresses_copy_and_survives_replacement(
    config_type: Any, content_field: str, path_field: str, key: str
) -> None:
    container = FlociContainer().disable_all_services()
    container.with_service_config(config_type(**{content_field: "first"}))
    container.env[key] = "/caller/raw-map.json"
    container.with_service_config(config_type(**{content_field: "second"}))
    assert container.env[key] == "/caller/raw-map.json"
    assert container._active_config_files() == []


def test_ec2_and_stepfunctions_files_have_independent_ownership() -> None:
    container = FlociContainer().disable_all_services()
    container.with_ec2_config(Ec2Config(image_catalog="ec2"))
    container.with_step_functions_config(StepFunctionsConfig(mock_config="sfn"))
    files = container._active_config_files()
    assert {f.content for f in files} == {"ec2", "sfn"}
    assert len({f.path for f in files}) == 2
    container.with_ec2_config(Ec2Config(enabled=False, auto_scaling_enabled=False))
    assert [f.content for f in container._active_config_files()] == ["sfn"]


def test_stepfunctions_legacy_positional_parameters_are_unchanged() -> None:
    config = StepFunctionsConfig(True, False, "/caller/existing.json", 71)
    container = FlociContainer().with_step_functions_config(config)
    assert container.env["FLOCI_SERVICES_STEPFUNCTIONS_ALLOW_PLAINTEXT_HTTP"] == "false"
    assert container.env["FLOCI_SERVICES_STEPFUNCTIONS_MAX_WAIT_SECONDS"] == "71"
    assert container.env["FLOCI_SERVICES_STEPFUNCTIONS_MOCK_CONFIG_FILE"] == "/caller/existing.json"
    assert container._active_config_files() == []


@pytest.mark.parametrize("config_type,content_field,path_field,key", CASES)
def test_legacy_empty_file_path_is_preserved_without_inline_content(
    config_type: Any, content_field: str, path_field: str, key: str
) -> None:
    container = FlociContainer().disable_all_services()
    container.with_service_config(config_type(**{path_field: ""}))
    assert container.env[key] == ""
    assert container._active_config_files() == []
