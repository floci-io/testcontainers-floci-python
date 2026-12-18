# testcontainers-floci-python

Testcontainers module for [Floci](https://github.com/floci-io) — the open-source local cloud emulators (AWS in `floci.aws`, Azure in `floci.az`, GCP in `floci.gcp`, OCI in `floci.oci`).

## Project layout

```
floci/
  core/                # CloudDescriptor, FlociBaseContainer — shared by every cloud
  aws/                 # AWS descriptor, FlociContainer, config/ (one dataclass per AWS service)
  az/                  # AZ descriptor, FlociAzContainer, config/ (one dataclass per Azure service)
  gcp/                 # GCP descriptor, FlociGcpContainer, config/ (one dataclass per GCP service)
  oci/                 # OCI descriptor, FlociOciContainer, config/ (one dataclass per OCI service)
  __init__.py          # alias of floci.aws (FlociContainer)
  container.py         # alias of floci.aws.container
  config/              # alias of floci.aws.config
tests/
  images.py            # pinned test images (contract and pre-contract), read from .github/docker-images.txt
  test_control_plane.py # /_floci contract + legacy fallback: stub-server unit tests, both image sets
  test_container.py    # AWS unit + integration tests
  test_core.py         # core + AWS socket detection
  test_az.py           # Azure unit + integration tests
  test_gcp.py          # GCP unit + integration tests
  test_oci.py          # OCI unit + integration tests
```

## Setup

```bash
uv sync --extra dev
```

## Running tests

```bash
# Unit tests (no Docker required)
pytest -m "not integration" -v

# Integration tests (Docker required)
grep -v '^\s*\(#\|$\)' .github/docker-images.txt | xargs -n1 docker pull
pytest -m integration -v
```

## Lint & type-check

```bash
ruff check .
ruff format .
mypy floci
```

CI runs all three on every PR. Fix lint and type errors before committing.

## Environment

- Always use `uv` for dependency management

## Python practices

- **Target**: Python 3.9+. Use `from __future__ import annotations` at the top of every module so PEP 604 (`X | Y`) and PEP 585 (`list[str]`) syntax works on 3.9.
- **Types**: strict mypy (`strict = true`). All public functions must be fully annotated. Use `Optional[T]` only when the file already does; prefer `T | None` in new code with the future-annotations import.
- **Style**: ruff with `line-length = 100`. Selections: `E`, `F`, `I` (isort), `UP` (pyupgrade). Run `ruff check .` and `ruff format .` before committing.
- **Fluent API**: `FlociContainer` methods return `self` typed as `"FlociContainer"` so callers can chain configuration calls.
- **No bare `except`**: catch specific exception types. Use `Exception` only as a last resort and always bind it (`except Exception as exc`).
- **No mutable default arguments**: use `None` and assign inside the function.
- **Layout**: `floci/core/` is the cloud-independent part (`CloudDescriptor`, `FlociBaseContainer`: readiness, Docker socket detection, network, namespace, log level, reset). Each cloud is a package on top of it: `floci/aws/` (`container.py` with the `AWS` descriptor and `FlociContainer`, `config/services.py`, `config/top_level.py`) `floci/az/` (`container.py` with the `AZ` descriptor and `FlociAzContainer`, `config/`) `floci/gcp/` (the `GCP` descriptor and `FlociGcpContainer`) and `floci/oci/` (the `OCI` descriptor and `FlociOciContainer`), all the same shape. `floci/__init__.py`, `floci/container.py` and `floci/config/` are compatibility aliases of `floci.aws`; keep them re-exporting, never put code there.
- **Dataclasses for config**: AWS service configuration lives in `floci/aws/config/services.py` as `@dataclass` classes, each with an `apply_to(container)` method (and `apply_exposed_ports` when the service publishes ports). Keep them in that file.
- Do not use `os.path`; prefer `pathlib` instead`

## Testing conventions

- Unit tests must not require Docker and must not start a container. They test construction, fluent methods, and config application only.
- Integration tests are marked `@pytest.mark.integration` and use `with FlociContainer() as floci:` as a context manager.
- Use `boto3` in integration tests to verify real AWS API behaviour, the Azure SDK (`azure-storage-*`) for Azure, `google-cloud-storage` or plain HTTP for GCP, and the `oci` SDK for OCI. SDKs are dev dependencies only.
- Integration tests run on the pinned images in `.github/docker-images.txt` (`tests/images.py`), never on `latest`.
  The file holds two sets: the contract images (first line per emulator, the full suite) and the pre-contract
  images (second line, only the fallback tests in `tests/test_control_plane.py`).
- Do not mock `DockerContainer` internals — test the public interface of `FlociContainer`.

## Replacing a config

- `with_service_config` (every `with_*_config` goes through it, `TlsConfig` too) records the env vars a config
  writes, per config type. Applying a config of the same type again drops what the earlier one wrote and the new
  one does not: an optional setting left unset, or everything but `ENABLED` once the service is disabled. A
  dropped key goes back to the descriptor's `default_env` value if it has one (`FLOCI_AZ_TLS_HTTPS_PORT=0`).
- A key whose value is no longer the one the config wrote was changed by the caller with `with_env` and is kept.
- So a config's `apply_to` must set env vars through `with_env` on the container, never on `container.env`
  directly, or the core cannot see them.

## Control plane

- Every cloud calls the `/_floci` contract: health `GET /_floci/health`, reset `POST /_floci/state/reset`
  (any 2xx), TLS certificate `GET /_floci/tls-cert`, hook-aware readiness `GET /_floci/init` (in the
  descriptor: readiness requires completed.ready after health; old Azure without init uses health). The descriptor's `health_path`, `reset_path`,
  `tls_cert_path` and `init_path` hold these.
- Legacy fallback, `CloudDescriptor.legacy` (`ControlPlanePaths`), for images older than the contract:

  | | aws (< 2.6.0) | az (< 0.18.0) | gcp (< 0.14.0) | oci (< 0.7.0) |
  |---|---|---|---|---|
  | health | same | same | `/_floci-gcp/health` | `/_floci-oci/health` |
  | reset | same | `/_admin/reset` (204) | `/_floci-gcp/state/reset` | `/_floci-oci/state/reset` |
  | TLS cert | `/_floci/ca.pem` | same | `/_floci-gcp/tls-cert` | none ("not available") |
  | init | same | none | `/_floci-gcp/init` | `/_floci-oci/init` |

- Detection, once per container start, in the readiness wait (`_wait_for_control_plane`): a 404 on
  `/_floci/health` switches to the legacy paths and keeps waiting on the legacy health path (a 404 there
  just retries). Any other answer means the contract (503 `DOWN`, 401: not ready yet); no answer decides
  nothing. If a caller replaces the wait strategy, the first control call detects with one health request.
- **Per-path fallback for aws and az** (same in all five modules): their older
  images serve `/_floci/health` too, so health never 404s. Where `legacy.health == health_path`,
  `_control_call` retries a contract path that answers 404 on its legacy entry (az reset -> `/_admin/reset`,
  aws TLS cert -> `/_floci/ca.pem`), keeps the legacy path only if it answers non-404, and records the choice
  per path for the container. On aws, `get_tls_certificate()` raises "TLS is not enabled" without a request
  unless the container's env enables TLS (as Java does); only then does a 404 on `/_floci/tls-cert` fall back
  to `/_floci/ca.pem`.
- **503 rule:** a 503 on `/_floci/health` is a contract `DOWN` only when its JSON has `status` `UP`/`DOWN`.
  Any other 503 (older gcp with GCS disabled answers a Google 503 there) asks the legacy health path on gcp
  and oci and switches to legacy if that answers non-404; aws and az keep waiting.
- A failed `reset()` raises `StateResetError`, a subclass of `urllib.error.HTTPError`, as before.
- A health body whose `cloud` names another emulator raises at once ("port 4566 answered as floci-az,
  expected floci (aws)"). 404 bodies are never parsed.
- Removing the fallback later means deleting each descriptor's `legacy` and the detection in the core.

## Readiness

- `FlociBaseContainer.start()` waits for 200 on the contract health path over HTTP (see above). While
  `<env prefix>TLS_ENABLED` is `true` in the final env (`needs_https_wait()`), it then polls the same path over
  HTTPS with the standard library, certificate unchecked. Reason: the emulators' sniffing TLS proxy accepts
  connections before the HTTPS backend listens, so for a few hundred milliseconds after HTTP health is green TLS
  handshakes end in EOF ("TLS proxy: failed to connect to backend port ...: Connection refused" in the emulator
  log). Seen on floci 2.2.0, floci-az 0.14.0, floci-gcp 0.10.0 and floci-oci 0.4.2. Keep the wait until all four
  pins are free of it.

## Adding a new AWS service

1. Add a `@dataclass` for it in `floci/aws/config/services.py` following the existing pattern.
2. Export it from `floci/aws/config/__init__.py`, and from the `floci/config/` aliases.
3. Add a `with_<service>_config` method to `FlociContainer` in `floci/aws/container.py` that calls
   `self.with_service_config(config)`.
4. If the service spawns sibling containers, add a `SocketService` to the `AWS` descriptor's
   `socket_services` (mockable if the Java config's `requiresDockerSocket()` checks `!mock`).
5. Add a unit test that calls the new method without starting Docker.

## Azure (`floci.az`)

- Ported from Java's `testcontainers-floci-az`; the emulator's `ServicesConfig`
  (`floci-az/src/main/java/io/floci/az/config/EmulatorConfig.java`) is the source of truth for the service list.
- Each service is a dataclass in `floci/az/config/services.py` on `AzServiceConfig` (an `enabled` switch) or
  `AzMockableServiceConfig` (plus `mocked`), with a `TOKEN`; `settings()` returns what is emitted beyond `ENABLED`,
  and only while enabled. Typed settings beyond the switches are added service by service, after Java.
- The mock setting is `MOCKED` on Azure (`MOCK` on AWS); `SocketService.mock_setting` and `mocked_by_default`
  carry that, and `SocketService.spawns` holds a mode-dependent rule (Cosmos engines, SQL data-plane provider).
- Adding an Azure service: the dataclass, `SERVICE_CONFIGS` and `__all__` in `floci/az/config/__init__.py`, a
  `with_<token>_config` method on `FlociAzContainer`, a row in `SERVICES` in `tests/test_az.py`, and a
  `SocketService` in `AZ.socket_services` if it spawns containers.
- Deliberate differences from Java: `PolicyConfig` exists here because the emulator has the service (Java has no
  config for it yet); `TlsConfig.https_port` defaults to `0` (Java: 443), matching the container's default env;
  SQL socket detection also honours the emulator's deprecated `FLOCI_AZ_SERVICES_SQL_MOCKED`.

## GCP (`floci.gcp`)

- There is no Java module for GCP yet, so the emulator is the source of truth: `ServicesConfig` in
  `floci-gcp/src/main/java/io/floci/gcp/config/EmulatorConfig.java`, read at the tag pinned in
  `.github/docker-images.txt`. When Java ships `testcontainers-floci-gcp`, compare and record any difference here.
- Same shape as Azure: a dataclass per service in `floci/gcp/config/services.py` on `GcpServiceConfig` (an
  `enabled` switch) or `GcpMockableServiceConfig` (plus `mock`; the setting is `MOCK`, as on AWS). The service
  tokens are single words (`SECRETMANAGER`, `CLOUDSQL`), and the fluent method is `with_<token>_config`.
- Socket services are exactly the mockable ones (BigQuery, Cloud Run, Cloud SQL, GKE, Kafka). BigQuery has a
  `spawns` rule: no sidecar when `DUCK_URL` is set. Cloud Functions is control plane only and starts nothing.
- `FLOCI_GCP_SERVICES_GKE_ENDPOINT_MODE` is left at the emulator's default, `host`: the cluster endpoint is then
  `localhost:<published port>`, which the test host reaches. `network` advertises the sibling's container name.
- `get_emulator_env()` holds what Google's SDKs read, `host:port` except `STORAGE_EMULATOR_HOST` (a URL).
  `LOGGING_EMULATOR_HOST` and `KMS_EMULATOR_HOST` are only a floci-gcp convention (its compatibility tests); no
  client library reads them.
- Adding a GCP service: the dataclass, `SERVICE_CONFIGS` and `__all__` in `floci/gcp/config/__init__.py`, a
  `with_<token>_config` method on `FlociGcpContainer`, a row in `SERVICES` in `tests/test_gcp.py`, and a
  `SocketService` in `GCP.socket_services` if it spawns containers.

## OCI (`floci.oci`)

- No Java module yet either; the emulator is the source of truth (`floci-oci`, `config/EmulatorConfig.java`, at
  the pinned tag). Same shape as GCP: `OciServiceConfig` / `OciMockableServiceConfig` (`MOCK`), `with_<token>_config`.
- Socket services are the two mockable ones, Functions and OKE.
- Credentials: the emulator parses the request signature for the tenancy and user and never verifies it
  (`auth.require-signature` only demands a well-formed one). The container therefore hands out the user OCID and
  fingerprint from the emulator's docs and a throwaway RSA key (`get_private_key_pem()`, PKCS#8), generated on
  first use and kept per container object.
- **`cryptography` is not a runtime dependency.** The standard library cannot generate RSA keys, so
  `floci/oci/container.py` imports `cryptography` inside the generator and raises an `ImportError` that names the
  `testcontainers-floci[oci]` extra. Nothing else in the package may import it at module level; AWS, Azure and GCP
  users must not pay for it. `with_private_key_pem(...)` is the way out without it.
- `get_config()` (the Python SDK's dict, `key_content` inline) is specific to this language; the family helper is
  `get_config_file_contents(key_file, profile)`. `get_tls_certificate()` comes from the core; images before
  0.7.0 have no certificate endpoint, so there it raises "not available".
- Fixed by the contract pin (0.7.0): with `FLOCI_OCI_AUTH_REQUIRE_SIGNATURE=true`, 0.4.2 answered 401 on the
  paths meant to be exempt (`/health`, `/_floci-oci/*`, `/p/*`), so the readiness wait never passed. The strict
  `xfail` that held the evidence XPASSed on 0.7.0 and was dropped; the test now runs as a normal one.
- Adding an OCI service: as for GCP, in `floci/oci/` and `tests/test_oci.py`.
