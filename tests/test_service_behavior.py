"""Behavior observations produced through the public AWS configuration API."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from floci.aws import FlociContainer
from floci.aws.config import Ec2Config, LambdaConfig, RdsConfig, StepFunctionsConfig

_CONTRACT = Path(__file__).resolve().parents[1] / "contract/service-behavior.json"


def record(case_id: str, observed: dict[str, Any], test_name: str) -> None:
    expected = json.loads(_CONTRACT.read_text())["cases"][case_id]["expected"]
    assert observed == expected
    destination = os.environ.get("BEHAVIOR_RESULTS")
    if destination is None:
        return
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        report = json.loads(path.read_text())
    else:
        report = {
            "schema": 1,
            "language": "python",
            "input_sha256": os.environ["BEHAVIOR_INPUT_SHA256"],
            "contract_sha256": os.environ["BEHAVIOR_CONTRACT_SHA256"],
            "results": [],
        }
    assert not any(row["case_id"] == case_id for row in report["results"])
    report["results"].append(
        {
            "case_id": case_id,
            "tier": "unit",
            "test_id": "tests.test_service_behavior." + test_name,
            "status": "pass",
            "observed": observed,
        }
    )
    path.write_text(json.dumps(report, indent=2) + "\n")


def test_rds_range_lifecycle() -> None:
    keys = ("FLOCI_SERVICES_RDS_PROXY_BASE_PORT", "FLOCI_SERVICES_RDS_PROXY_MAX_PORT")
    config = RdsConfig(proxy_base_port=17000, proxy_port_count=3)
    container = FlociContainer().disable_all_services().with_rds_config(config)
    container.with_exposed_ports(17999)
    configured = {key: container.env[key] for key in keys}
    ports = sorted(int(port) for port in container.ports if 17000 <= int(port) <= 17002)
    container.with_rds_config(config)
    container.with_rds_config(RdsConfig(enabled=False))
    record(
        "aws.rds.range-lifecycle",
        {
            "configured_env": configured,
            "configured_ports": ports,
            "disabled_enabled": container.env["FLOCI_SERVICES_RDS_ENABLED"],
            "disabled_service_ports": sorted(
                int(port) for port in container.ports if 17000 <= int(port) <= 17002
            ),
            "caller_port_preserved": "17999" in container.ports,
        },
        "test_rds_range_lifecycle",
    )


def test_lambda_scalar_settings() -> None:
    keys = (
        "FLOCI_SERVICES_LAMBDA_DEFAULT_MEMORY_MB",
        "FLOCI_SERVICES_LAMBDA_DEFAULT_TIMEOUT_SECONDS",
    )
    container = (
        FlociContainer()
        .disable_all_services()
        .with_lambda_config(LambdaConfig(default_memory_mb=512, default_timeout_seconds=17))
    )
    configured = {key: container.env[key] for key in keys}
    container.with_lambda_config(LambdaConfig(default_memory_mb=768, default_timeout_seconds=19))
    replacement = {key: container.env[key] for key in keys}
    container.with_lambda_config(LambdaConfig(enabled=False))
    record(
        "aws.lambda.scalar-settings",
        {
            "configured_env": configured,
            "overridden_env": replacement,
            "disabled_enabled": container.env["FLOCI_SERVICES_LAMBDA_ENABLED"],
        },
        "test_lambda_scalar_settings",
    )


def inline_observations(service: str) -> dict[str, Any]:
    case = json.loads(_CONTRACT.read_text())["cases"][f"aws.{service}"]["inputs"]
    container = FlociContainer().disable_all_services()
    if service == "ec2.inline-catalog":
        config = Ec2Config(image_catalog=case["first"])
        replacement = Ec2Config(image_catalog=case["replacement"])
        caller = Ec2Config(image_catalog_file=case["caller_path"])
        disabled = Ec2Config(enabled=False, auto_scaling_enabled=False)
    else:
        config = StepFunctionsConfig(mock_config=case["first"])
        replacement = StepFunctionsConfig(mock_config=case["replacement"])
        caller = StepFunctionsConfig(mock_config_file=case["caller_path"])
        disabled = StepFunctionsConfig(enabled=False)
    container.with_service_config(config)
    initial = container._active_config_files()
    assert len(initial) == 1
    initial_content = initial[0].content
    linked = container.env[case["environment_key"]] == initial[0].path
    container.with_service_config(config)
    repeat_count = len(container._active_config_files())
    container.with_service_config(replacement)
    files = container._active_config_files()
    assert len(files) == 1
    replacement_content = files[0].content
    replacement_count = len(files)
    container.with_service_config(caller)
    caller_path = container.env[case["environment_key"]]
    caller_count = len(container._active_config_files())
    container.with_service_config(disabled)
    return {
        "initial_content": initial_content,
        "initial_env_matches_file": linked,
        "repeat_files": repeat_count,
        "replacement_content": replacement_content,
        "replacement_files": replacement_count,
        "caller_path": caller_path,
        "caller_files": caller_count,
        "disabled_files": len(container._active_config_files()),
    }


def test_ec2_inline_catalog() -> None:
    record(
        "aws.ec2.inline-catalog",
        inline_observations("ec2.inline-catalog"),
        "test_ec2_inline_catalog",
    )


def test_stepfunctions_inline_mock() -> None:
    record(
        "aws.stepfunctions.inline-mock",
        inline_observations("stepfunctions.inline-mock"),
        "test_stepfunctions_inline_mock",
    )
