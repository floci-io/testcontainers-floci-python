"""Canonical settings and identity aliases for older emulator images."""

from __future__ import annotations

ENVIRONMENT_ALIASES: dict[str, str] = {
    "FLOCI_DOCKER_NETWORK": "FLOCI_SERVICES_DOCKER_NETWORK",
    "FLOCI_AZ_DOCKER_NETWORK": "FLOCI_AZ_SERVICES_DOCKER_NETWORK",
    "FLOCI_GCP_DOCKER_NETWORK": "FLOCI_GCP_SERVICES_DOCKER_NETWORK",
    "FLOCI_OCI_DOCKER_NETWORK": "FLOCI_OCI_SERVICES_DOCKER_NETWORK",
    "FLOCI_DOCKER_HOST_OVERRIDE": "FLOCI_SERVICES_LAMBDA_DOCKER_HOST_OVERRIDE",
    "FLOCI_AZ_DOCKER_HOST_OVERRIDE": "FLOCI_AZ_SERVICES_FUNCTIONS_DOCKER_HOST_OVERRIDE",
    "FLOCI_TLS_HTTPS_PORT": "FLOCI_TLS_AWS_HTTPS_PORT",
}


def canonical_environment_key(key: str) -> str:
    return next((name for name, alias in ENVIRONMENT_ALIASES.items() if alias == key), key)


def compatible_environment(env: dict[str, str]) -> dict[str, str]:
    """Expand aliases, preferring a canonical value supplied in the same mapping."""
    result = dict(env)
    for canonical, legacy in ENVIRONMENT_ALIASES.items():
        value = env.get(canonical, env.get(legacy))
        if value is not None:
            result[canonical] = result[legacy] = value
    return result
