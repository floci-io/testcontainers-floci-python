"""Shared configuration compatibility and version-pinned alias drift checks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from floci.aws import FlociContainer
from floci.core.environment import ENVIRONMENT_ALIASES, compatible_environment


class Setting:
    def __init__(self, env: dict[str, str]) -> None:
        self.env = env

    def apply_to(self, c: Any) -> None:
        for key, value in self.env.items():
            c.with_env(key, value)


def test_pinned_alias_inventory() -> None:
    contract = json.loads(
        (Path(__file__).parents[1] / "contract/configuration-aliases.json").read_text()
    )
    assert ENVIRONMENT_ALIASES == contract["aliases"]


@pytest.mark.parametrize("canonical,legacy", ENVIRONMENT_ALIASES.items())
def test_generated_aliases_and_explicit_overrides(canonical: str, legacy: str) -> None:
    c = FlociContainer().with_service_config(Setting({canonical: "generated"}))
    assert c.env[canonical] == c.env[legacy] == "generated"
    c.with_env(legacy, "caller").with_service_config(Setting({canonical: "replacement"}))
    c.with_service_config(Setting({}))
    assert c.env[canonical] == c.env[legacy] == "caller"
    c.with_env(canonical, "latest")
    assert c.env[canonical] == c.env[legacy] == "latest"
    before = FlociContainer().with_env(legacy, "caller")
    before.with_service_config(Setting({canonical: "generated"}))
    assert before.env[canonical] == before.env[legacy] == "caller"
    removed = FlociContainer().with_service_config(Setting({canonical: "generated"}))
    removed.with_service_config(Setting({}))
    assert canonical not in removed.env and legacy not in removed.env
    assert compatible_environment({canonical: "canonical", legacy: "legacy"}) == {
        canonical: "canonical",
        legacy: "canonical",
    }


def test_unrelated_keys_are_unchanged() -> None:
    env = {"FLOCI_GCP_SERVICES_GKE_DOCKER_NETWORK": "gke", "FLOCI_WRONG_DOCKER_NETWORK": "other"}
    assert compatible_environment(env) == env


@pytest.mark.parametrize("key", ["FLOCI_DOCKER_NETWORK", "FLOCI_SERVICES_DOCKER_NETWORK"])
def test_dedicated_network_preserves_an_earlier_explicit_setting(key: str) -> None:
    c = FlociContainer().with_env(key, "caller").with_dedicated_network()
    assert c.env["FLOCI_DOCKER_NETWORK"] == "caller"
    assert c.env["FLOCI_SERVICES_DOCKER_NETWORK"] == "caller"
