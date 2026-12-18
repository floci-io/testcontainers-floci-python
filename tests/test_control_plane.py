"""The /_floci control plane and its legacy fallback.

The unit tests run every cloud's container against a stub HTTP server, no Docker. The
integration tests start each cloud twice: on its contract image and on its pre-contract one.
"""

from __future__ import annotations

import json
import threading
import urllib.error
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from floci.aws import FlociContainer
from floci.aws.config import TlsConfig as AwsTlsConfig
from floci.az import FlociAzContainer
from floci.az.config import TlsConfig as AzTlsConfig
from floci.core import CloudDescriptor, FlociBaseContainer, StateResetError
from floci.gcp import FlociGcpContainer
from floci.gcp.config import TlsConfig as GcpTlsConfig
from floci.oci import FlociOciContainer
from floci.oci.config import TlsConfig as OciTlsConfig
from tests.https import https_status
from tests.images import (
    AZ_TEST_IMAGE,
    GCP_TEST_IMAGE,
    LEGACY_AZ_TEST_IMAGE,
    LEGACY_GCP_TEST_IMAGE,
    LEGACY_OCI_TEST_IMAGE,
    LEGACY_TEST_IMAGE,
    OCI_TEST_IMAGE,
    TEST_IMAGE,
)

PEM = "-----BEGIN CERTIFICATE-----\nstub\n-----END CERTIFICATE-----\n"

Reply = tuple[int, Any]
"""Status and body: a dict or list is sent as JSON, a str as text, ``None`` as nothing."""


class Stub:
    """An HTTP server answering from a route table and recording every request."""

    def __init__(self) -> None:
        self.routes: dict[tuple[str, str], list[Reply]] = {
            ("GET", path): [(200, {"completed": {"ready": True}})]
            for path in ("/_floci/init", "/_floci-gcp/init", "/_floci-oci/init")
        }
        self.requests: list[tuple[str, str]] = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def _reply(self) -> None:
                stub.requests.append((self.command, self.path))
                # Replies are served in order, the last one repeating; unknown paths answer 404.
                replies = stub.routes.get((self.command, self.path)) or [(404, None)]
                status, body = replies.pop(0) if len(replies) > 1 else replies[0]
                data = b""
                content_type = "text/plain"
                if isinstance(body, (dict, list)):
                    data, content_type = json.dumps(body).encode(), "application/json"
                elif isinstance(body, str):
                    data = body.encode()
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = _reply
            do_POST = _reply

            def log_message(self, format: str, *args: Any) -> None:
                return None

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.endpoint = f"http://127.0.0.1:{self.server.server_address[1]}"

    def on(self, method: str, path: str, *replies: Reply) -> Stub:
        self.routes[(method, path)] = list(replies)
        return self

    def paths(self) -> list[str]:
        return [path for _, path in self.requests]


@pytest.fixture
def stub() -> Iterator[Stub]:
    server = Stub()
    thread = threading.Thread(target=server.server.serve_forever, args=(0.01,), daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.server.shutdown()
        server.server.server_close()


def attach(container: FlociBaseContainer, stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(container, "get_endpoint", lambda: stub.endpoint)


def wait(container: FlociBaseContainer, timeout: float = 5) -> None:
    container._wait_for_control_plane(timeout, 0.01)


CONTAINERS: dict[str, type[FlociBaseContainer]] = {
    "aws": FlociContainer,
    "az": FlociAzContainer,
    "gcp": FlociGcpContainer,
    "oci": FlociOciContainer,
}


def up(cloud: str | None) -> dict[str, Any]:
    body: dict[str, Any] = {"status": "UP", "version": "1.0.0", "services": {}}
    if cloud is not None:
        body["cloud"] = cloud
    return body


# --- contract images ------------------------------------------------------------------------


@pytest.mark.parametrize("cloud", sorted(CONTAINERS))
def test_a_contract_image_gets_no_legacy_request(
    cloud: str, stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up(cloud)))
    stub.on("POST", "/_floci/state/reset", (200, {"status": "OK"}))
    stub.on("GET", "/_floci/tls-cert", (200, PEM))
    c = CONTAINERS[cloud]().with_env(
        f"{CONTAINERS[cloud].DESCRIPTOR.env_prefix}TLS_ENABLED", "true"
    )
    attach(c, stub, monkeypatch)

    wait(c)
    c.reset()
    pem = c.get_tls_certificate()

    assert not c.uses_legacy_control_plane()
    assert pem == PEM
    assert stub.requests == [
        ("GET", "/_floci/health"),
        ("GET", "/_floci/init"),
        ("POST", "/_floci/state/reset"),
        ("GET", "/_floci/tls-cert"),
    ]


@pytest.mark.parametrize("status", [503, 401, 500])
def test_any_answer_but_404_means_the_contract(
    status: int, stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 503 DOWN, 401 from OCI signature enforcement, ...: not ready yet, but on the contract.
    stub.on("GET", "/_floci/health", (status, {"status": "DOWN", "cloud": "gcp"}), (200, up("gcp")))
    c = FlociGcpContainer()
    attach(c, stub, monkeypatch)

    wait(c)

    assert not c.uses_legacy_control_plane()
    assert stub.paths() == ["/_floci/health", "/_floci/health", "/_floci/init"]


def test_down_is_not_ready(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    down = {"status": "DOWN", "cloud": "az", "problems": {"cosmos": "sidecar failed"}}
    stub.on("GET", "/_floci/health", (503, down))
    c = FlociAzContainer()
    attach(c, stub, monkeypatch)

    with pytest.raises(TimeoutError, match=r"floci-az not ready .*/_floci/health \(HTTP 503\)"):
        wait(c, timeout=0.2)
    assert set(stub.paths()) == {"/_floci/health"}


def test_no_answer_while_starting_keeps_the_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    c = FlociGcpContainer()
    monkeypatch.setattr(c, "get_endpoint", lambda: "http://127.0.0.1:9")  # nothing listens

    with pytest.raises(TimeoutError, match=r"/_floci/health \(no answer\)"):
        wait(c, timeout=0.1)
    assert c._legacy_control_plane is None


def test_a_mismatched_cloud_fails_at_once(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    stub.on("GET", "/_floci/health", (200, up("az")))
    c = FlociContainer()
    attach(c, stub, monkeypatch)

    with pytest.raises(
        RuntimeError, match=r"^port 4566 answered as floci-az, expected floci \(aws\)$"
    ):
        wait(c)
    assert stub.paths() == ["/_floci/health"]


def test_a_mismatched_cloud_fails_while_down(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    stub.on("GET", "/_floci/health", (503, {"status": "DOWN", "cloud": "aws"}))
    c = FlociOciContainer()
    attach(c, stub, monkeypatch)

    with pytest.raises(
        RuntimeError, match=r"port 4599 answered as floci, expected floci-oci \(oci\)"
    ):
        wait(c)


def test_reset_accepts_any_2xx(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    stub.on("GET", "/_floci/health", (200, up("oci")))
    stub.on("POST", "/_floci/state/reset", (202, None))
    c = FlociOciContainer()
    attach(c, stub, monkeypatch)
    wait(c)

    c.reset()


def test_tls_certificate_not_available_with_tls_off(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("az")))
    stub.on("GET", "/_floci/tls-cert", (404, {"tlsEnabled": False, "error": "TLS is not enabled"}))
    c = FlociAzContainer()
    attach(c, stub, monkeypatch)
    wait(c)

    with pytest.raises(RuntimeError, match=r"TLS certificate not available \(HTTP 404\)"):
        c.get_tls_certificate()
    # A 404 after the wait decided says nothing about the image.
    assert not c.uses_legacy_control_plane()
    assert stub.paths() == ["/_floci/health", "/_floci/init", "/_floci/tls-cert"]


# --- pre-contract images --------------------------------------------------------------------


def test_404_switches_gcp_to_its_legacy_paths_and_stays(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Older floci-gcp routes /_floci/* into GCS and answers "bucket not found", still a 404.
    stub.on("GET", "/_floci-gcp/health", (404, None), (404, None), (200, {"services": {}}))
    stub.on("POST", "/_floci-gcp/state/reset", (200, {"status": "OK"}))
    stub.on("GET", "/_floci-gcp/tls-cert", (200, PEM))
    c = FlociGcpContainer()
    attach(c, stub, monkeypatch)

    wait(c)
    c.reset()
    pem = c.get_tls_certificate()

    assert c.uses_legacy_control_plane()
    assert pem == PEM
    # One contract probe; a 404 from the legacy path retries there, never back on /_floci.
    assert stub.paths() == [
        "/_floci/health",
        "/_floci-gcp/health",
        "/_floci-gcp/health",
        "/_floci-gcp/health",
        "/_floci-gcp/init",
        "/_floci-gcp/state/reset",
        "/_floci-gcp/tls-cert",
    ]


def test_404_switches_oci_to_its_legacy_paths(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    stub.on("GET", "/_floci-oci/health", (200, {"version": "0.5.0"}))
    stub.on("POST", "/_floci-oci/state/reset", (200, {"status": "OK"}))
    c = FlociOciContainer()
    attach(c, stub, monkeypatch)

    wait(c)
    c.reset()
    with pytest.raises(RuntimeError, match="this floci-oci image has no certificate endpoint"):
        c.get_tls_certificate()

    assert c.uses_legacy_control_plane()
    assert stub.paths() == [
        "/_floci/health",
        "/_floci-oci/health",
        "/_floci-oci/init",
        "/_floci-oci/state/reset",
    ]


def test_older_az_resets_on_admin_with_204(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    # Older floci-az serves /_floci/health, so health cannot tell; reset only at /_admin/reset.
    stub.on("GET", "/_floci/health", (200, {"status": "UP", "version": "0.15.0"}))
    stub.on("POST", "/_admin/reset", (204, None))
    stub.on("GET", "/_floci/tls-cert", (200, PEM))
    c = FlociAzContainer()
    attach(c, stub, monkeypatch)

    wait(c)
    c.reset()
    c.reset()
    pem = c.get_tls_certificate()

    assert not c.uses_legacy_control_plane()
    assert pem == PEM
    # The 404 on the contract reset is tried once; the choice holds for the container.
    assert stub.requests == [
        ("GET", "/_floci/health"),
        ("GET", "/_floci/init"),
        ("POST", "/_floci/state/reset"),
        ("POST", "/_admin/reset"),
        ("POST", "/_admin/reset"),
        ("GET", "/_floci/tls-cert"),
    ]


def test_older_aws_reads_the_ca_bundle(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    stub.on("GET", "/_floci/health", (200, {"services": {}, "version": "2.3.0"}))
    stub.on("POST", "/_floci/state/reset", (200, {"status": "OK"}))
    stub.on("GET", "/_floci/ca.pem", (200, PEM))
    c = FlociContainer().with_tls_config(AwsTlsConfig(enabled=True))
    attach(c, stub, monkeypatch)

    wait(c)
    c.reset()

    assert c.get_tls_certificate() == PEM
    assert c.get_tls_certificate() == PEM
    assert stub.paths() == [
        "/_floci/health",
        "/_floci/init",
        "/_floci/state/reset",
        "/_floci/tls-cert",
        "/_floci/ca.pem",
        "/_floci/ca.pem",
    ]


def test_a_legacy_path_answering_404_is_not_kept(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("az")))
    c = FlociAzContainer()
    attach(c, stub, monkeypatch)
    wait(c)

    with pytest.raises(urllib.error.HTTPError, match=r"^state reset failed with HTTP 404$"):
        c.reset()
    with pytest.raises(urllib.error.HTTPError) as failed:
        c.reset()
    assert failed.value.code == 404
    # Neither answered, so nothing was recorded and each call tries both.
    assert stub.paths() == [
        "/_floci/health",
        "/_floci/init",
        "/_floci/state/reset",
        "/_admin/reset",
        "/_floci/state/reset",
        "/_admin/reset",
    ]


def test_a_failed_reset_keeps_the_emulators_answer(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("oci")))
    stub.on("POST", "/_floci/state/reset", (500, {"error": "reset failed: storage locked"}))
    c = FlociOciContainer()
    attach(c, stub, monkeypatch)
    wait(c)

    with pytest.raises(urllib.error.HTTPError) as failed:
        c.reset()

    assert isinstance(failed.value, StateResetError)
    assert str(failed.value) == "state reset failed with HTTP 500"
    assert failed.value.code == 500
    assert failed.value.headers["Content-Type"] == "application/json"
    assert json.loads(failed.value.read()) == {"error": "reset failed: storage locked"}


def test_a_failed_legacy_reset_keeps_the_legacy_answer(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("az")))
    stub.on("POST", "/_admin/reset", (500, "admin reset failed"))
    c = FlociAzContainer()
    attach(c, stub, monkeypatch)
    wait(c)

    with pytest.raises(StateResetError) as failed:
        c.reset()

    assert failed.value.code == 500
    assert failed.value.url.endswith("/_admin/reset")
    assert failed.value.read() == b"admin reset failed"


@pytest.mark.parametrize("cloud", ["aws", "az"])
def test_a_404_on_shared_health_does_not_mark_legacy(
    cloud: str, stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Older aws and az serve /_floci/health too, so a 404 there says nothing about the image.
    stub.on("GET", "/_floci/health", (404, None), (200, up(cloud)))
    c = CONTAINERS[cloud]()
    attach(c, stub, monkeypatch)

    wait(c)

    assert not c.uses_legacy_control_plane()
    assert stub.paths() == ["/_floci/health", "/_floci/health", "/_floci/init"]


def test_a_404_on_aws_health_keeps_the_tls_off_guard(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (404, None), (200, up("aws")))
    c = FlociContainer()
    attach(c, stub, monkeypatch)
    wait(c)

    with pytest.raises(RuntimeError, match=r"TLS is not enabled"):
        c.get_tls_certificate()
    assert stub.paths() == ["/_floci/health", "/_floci/health", "/_floci/init"]


def test_gcp_and_oci_never_fall_back_per_path(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    stub.on("GET", "/_floci/health", (200, up("gcp")))
    c = FlociGcpContainer()
    attach(c, stub, monkeypatch)
    wait(c)

    with pytest.raises(RuntimeError, match=r"HTTP 404"):
        c.get_tls_certificate()
    assert stub.paths() == ["/_floci/health", "/_floci/init", "/_floci/tls-cert"]


def test_without_legacy_paths_a_404_keeps_waiting_on_the_contract(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Custom(FlociBaseContainer):
        DESCRIPTOR = CloudDescriptor("x", "floci/x", 1, "FLOCI_X_", "/_floci/health", None, "LOG")

    stub.on("GET", "/_floci/health", (404, None), (200, {"services": {}}))
    c = Custom()
    attach(c, stub, monkeypatch)

    wait(c)

    assert not c.uses_legacy_control_plane()
    assert stub.paths() == ["/_floci/health", "/_floci/health", "/_floci/init"]
    with pytest.raises(NotImplementedError):
        c.reset()


def test_without_a_wait_the_first_call_detects_once(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("POST", "/_floci-gcp/state/reset", (200, {"status": "OK"}))
    c = FlociGcpContainer()
    attach(c, stub, monkeypatch)

    c.reset()
    c.reset()

    assert stub.paths() == [
        "/_floci/health",
        "/_floci-gcp/state/reset",
        "/_floci-gcp/state/reset",
    ]


def test_https_wait_uses_the_legacy_health_path(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    class _Ok:
        status = 200

        def __enter__(self) -> _Ok:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    c = FlociGcpContainer()
    c._legacy_control_plane = True
    monkeypatch.setattr(c, "get_endpoint", lambda: "http://localhost:32768")
    monkeypatch.setattr(
        "floci.core.container.urllib.request.urlopen",
        lambda url, timeout, context: calls.append(url) or _Ok(),
    )

    c._wait_for_https()

    assert calls == ["https://localhost:32768/_floci-gcp/health"]


# --- integration ----------------------------------------------------------------------------

TLS_CONFIGS: dict[str, Any] = {
    "aws": AwsTlsConfig,
    "az": AzTlsConfig,
    "gcp": GcpTlsConfig,
    "oci": OciTlsConfig,
}

CONTRACT_IMAGES = {
    "aws": TEST_IMAGE,
    "az": AZ_TEST_IMAGE,
    "gcp": GCP_TEST_IMAGE,
    "oci": OCI_TEST_IMAGE,
}

LEGACY_IMAGES = {
    "aws": LEGACY_TEST_IMAGE,
    "az": LEGACY_AZ_TEST_IMAGE,
    "gcp": LEGACY_GCP_TEST_IMAGE,
    "oci": LEGACY_OCI_TEST_IMAGE,
}


def start_reset_and_read_the_certificate(cloud: str, image: str, legacy: bool) -> None:
    container = CONTAINERS[cloud](image)
    container.with_service_config(TLS_CONFIGS[cloud](enabled=True))
    with container as floci:
        # Older aws and az answer the contract health, so they fall back per path instead.
        assert floci.uses_legacy_control_plane() is (legacy and cloud in ("gcp", "oci"))
        floci.reset()
        health = "https" + floci.get_endpoint()[len("http") :] + floci.control_plane_paths().health
        if cloud == "oci" and legacy:
            with pytest.raises(RuntimeError, match="no certificate endpoint"):
                floci.get_tls_certificate()
        else:
            assert "BEGIN CERTIFICATE" in floci.get_tls_certificate()
            assert https_status(health, floci.get_tls_certificate()) == 200


@pytest.mark.integration
@pytest.mark.parametrize("cloud", sorted(CONTAINERS))
def test_contract_image_starts_resets_and_serves_its_certificate(cloud: str) -> None:
    start_reset_and_read_the_certificate(cloud, CONTRACT_IMAGES[cloud], legacy=False)


@pytest.mark.integration
@pytest.mark.parametrize("cloud", sorted(CONTAINERS))
def test_pre_contract_image_falls_back_to_its_legacy_paths(cloud: str) -> None:
    start_reset_and_read_the_certificate(cloud, LEGACY_IMAGES[cloud], legacy=True)


def test_aws_with_tls_off_has_no_certificate_and_does_not_ask(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("aws")))
    stub.on("GET", "/_floci/ca.pem", (200, PEM))
    c = FlociContainer()
    attach(c, stub, monkeypatch)
    wait(c)

    with pytest.raises(RuntimeError, match="TLS is not enabled"):
        c.get_tls_certificate()
    assert stub.paths() == ["/_floci/health", "/_floci/init"]


def test_aws_with_tls_on_reads_the_contract_certificate(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("aws")))
    stub.on("GET", "/_floci/tls-cert", (200, PEM))
    c = FlociContainer().with_tls_config(AwsTlsConfig(enabled=True))
    attach(c, stub, monkeypatch)
    wait(c)

    assert c.get_tls_certificate() == PEM
    assert stub.paths() == ["/_floci/health", "/_floci/init", "/_floci/tls-cert"]


def test_a_non_floci_503_on_gcp_checks_the_legacy_health(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Older floci-gcp with GCS disabled answers /_floci/health with a Google 503.
    google = {"error": {"code": 503, "message": "Service gcs is disabled", "status": "UNAVAILABLE"}}
    stub.on("GET", "/_floci/health", (503, google))
    stub.on("GET", "/_floci-gcp/health", (200, {"services": {}}))
    stub.on("POST", "/_floci-gcp/state/reset", (200, {"status": "OK"}))
    c = FlociGcpContainer()
    attach(c, stub, monkeypatch)

    wait(c)
    c.reset()

    assert c.uses_legacy_control_plane()
    assert stub.paths() == [
        "/_floci/health",
        "/_floci-gcp/health",
        "/_floci-gcp/health",
        "/_floci-gcp/init",
        "/_floci-gcp/state/reset",
    ]


def test_a_non_floci_503_stays_on_the_contract_when_legacy_health_is_404(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (503, "busy"), (200, up("oci")))
    c = FlociOciContainer()
    attach(c, stub, monkeypatch)

    wait(c)

    assert not c.uses_legacy_control_plane()
    assert stub.paths() == [
        "/_floci/health",
        "/_floci-oci/health",
        "/_floci/health",
        "/_floci/init",
    ]


def test_a_non_floci_503_on_az_keeps_waiting(stub: Stub, monkeypatch: pytest.MonkeyPatch) -> None:
    stub.on("GET", "/_floci/health", (503, "busy"), (200, up("az")))
    c = FlociAzContainer()
    attach(c, stub, monkeypatch)

    wait(c)

    assert not c.uses_legacy_control_plane()
    assert stub.paths() == ["/_floci/health", "/_floci/health", "/_floci/init"]


@pytest.mark.parametrize("cloud", sorted(CONTAINERS))
def test_start_waits_for_completed_ready(
    cloud: str, stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up(cloud)))
    stub.on(
        "GET",
        "/_floci/init",
        (200, {"completed": {"ready": False}}),
        (200, {"completed": {"ready": True}}),
    )
    c = CONTAINERS[cloud]()
    attach(c, stub, monkeypatch)
    wait(c)
    assert stub.paths() == ["/_floci/health", "/_floci/init"] * 2


@pytest.mark.parametrize(
    "body",
    [
        "{",
        {},
        {"ready": True},
        {"completed": {"ready": "true"}},
        {"completed": {"ready": 1}},
        {"completed": False},
        {"scripts": {"ready": True}},
    ],
)
def test_invalid_init_does_not_count_as_ready(
    body: Any, stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("gcp")))
    stub.on("GET", "/_floci/init", (200, body))
    c = FlociGcpContainer()
    attach(c, stub, monkeypatch)
    with pytest.raises(TimeoutError, match="/_floci/init"):
        wait(c, timeout=0.03)
    assert "/_floci-gcp/init" not in stub.paths()


@pytest.mark.parametrize("status", [401, 404, 500])
def test_current_init_error_never_uses_legacy(
    status: int, stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("oci")))
    stub.on("GET", "/_floci/init", (status, {"completed": {"ready": True}}))
    c = FlociOciContainer()
    attach(c, stub, monkeypatch)
    with pytest.raises(TimeoutError, match="/_floci/init"):
        wait(c, timeout=0.03)
    assert "/_floci-oci/init" not in stub.paths()


@pytest.mark.parametrize("health_delay,init_delay", [(1.1, 0.0), (0.9, 0.2), (0.2, 0.1)])
def test_readiness_respects_deadline_after_health_and_init(
    health_delay: float, init_delay: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = [100.0]
    requests: list[tuple[str, float]] = []

    def get(url: str, timeout: float = 2) -> tuple[int | None, bytes]:
        requests.append((url, timeout))
        if url.endswith("/health"):
            clock[0] += health_delay
            return 200, b'{"status":"UP","cloud":"gcp"}'
        clock[0] += init_delay
        return 200, b'{"completed":{"ready":true}}'

    monkeypatch.setattr("floci.core.container.time.monotonic", lambda: clock[0])
    monkeypatch.setattr("floci.core.container._get", get)
    c = FlociGcpContainer()
    monkeypatch.setattr(c, "get_endpoint", lambda: "http://localhost:4588")
    if health_delay + init_delay >= 1:
        with pytest.raises(TimeoutError):
            c._wait_for_control_plane(1, 0.01)
    else:
        c._wait_for_control_plane(1, 0.01)
    if health_delay >= 1:
        assert len(requests) == 1
    else:
        assert requests[1][1] == pytest.approx(1 - health_delay)


def test_init_request_uses_remaining_startup_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    timeouts: list[float] = []

    def request(url: str, timeout: float) -> tuple[int, bytes, None]:
        timeouts.append(timeout)
        return 200, b'{"completed":{"ready":true}}', None

    monkeypatch.setattr("floci.core.container._request", request)
    c = FlociGcpContainer()
    monkeypatch.setattr(c, "get_endpoint", lambda: "http://localhost:4588")
    assert c._probe_init(0.05)[0]
    assert timeouts == [0.05]


def test_old_azure_without_init_keeps_health_fallback(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (200, up("az")))
    stub.on("GET", "/_floci/init", (404, None))
    c = FlociAzContainer()
    attach(c, stub, monkeypatch)
    wait(c)
    wait(c)
    assert stub.paths() == ["/_floci/health", "/_floci/init", "/_floci/health"]


def test_init_is_not_probed_while_health_is_down(
    stub: Stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub.on("GET", "/_floci/health", (503, {"status": "DOWN", "cloud": "gcp"}))
    c = FlociGcpContainer()
    attach(c, stub, monkeypatch)
    with pytest.raises(TimeoutError):
        wait(c, timeout=0.03)
    assert "/_floci/init" not in stub.paths()
