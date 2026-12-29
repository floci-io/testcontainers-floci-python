"""The container lifecycle shared by every Floci emulator module."""

from __future__ import annotations

import email.message
import io
import json
import shlex
import ssl
import tarfile
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Sequence
from pathlib import PurePosixPath
from typing import Any, ClassVar, Protocol, TypeVar

from docker.errors import APIError, ImageNotFound, NotFound
from testcontainers.core.config import ConnectionMode
from testcontainers.core.container import DockerContainer
from testcontainers.core.docker_client import DockerClient
from testcontainers.core.network import Network
from testcontainers.core.utils import setup_logger
from testcontainers.core.waiting_utils import WaitStrategy, WaitStrategyTarget

from floci.core.descriptor import (
    NAMESPACE_LABEL,
    CloudDescriptor,
    ConfigFile,
    ControlPlanePaths,
    emulator_name,
)
from floci.core.environment import (
    ENVIRONMENT_ALIASES,
    canonical_environment_key,
    compatible_environment,
)

logger = setup_logger(__name__)

DOCKER_SOCKET = "/var/run/docker.sock"
_START_SCRIPT_NAME = "testcontainers-floci-start.sh"
_START_SCRIPT_READY_NAME = "testcontainers-floci-start.sh.ready"
_START_SCRIPT_PATH = f"/tmp/{_START_SCRIPT_NAME}"
_START_SCRIPT_READY = f"/tmp/{_START_SCRIPT_READY_NAME}"


def start_script(env_name: str, base_url: str, command: Sequence[str]) -> str:
    """Build a POSIX ``/bin/sh`` wrapper that exports ``env_name`` then ``exec``s ``command``."""
    quoted_args = " ".join(shlex.quote(arg) for arg in command)
    return f"#!/bin/sh\nexport {env_name}={shlex.quote(base_url)}\nexec {quoted_args}\n"


def _normalize_command_part(part: object) -> list[str]:
    if part is None:
        return []
    if isinstance(part, str):
        return shlex.split(part)
    if isinstance(part, (list, tuple)):
        return [str(item) for item in part]
    return []


def _inspect_image_command(
    client: Any, image: str, platform: str | None = None
) -> tuple[list[str], list[str]]:
    try:
        img = client.images.get(image)
    except ImageNotFound:
        pull_kwargs = {"platform": platform} if platform is not None else {}
        client.images.pull(image, **pull_kwargs)
        img = client.images.get(image)
    cfg = (img.attrs or {}).get("Config") or {}
    return _normalize_command_part(cfg.get("Entrypoint")), _normalize_command_part(cfg.get("Cmd"))


_C = TypeVar("_C", bound="FlociBaseContainer")
"""The concrete container type, so fluent calls keep it (a FlociContainer stays one)."""


class ServiceConfig(Protocol):
    """What a per-service config offers: it writes its env vars, and may expose ports."""

    def apply_to(self, c: Any) -> None: ...


def env_value(value: object) -> str:
    """Format a setting the way Floci expects: booleans as ``true``/``false``."""
    return str(value).lower() if isinstance(value, bool) else str(value)


class FlociBaseContainer(DockerContainer):
    """A Floci emulator container, configured by its cloud's :class:`CloudDescriptor`.

    Owns what every cloud shares: readiness on the health path, Docker socket detection,
    a dedicated network, a unique resource namespace, log level, reset, the TLS certificate
    and the endpoint.

    Every control-plane call goes to the ``/_floci`` contract. An image older than the
    contract is detected once, by the readiness wait, and the container then uses its cloud's
    legacy paths (:attr:`CloudDescriptor.legacy`) for the rest of its life.
    """

    DESCRIPTOR: ClassVar[CloudDescriptor]
    STARTUP_TIMEOUT: ClassVar[int] = 60

    def __init__(self, image: str | None = None, **kwargs: Any) -> None:
        d = self.DESCRIPTOR
        constructor_env = kwargs.pop("env", None)
        # What each config type last wrote, and the env vars of the config being applied.
        self._config_env: dict[type, dict[str, str]] = {}
        self._recording: dict[str, str] | None = None
        self._config_files: dict[type, list[ConfigFile]] = {}
        self._explicit_file_paths: dict[str, str] = {}
        self._written_file_paths: dict[str, str] = {}
        self._wrapper_needs_base_url = False
        self._service_configs: dict[type, ServiceConfig] = {}
        self._managed_ports: set[str] = set()
        self._explicit_ports: set[str] = set()
        self._recording_ports: set[str] | None = None
        self._explicit_aliases: dict[str, str] = {}
        self._written_aliases: dict[str, str] = {}
        super().__init__(image=image or f"{d.image}:latest", **kwargs)
        self._dedicated_network: str | None = None
        self._dedicated_network_object: Network | None = None
        self._dedicated_network_created = False
        self._docker_socket: bool | None = None
        # Keep the mount object so a later start removes only the bind we added, not a
        # replacement supplied by the caller through with_volume_mapping().
        self._managed_docker_socket_mount: object | None = None
        # Whether the image predates the /_floci contract; None until a health answer decides.
        self._legacy_control_plane: bool | None = None
        self._readiness_init_path: str | None = None
        # Per-path choices where health cannot tell the generations apart (aws, az).
        self._path_choices: dict[str, str] = {}
        self._start_script_command: list[str] | None = None
        if constructor_env is not None:
            self.with_envs(**constructor_env)
        self.with_exposed_ports(d.port)
        for key, value in d.default_env.items():
            self._set_env(key, value, explicit=False)
        # Sibling containers are named after the resource; a unique namespace per container
        # keeps parallel test runs from colliding and makes leftovers attributable.
        self.with_env(d.resource_namespace_env, f"tc-{uuid.uuid4().hex[:8]}")

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self: _C) -> _C:
        self._validate_dedicated_network()
        self._refresh_config_ports()
        self._configure_docker_socket()
        self._set_host_settings()
        self._legacy_control_plane = None
        self._readiness_init_path = None
        self._path_choices = {}
        had_entrypoint = "entrypoint" in self._kwargs
        orig_entrypoint = self._kwargs.get("entrypoint")
        orig_command = self._command
        self._prepare_base_url_wrapper()
        self.waiting_for(_ControlPlaneWait(self).with_startup_timeout(self.STARTUP_TIMEOUT))
        try:
            if self._dedicated_network_object is not None and not self._dedicated_network_created:
                self._dedicated_network_object.create()
                self._dedicated_network_created = True
            super().start()
            if self.needs_https_wait():
                self._wait_for_https()
        except BaseException:
            try:
                self.stop()
            except Exception as cleanup_error:
                logger.warning("Cleanup after failed startup also failed: %s", cleanup_error)
            raise
        finally:
            if had_entrypoint:
                self._kwargs["entrypoint"] = orig_entrypoint
            else:
                self._kwargs.pop("entrypoint", None)
            self._command = orig_command
        return self

    def _configure_docker_socket(self) -> None:
        """Reconcile the module-owned socket mount with the final config for this start."""
        if self._managed_docker_socket_mount is not None:
            if self.volumes.get(DOCKER_SOCKET) is self._managed_docker_socket_mount:
                self.volumes.pop(DOCKER_SOCKET)
            self._managed_docker_socket_mount = None
        if self.needs_docker_socket() and not any(
            mount["bind"] == DOCKER_SOCKET for mount in self.volumes.values()
        ):
            self.with_volume_mapping(DOCKER_SOCKET, DOCKER_SOCKET, "rw")
            self._managed_docker_socket_mount = self.volumes[DOCKER_SOCKET]

    def _prepare_base_url_wrapper(self) -> None:
        """Wrap container startup so ``base_url_env`` gets the mapped endpoint before boot."""
        d = self.DESCRIPTOR
        self._start_script_command = None
        self._wrapper_needs_base_url = (
            d.base_url_env is not None
            and d.base_url_env not in self.env
            and (d.hostname_env is None or d.hostname_env not in self.env)
        )
        if not self._wrapper_needs_base_url and not self._active_config_files():
            return

        has_explicit_entrypoint = (
            "entrypoint" in self._kwargs and self._kwargs["entrypoint"] is not None
        )
        has_explicit_command = self._command is not None
        entrypoint = _normalize_command_part(self._kwargs.get("entrypoint"))
        cmd = _normalize_command_part(self._command)
        # Docker clears the image CMD when the caller replaces its entrypoint.
        if not has_explicit_entrypoint:
            try:
                img_ep, img_cmd = _inspect_image_command(
                    self.get_docker_client().client, self.image, self._kwargs.get("platform")
                )
            except Exception as exc:
                if self._active_config_files():
                    raise RuntimeError(
                        "Cannot prepare inline service files before startup"
                    ) from exc
                logger.warning(
                    "could not inspect image %s; starting without the mapped base URL: %s",
                    self.image,
                    exc,
                )
                return
            entrypoint = img_ep
            if not has_explicit_command:
                cmd = img_cmd

        original = [*entrypoint, *cmd]
        if not original:
            if self._active_config_files():
                raise ValueError("Inline service files require a container startup command")
            return

        self._start_script_command = original
        self._kwargs["entrypoint"] = ["sh"]
        self._command = [
            "-c",
            f"while [ ! -f {_START_SCRIPT_READY} ]; do sleep 0.1; done; "
            f"exec sh {_START_SCRIPT_PATH}",
        ]

    def _inject_start_script(self) -> None:
        """Write the start script and ready marker once the container's mapped port is known."""
        d = self.DESCRIPTOR
        if self._start_script_command is None:
            return
        if self._wrapper_needs_base_url and d.base_url_env is not None:
            script = start_script(d.base_url_env, self.get_endpoint(), self._start_script_command)
        else:
            command = " ".join(shlex.quote(arg) for arg in self._start_script_command)
            script = f"#!/bin/sh\nexec {command}\n"
        for file in self._active_config_files():
            path = PurePosixPath(file.path)
            if not path.is_absolute() or ".." in path.parts or path.name in {"", "/"}:
                raise ValueError("Inline configuration needs an absolute container file path")
            content = file.content.encode("utf-8")
            archive = io.BytesIO()
            with tarfile.open(fileobj=archive, mode="w") as tar:
                info = tarfile.TarInfo(name=str(path).lstrip("/"))
                info.size = len(content)
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(content))
            self.get_wrapped_container().put_archive("/", archive.getvalue())
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            for name, content, mode in (
                (_START_SCRIPT_NAME, script.encode("utf-8"), 0o755),
                (_START_SCRIPT_READY_NAME, b"", 0o644),
            ):
                info = tarfile.TarInfo(name=name)
                info.size = len(content)
                info.mode = mode
                tar.addfile(info, io.BytesIO(content))
        self.get_wrapped_container().put_archive("/tmp", buf.getvalue())

    def needs_https_wait(self) -> bool:
        """Whether :meth:`start` also waits for HTTPS on the health path: while TLS is enabled.

        With TLS on, the emulator's port answers plain HTTP a few hundred milliseconds before
        it completes TLS handshakes, so the HTTP wait alone would hand out a container whose
        HTTPS endpoint still drops connections.
        """
        return self.DESCRIPTOR.tls_enabled(self.env)

    def _wait_for_https(self) -> None:
        """Poll the health path over HTTPS until it answers 200; the certificate is not checked."""
        url = "https" + self.get_endpoint()[len("http") :] + self.control_plane_paths().health
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        deadline = time.monotonic() + self.STARTUP_TIMEOUT
        while True:
            try:
                with urllib.request.urlopen(url, timeout=5, context=context) as resp:
                    if resp.status == 200:
                        return
                    last: object = f"HTTP {resp.status}"
            except (urllib.error.URLError, OSError) as exc:
                last = exc
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"HTTPS endpoint not ready within {self.STARTUP_TIMEOUT} seconds: "
                    f"{url} ({last})"
                )
            time.sleep(0.1)

    def stop(self, force: bool = True, delete_volume: bool = True) -> None:
        """Stop the emulator, then remove the sibling containers it spawned.

        Floci manages the siblings (those labelled with this container's resource namespace) and
        the testcontainers reaper does not track them, so without this they outlive the run; a
        leaked one with a fixed host port, such as the AWS ECR registry, blocks the next run.
        Containers sharing a namespace set with :meth:`with_resource_namespace` lose their
        siblings too.
        """
        namespace = self.env.get(self.DESCRIPTOR.resource_namespace_env)
        try:
            super().stop(force=force, delete_volume=delete_volume)
        finally:
            try:
                if namespace:
                    _remove_siblings(namespace)
            finally:
                if self._dedicated_network_created and self._dedicated_network_object is not None:
                    try:
                        self._dedicated_network_object.remove()
                    except NotFound:
                        pass
                    self._dedicated_network_created = False

    def _set_host_settings(self) -> None:
        """Point every unset host setting of an enabled service at the Docker host.

        Without it Floci advertises sibling containers' bridge addresses (e.g. RDS endpoints),
        which only a Linux host can reach. Inside a container the bridge address is the
        reachable one, so nothing is set there.
        """
        d = self.DESCRIPTOR
        missing = [
            d.service_env(hs.token, hs.setting)
            for hs in d.host_settings
            if d.service_env(hs.token, hs.setting) not in self.env
            and d.service_enabled(self.env, hs.token)
        ]
        if not missing:
            return
        client = self.get_docker_client()
        if client.get_connection_mode() != ConnectionMode.docker_host:
            return
        host = client.host()
        for key in missing:
            self.with_env(key, host)

    def reset(self) -> None:
        """Wipe all emulator state (buckets, queues, tables, ...) without restarting.

        Any 2xx is success: the contract answers 200, older floci-az images 204.
        """
        if self.control_plane_paths().reset is None:
            raise NotImplementedError(f"the {self.DESCRIPTOR.name} emulator has no state reset")
        status, body, url, headers = self._control_call("reset", "POST")
        if not 200 <= status < 300:
            raise StateResetError(url, status, body, headers)

    def get_tls_certificate(self) -> str:
        """The PEM certificate clients must trust for the HTTPS endpoint.

        Raises ``RuntimeError`` when the emulator has none: TLS is not enabled, or the image
        predates the certificate endpoint (floci-oci before the ``/_floci`` contract).
        """
        if self._tls_cert_falls_back() and not self.DESCRIPTOR.tls_enabled(self.env):
            # Older aws serves the CA at ca.pem even with TLS off; without TLS there is no
            # HTTPS endpoint to trust, so do not ask (as the Java module does).
            raise RuntimeError("TLS certificate not available: TLS is not enabled")
        if self.control_plane_paths().tls_cert is None:
            raise RuntimeError(
                f"TLS certificate not available: this {self.DESCRIPTOR.emulator_name} image "
                "has no certificate endpoint"
            )
        status, body, _, _ = self._control_call("tls_cert", "GET")
        if status != 200:
            raise RuntimeError(f"TLS certificate not available (HTTP {status})")
        return body.decode()

    # ------------------------------------------------------------------
    # Control plane
    # ------------------------------------------------------------------

    def uses_legacy_control_plane(self) -> bool:
        """Whether the running image predates the ``/_floci`` contract (decided once per start)."""
        if self._legacy_control_plane is None:
            self._detect_control_plane()
        return bool(self._legacy_control_plane)

    def control_plane_paths(self) -> ControlPlanePaths:
        """The control-plane paths this container calls: the contract, or its cloud's legacy."""
        return self.DESCRIPTOR.control_plane(self.uses_legacy_control_plane())

    def _detect_control_plane(self) -> None:
        """Decide contract or legacy with one health request, when no wait has decided it.

        Only an answer decides; with no answer the call goes to the contract and the next
        control call asks again.
        """
        status, body = _get(self.get_endpoint() + self.DESCRIPTOR.health_path)
        self._observe_health(status, body)
        if status is not None and self._legacy_control_plane is None:
            self._legacy_control_plane = False

    def _control_call(
        self, purpose: str, method: str
    ) -> tuple[int, bytes, str, email.message.Message]:
        """Call one control path (``reset`` or ``tls_cert``): its status, body, URL and headers.

        On a cloud whose older images serve the contract health path too (aws, az), health
        cannot tell the generations apart, so the choice is made per path: a 404 on the
        contract path retries the path's legacy entry, which is kept only if it answers
        something other than 404. The choice is recorded once per container for that path.
        404 bodies are never read for this.
        """
        d = self.DESCRIPTOR
        path = self._path_choices.get(purpose) or getattr(self.control_plane_paths(), purpose)
        url = self.get_endpoint() + path
        status, body, headers = _request(url, method)
        if purpose in self._path_choices or not self._per_path_fallback():
            return status, body, url, headers
        legacy_path = getattr(d.legacy, purpose, None)
        if status != 404:
            self._path_choices[purpose] = path
        elif legacy_path is not None and legacy_path != path:
            legacy_url = self.get_endpoint() + legacy_path
            legacy_status, legacy_body, legacy_headers = _request(legacy_url, method)
            if legacy_status != 404:
                logger.info(
                    "%s answered 404 on %s: an image older than the /_floci contract, using %s",
                    d.emulator_name,
                    path,
                    legacy_path,
                )
                self._path_choices[purpose] = legacy_path
                return legacy_status, legacy_body, legacy_url, legacy_headers
        return status, body, url, headers

    def _tls_cert_falls_back(self) -> bool:
        """Whether the TLS certificate path falls back per path (aws: to ``/_floci/ca.pem``)."""
        d = self.DESCRIPTOR
        return (
            self._per_path_fallback()
            and d.legacy is not None
            and d.legacy.tls_cert not in (None, d.tls_cert_path)
        )

    def _per_path_fallback(self) -> bool:
        """Whether legacy paths are chosen per path: the cloud's older health is the contract's."""
        d = self.DESCRIPTOR
        return (
            d.legacy is not None
            and d.legacy.health == d.health_path
            and not self._legacy_control_plane
        )

    def _observe_health(self, status: int | None, body: bytes) -> bool:
        """Record what a health answer says about the image; ``True`` once it is ready.

        A 404 from the contract path marks an image older than the contract where the cloud's
        legacy health path differs (gcp, oci), and so does a 503
        without a Floci ``status`` when the legacy health path answers. Any other answer means
        the contract; a 503 ``DOWN``, a 401 or no answer while the container starts mean
        not ready yet, and no answer decides nothing. A 404 from the legacy path
        keeps the wait retrying there, and so does a 404 where older images serve the contract
        health path too (aws, az): it says nothing about the generation. A ``cloud`` naming
        another emulator fails at once.
        """
        d = self.DESCRIPTOR
        if status == 404:
            if (
                self._legacy_control_plane is None
                and d.legacy is not None
                and d.legacy.health != d.health_path
            ):
                logger.info(
                    "%s answered 404 on %s: an image older than the /_floci contract, "
                    "using its legacy paths",
                    d.emulator_name,
                    d.health_path,
                )
                self._legacy_control_plane = True
            return False
        if status is None:
            return False
        if status == 503 and self._legacy_control_plane is None and not _is_floci_status(body):
            self._check_legacy_health()
            return False
        cloud = _health_cloud(body)
        if cloud is not None and cloud != d.name:
            raise RuntimeError(
                f"port {d.port} answered as {emulator_name(cloud)}, "
                f"expected {d.emulator_name} ({d.name})"
            )
        if status != 200:
            return False
        if self._legacy_control_plane is None:
            self._legacy_control_plane = False
        return True

    def _check_legacy_health(self) -> None:
        """A 503 without a Floci ``status`` settles nothing: ask the legacy health path.

        An older gcp with GCS disabled answers ``/_floci/health`` with a Google 503. Where the
        legacy health path differs (gcp, oci) and answers something other than 404, the image
        predates the contract and the container switches to its legacy paths.
        """
        d = self.DESCRIPTOR
        if d.legacy is None or d.legacy.health == d.health_path:
            return
        status, _ = _get(self.get_endpoint() + d.legacy.health)
        if status is not None and status != 404:
            logger.info(
                "%s answered %s with a non-Floci 503 and %s with %s: an image older than the "
                "/_floci contract, using its legacy paths",
                d.emulator_name,
                d.health_path,
                d.legacy.health,
                status,
            )
            self._legacy_control_plane = True

    def _probe_init(self, timeout: float = 2) -> tuple[bool, str, int | None, bytes]:
        """Wait for completed.ready, retaining the declared old-image init fallback."""
        d = self.DESCRIPTOR
        path = self._readiness_init_path
        if path is None:
            path = d.control_plane(bool(self._legacy_control_plane)).init
        if not path:
            return True, "", 200, b""
        url = self.get_endpoint() + path
        status, body = _get(url, timeout=min(2, timeout))
        if status == 404:
            if (
                self._readiness_init_path is None
                and not self._legacy_control_plane
                and d.legacy is not None
                and d.legacy.health == d.health_path
                and d.legacy.init != path
            ):
                self._readiness_init_path = d.legacy.init or ""
                return not self._readiness_init_path, url, status, body
        elif status is not None:
            self._readiness_init_path = path
        if status == 200:
            try:
                answer = json.loads(body)
                completed = answer.get("completed") if isinstance(answer, dict) else None
                if isinstance(completed, dict) and completed.get("ready") is True:
                    return True, url, status, body
            except (ValueError, UnicodeDecodeError):
                pass
        return False, url, status, body

    def _wait_for_control_plane(self, timeout: float, poll_interval: float) -> None:
        """Wait for health and completed startup hooks, detecting pre-contract images."""
        deadline = time.monotonic() + timeout
        pending_init: tuple[str, int | None, bytes] | None = None
        while True:
            path = self.DESCRIPTOR.control_plane(bool(self._legacy_control_plane)).health
            url = self.get_endpoint() + path
            status, body = _get(url)
            healthy = self._observe_health(status, body)
            remaining = deadline - time.monotonic()
            if healthy and remaining > 0:
                ready, init_url, init_status, init_body = self._probe_init(remaining)
                if ready and time.monotonic() < deadline:
                    return
                pending_init = init_url, init_status, init_body
                url, status, body = pending_init
            if time.monotonic() >= deadline:
                if healthy and pending_init is not None:
                    url, status, body = pending_init
                last = "no answer" if status is None else f"HTTP {status}"
                if not url.endswith(path):
                    last += f"; {body[:500].decode(errors='replace')}"
                raise TimeoutError(
                    f"{self.DESCRIPTOR.emulator_name} not ready within {timeout:g} seconds: "
                    f"{url} ({last})"
                )
            time.sleep(min(poll_interval, max(0, deadline - time.monotonic())))

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------

    def get_endpoint(self) -> str:
        """Base URL of the emulator, e.g. ``http://localhost:32768``."""
        host = self.get_container_host_ip()
        port = self.get_exposed_port(self.DESCRIPTOR.port)
        return f"http://{host}:{port}"

    def get_dedicated_network_name(self) -> str | None:
        return self._dedicated_network

    def get_resource_namespace(self) -> str:
        return self.env[self.DESCRIPTOR.resource_namespace_env]

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def with_service_config(self: _C, config: ServiceConfig) -> _C:
        """Apply a service config: its env vars, and its ports if it exposes any.

        A config replaces the earlier one of its type: an env var the earlier one wrote and
        this one does not is dropped, back to the cloud's default if it has one. A variable
        set to something else with :meth:`with_env` in between is yours and stays.
        """
        self._reconcile_file_paths()
        for canonical in ENVIRONMENT_ALIASES:
            self._reconcile_alias(canonical)
        written: dict[str, str] = {}
        self._recording = written
        try:
            config.apply_to(self)
        finally:
            self._recording = None
        defaults = self.DESCRIPTOR.default_env
        for key, value in self._config_env.get(type(config), {}).items():
            if (
                key in written
                or self.env.get(key) != value
                or canonical_environment_key(key) in self._explicit_aliases
                or key in self._explicit_file_paths
            ):
                continue
            if key in defaults:
                self.env[key] = defaults[key]
            else:
                del self.env[key]
            # A path this config no longer writes is no longer generated: a later raw
            # assignment of the same value belongs to the caller.
            self._written_file_paths.pop(key, None)
        self._config_env[type(config)] = written
        file_provider = getattr(config, "container_files", None)
        self._config_files[type(config)] = list(file_provider()) if file_provider else []
        for canonical in ENVIRONMENT_ALIASES:
            self._remember_alias(canonical)
        self._service_configs[type(config)] = config
        self._refresh_config_ports()
        return self

    def with_exposed_ports(self: _C, *ports: int | str) -> _C:
        if self._recording_ports is not None:
            self._recording_ports.update(str(port).removesuffix("/tcp") for port in ports)
            return self
        self._explicit_ports.update(str(port).removesuffix("/tcp") for port in ports)
        super().with_exposed_ports(*(str(port).removesuffix("/tcp") for port in ports))
        return self

    def with_bind_ports(self: _C, container: int | str, host: int | str | None = None) -> _C:
        port = str(container)
        if isinstance(host, str) and "/" in host:
            host_port, _, protocol = host.partition("/")
            try:
                host = int(host_port)
            except ValueError:
                raise APIError(f"Host port '{host_port}' is not an integer.") from None
            _, separator, container_protocol = port.partition("/")
            if separator and container_protocol != protocol:
                raise APIError("Container protocol does not match host protocol")
            if not separator and protocol:
                port = f"{port}/{protocol}"
        port = port.removesuffix("/tcp")
        super().with_bind_ports(port, host)
        self._explicit_ports.add(port)
        return self

    def _refresh_config_ports(self) -> None:
        wanted: set[str] = set()
        self._recording_ports = wanted
        try:
            for config in self._service_configs.values():
                enabled_key = next(
                    (
                        key
                        for key in self._config_env.get(type(config), {})
                        if key.endswith("_ENABLED")
                    ),
                    None,
                )
                if enabled_key and self.env.get(enabled_key, "true").lower() == "false":
                    continue
                apply_ports = getattr(config, "apply_exposed_ports", None)
                if apply_ports is not None:
                    apply_ports(self)
        finally:
            self._recording_ports = None
        for port in self._managed_ports - wanted:
            if port not in self._explicit_ports and self.ports.get(port) is None:
                self.ports.pop(port, None)
        for port in wanted:
            if port not in self.ports:
                super().with_exposed_ports(port)
        self._managed_ports = wanted

    def with_env(self: _C, key: str, value: str) -> _C:
        self._set_env(
            key, value, explicit=self._recording is None and self._recording_ports is None
        )
        if self._recording is None and self._recording_ports is None:
            self._refresh_config_ports()
        return self

    def with_envs(self: _C, **variables: str) -> _C:
        """Apply caller settings atomically with respect to network validation."""
        normalized = compatible_environment(variables)
        for key, value in normalized.items():
            self._validate_network_value(canonical_environment_key(key), value)
        for key, value in normalized.items():
            self.with_env(key, value)
        return self

    def _validate_network_value(self, key: str, value: str) -> None:
        if (
            self._dedicated_network is not None
            and key == canonical_environment_key(self.DESCRIPTOR.network_env)
            and value != self._dedicated_network
        ):
            raise ValueError("Docker network setting conflicts with the dedicated network")

    def _validate_dedicated_network(self) -> None:
        if self._dedicated_network is None:
            return
        canonical = canonical_environment_key(self.DESCRIPTOR.network_env)
        for key in (canonical, ENVIRONMENT_ALIASES.get(canonical, canonical)):
            if self.env.get(key) != self._dedicated_network:
                raise ValueError("Docker network setting conflicts with the dedicated network")
        if self._network is not self._dedicated_network_object:
            raise ValueError("Attached network conflicts with the dedicated network")
        if (
            self._dedicated_network_object is not None
            and self._dedicated_network_object.name != self._dedicated_network
        ):
            raise ValueError("Physical network name conflicts with the dedicated network")

    def _remember_alias(self, canonical: str) -> None:
        for name in (canonical, ENVIRONMENT_ALIASES[canonical]):
            value = self.env.get(name)
            if value is None:
                self._written_aliases.pop(name, None)
            else:
                self._written_aliases[name] = value

    def _reconcile_alias(self, canonical: str, *, synchronize: bool = True) -> None:
        legacy = ENVIRONMENT_ALIASES[canonical]
        canonical_value = self.env.get(canonical)
        legacy_value = self.env.get(legacy)
        if canonical_value is None and legacy_value is None:
            self._explicit_aliases.pop(canonical, None)
            self._remember_alias(canonical)
            return
        if canonical_value is not None and canonical_value != self._written_aliases.get(canonical):
            value = canonical_value
        elif legacy_value is not None and legacy_value != self._written_aliases.get(legacy):
            value = legacy_value
        else:
            return
        if synchronize:
            self._validate_network_value(canonical, value)
        self._explicit_aliases[canonical] = value
        if synchronize:
            super().with_env(canonical, value)
            super().with_env(legacy, value)
            self._remember_alias(canonical)

    def _file_environment_keys(self) -> set[str]:
        return {
            self.DESCRIPTOR.env_prefix + "SERVICES_COMPUTE_IMAGE_CATALOG_PATH",
            self.DESCRIPTOR.env_prefix + "SERVICES_EC2_IMAGE_CATALOG_PATH",
            self.DESCRIPTOR.env_prefix + "SERVICES_STEPFUNCTIONS_MOCK_CONFIG_FILE",
            self.DESCRIPTOR.env_prefix + "SERVICES_ENTRA_SEED_FILE",
            self.DESCRIPTOR.env_prefix + "SERVICES_SERVICE_BUS_TOPOLOGY_FILE",
        }

    def _reconcile_file_paths(self) -> None:
        for key in self._file_environment_keys():
            value = self.env.get(key)
            if value is None:
                self._explicit_file_paths.pop(key, None)
                self._written_file_paths.pop(key, None)
            elif value != self._written_file_paths.get(key):
                self._explicit_file_paths[key] = value

    def _active_config_files(self) -> list[ConfigFile]:
        self._reconcile_file_paths()
        return [
            file
            for files in self._config_files.values()
            for file in files
            if self.env.get(file.environment_key) == file.path
            and file.environment_key not in self._explicit_file_paths
        ]

    def _set_env(self: _C, key: str, value: str, *, explicit: bool) -> _C:
        canonical = canonical_environment_key(key)
        if key in self._file_environment_keys():
            if explicit:
                self._explicit_file_paths[key] = value
            else:
                value = self._explicit_file_paths.get(key, value)
                self._written_file_paths[key] = value
        if explicit:
            self._validate_network_value(canonical, value)
        if canonical in ENVIRONMENT_ALIASES:
            self._reconcile_alias(canonical, synchronize=not explicit)
        if canonical in ENVIRONMENT_ALIASES and not explicit:
            value = self._explicit_aliases.get(canonical, value)
        self._validate_network_value(canonical, value)
        if canonical in ENVIRONMENT_ALIASES and explicit:
            self._explicit_aliases[canonical] = value
        for name, setting in compatible_environment({canonical: value}).items():
            super().with_env(name, setting)
            if self._recording is not None:
                self._recording[name] = setting
        if canonical in ENVIRONMENT_ALIASES:
            self._remember_alias(canonical)
        return self

    def with_docker_socket(self: _C, enabled: bool) -> _C:
        """Force the host Docker socket on or off, overriding detection.

        By default it is mounted only while an enabled, non-mocked service spawns sibling
        containers. Pass ``False`` on hosts where the socket cannot be mounted (rootless
        Podman with SELinux, some CI sandboxes), ``True`` to always mount it.
        This manages only the automatic mount; explicit caller volume mappings are kept.
        """
        self._docker_socket = enabled
        return self

    def needs_docker_socket(self) -> bool:
        """Whether :meth:`start` mounts the host Docker socket, from the env as it is now."""
        if self._docker_socket is not None:
            return self._docker_socket
        return self.DESCRIPTOR.docker_socket_required(self.env)

    def with_dedicated_network(self: _C) -> _C:
        """Create an isolated network; conflicting explicit network settings are rejected."""
        if self._dedicated_network is not None:
            self._validate_dedicated_network()
            return self
        canonical = canonical_environment_key(self.DESCRIPTOR.network_env)
        if any(
            key in self.env for key in (canonical, ENVIRONMENT_ALIASES.get(canonical, canonical))
        ):
            raise ValueError(
                "Explicit Docker network settings conflict with creating a dedicated network"
            )
        network_name = f"floci-{uuid.uuid4().hex[:8]}"
        network = Network()
        network.name = network_name
        self.with_network(network)
        self._dedicated_network = network_name
        self._dedicated_network_object = network
        self._set_env(self.DESCRIPTOR.network_env, network_name, explicit=False)
        return self

    def with_resource_namespace(self: _C, namespace: str) -> _C:
        """Override the generated namespace that prefixes sibling container names."""
        self.with_env(self.DESCRIPTOR.resource_namespace_env, namespace)
        return self

    def with_log_level(self: _C, level: str) -> _C:
        """Set the emulator log level (e.g. DEBUG, INFO, WARN, ERROR)."""
        self.with_env(self.DESCRIPTOR.log_level_env, level)
        return self


class _ControlPlaneWait(WaitStrategy):
    """The readiness wait of every Floci container: health on the contract, with fallback."""

    def __init__(self, container: FlociBaseContainer) -> None:
        super().__init__()
        self._container = container

    def wait_until_ready(self, container: WaitStrategyTarget) -> None:
        # start() installs this strategy for every wrapped start; release the script gate
        # before polling health or Floci cannot reach the readiness check.
        self._container._inject_start_script()
        self._container._wait_for_control_plane(self._startup_timeout, self._poll_interval)


def _request(
    url: str, method: str = "GET", timeout: float = 30
) -> tuple[int, bytes, email.message.Message]:
    """One request: status, body and headers of any HTTP answer; no answer raises ``URLError``."""
    request = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            status: int = resp.status
            return status, resp.read(), resp.headers
    except urllib.error.HTTPError as exc:
        headers = exc.headers if exc.headers is not None else email.message.Message()
        try:
            return exc.code, exc.read(), headers
        except OSError:
            return exc.code, b"", headers


def _get(url: str, timeout: float = 2) -> tuple[int | None, bytes]:
    """GET ``url`` once: the status and body, or ``None`` and no body when nothing answered."""
    try:
        status, body, _ = _request(url, timeout=timeout)
        return status, body
    except (urllib.error.URLError, OSError) as exc:
        logger.debug("health request failed: %s", exc)
        return None, b""


class StateResetError(urllib.error.HTTPError):
    """A state reset answered something other than 2xx; an ``HTTPError``, as it always was.

    It carries what the emulator answered: :attr:`code`, :attr:`headers`, and the body through
    :meth:`read`, as the ``HTTPError`` raised by ``urlopen`` did.
    """

    def __init__(
        self,
        url: str,
        code: int,
        body: bytes = b"",
        headers: email.message.Message | None = None,
    ) -> None:
        super().__init__(
            url,
            code,
            f"state reset failed with HTTP {code}",
            headers if headers is not None else email.message.Message(),
            io.BytesIO(body),
        )

    def __str__(self) -> str:
        return str(self.msg)


def _is_floci_status(body: bytes) -> bool:
    """Whether a health body carries a Floci ``status`` (``UP`` or ``DOWN``)."""
    try:
        parsed = json.loads(body)
    except ValueError:
        return False
    return isinstance(parsed, dict) and parsed.get("status") in ("UP", "DOWN")


def _health_cloud(body: bytes) -> str | None:
    """The ``cloud`` a JSON health body names, or ``None`` (older images, or not JSON)."""
    try:
        parsed = json.loads(body)
    except ValueError:
        return None
    cloud = parsed.get("cloud") if isinstance(parsed, dict) else None
    return cloud if isinstance(cloud, str) else None


def _remove_siblings(namespace: str) -> None:
    """Remove every container labelled with ``namespace``; teardown never fails over leftovers."""
    try:
        client = DockerClient().client
        try:
            for sibling in client.containers.list(
                all=True, filters={"label": f"{NAMESPACE_LABEL}={namespace}"}
            ):
                try:
                    sibling.remove(force=True, v=True)
                except Exception:  # noqa: BLE001 - already gone, or removed concurrently
                    pass
        finally:
            client.close()
    except Exception as exc:  # noqa: BLE001 - best effort during teardown
        logger.debug("could not remove Floci sibling containers: %s", exc)
