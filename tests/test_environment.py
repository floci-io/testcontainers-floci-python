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
def test_dedicated_network_rejects_an_earlier_explicit_setting(key: str) -> None:
    c = FlociContainer().with_env(key, "caller")
    with pytest.raises(ValueError, match="network"):
        c.with_dedicated_network()
    assert c._dedicated_network is None
    assert c._network is None
    assert c.env[key] == "caller"


@pytest.mark.parametrize("key", ["FLOCI_DOCKER_NETWORK", "FLOCI_SERVICES_DOCKER_NETWORK"])
def test_dedicated_network_rejects_late_conflicts_without_mutation(key: str) -> None:
    c = FlociContainer().with_dedicated_network()
    name = c.env["FLOCI_DOCKER_NETWORK"]
    network = c._network
    with pytest.raises(ValueError, match="network"):
        c.with_env(key, "other")
    with pytest.raises(ValueError, match="network"):
        c.with_envs(UNRELATED="not applied", **{key: "other"})
    assert "UNRELATED" not in c.env
    assert c.env["FLOCI_DOCKER_NETWORK"] == c.env["FLOCI_SERVICES_DOCKER_NETWORK"] == name
    assert c.with_env(key, name).with_dedicated_network()._network is network


@pytest.mark.parametrize("bulk", [False, True])
@pytest.mark.parametrize("key", ["FLOCI_TLS_HTTPS_PORT", "FLOCI_TLS_AWS_HTTPS_PORT"])
def test_constructor_and_bulk_aliases_remain_explicit(bulk: bool, key: str) -> None:
    values = {key: "9443"}
    c = FlociContainer().with_envs(**values) if bulk else FlociContainer(env=values)
    c.with_service_config(Setting({"FLOCI_TLS_HTTPS_PORT": "443"}))
    assert c.env["FLOCI_TLS_HTTPS_PORT"] == c.env["FLOCI_TLS_AWS_HTTPS_PORT"] == "9443"
    assert values == {key: "9443"}


def test_bulk_canonical_value_wins_and_inputs_are_not_mutated() -> None:
    values = {"FLOCI_TLS_HTTPS_PORT": "9443", "FLOCI_TLS_AWS_HTTPS_PORT": "8443"}
    for c in [FlociContainer(env=values), FlociContainer().with_envs(**values)]:
        assert c.env["FLOCI_TLS_HTTPS_PORT"] == c.env["FLOCI_TLS_AWS_HTTPS_PORT"] == "9443"
    assert values["FLOCI_TLS_AWS_HTTPS_PORT"] == "8443"


def test_raw_network_change_is_rejected_before_starting() -> None:
    c = FlociContainer().with_dedicated_network()
    c.env["FLOCI_SERVICES_DOCKER_NETWORK"] = "other"
    with pytest.raises(ValueError, match="network"):
        c.start()


def test_raw_clear_forgets_saved_alias_override() -> None:
    c = FlociContainer().with_env("FLOCI_TLS_HTTPS_PORT", "9443")
    c.env.clear()
    c.with_service_config(Setting({"FLOCI_TLS_HTTPS_PORT": "443"}))
    assert c.env["FLOCI_TLS_HTTPS_PORT"] == c.env["FLOCI_TLS_AWS_HTTPS_PORT"] == "443"


@pytest.mark.parametrize("remove", [False, True])
def test_raw_legacy_change_becomes_caller_owned(remove: bool) -> None:
    c = FlociContainer().with_service_config(Setting({"FLOCI_TLS_HTTPS_PORT": "443"}))
    c.env["FLOCI_TLS_AWS_HTTPS_PORT"] = "9443"
    c.with_service_config(Setting({} if remove else {"FLOCI_TLS_HTTPS_PORT": "8443"}))
    assert c.env["FLOCI_TLS_HTTPS_PORT"] == c.env["FLOCI_TLS_AWS_HTTPS_PORT"] == "9443"


def test_raw_alias_conflict_prefers_changed_canonical_and_generated_updates_still_work() -> None:
    c = FlociContainer().with_service_config(Setting({"FLOCI_TLS_HTTPS_PORT": "443"}))
    c.with_service_config(Setting({"FLOCI_TLS_HTTPS_PORT": "8443"}))
    assert c.env["FLOCI_TLS_HTTPS_PORT"] == c.env["FLOCI_TLS_AWS_HTTPS_PORT"] == "8443"
    c.env["FLOCI_TLS_HTTPS_PORT"] = "9443"
    c.env["FLOCI_TLS_AWS_HTTPS_PORT"] = "10443"
    c.with_service_config(Setting({}))
    assert c.env["FLOCI_TLS_HTTPS_PORT"] == c.env["FLOCI_TLS_AWS_HTTPS_PORT"] == "9443"


def test_public_setter_can_repair_a_raw_dedicated_network_change() -> None:
    c = FlociContainer().with_dedicated_network()
    name = c.env["FLOCI_DOCKER_NETWORK"]
    c.env["FLOCI_SERVICES_DOCKER_NETWORK"] = "other"
    c.with_env("FLOCI_DOCKER_NETWORK", name)
    assert c.env["FLOCI_DOCKER_NETWORK"] == c.env["FLOCI_SERVICES_DOCKER_NETWORK"] == name
