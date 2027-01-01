# Changelog

## [0.8.0](https://github.com/floci-io/testcontainers-floci-python/compare/v0.7.0...v0.8.0) (2027-01-01)


### Features

* **aws:** add the Floci AWS 2.6.0 settings and EMR Containers ([#69](https://github.com/floci-io/testcontainers-floci-python/issues/69)) ([24fb06e](https://github.com/floci-io/testcontainers-floci-python/commit/24fb06ee3a4f3fe39729c5f857c0d4c8af562e47))

## [0.7.0](https://github.com/floci-io/testcontainers-floci-python/compare/v0.6.0...v0.7.0) (2026-12-29)


### Features

* **aws:** add inline service files and native behavior contracts ([#67](https://github.com/floci-io/testcontainers-floci-python/issues/67)) ([2d17ad3](https://github.com/floci-io/testcontainers-floci-python/commit/2d17ad39b8ca78a833686e5a972117c9513ccba4))

## [0.6.0](https://github.com/floci-io/testcontainers-floci-python/compare/v0.5.0...v0.6.0) (2026-12-23)


### Features

* expand typed service configuration across clouds ([#60](https://github.com/floci-io/testcontainers-floci-python/issues/60)) ([23f1bd1](https://github.com/floci-io/testcontainers-floci-python/commit/23f1bd15d84ea60eab2b73909b24fe4a227a46e0))


### Bug Fixes

* **config:** preserve canonical settings and legacy overrides ([b8825a1](https://github.com/floci-io/testcontainers-floci-python/commit/b8825a1470b0442db15661524054203379935484))
* **config:** reconcile direct environment alias changes ([7bcf2a2](https://github.com/floci-io/testcontainers-floci-python/commit/7bcf2a2005542c40bb40eb16b2cfa77780a3da82))
* **core:** reconcile explicit environment and network configuration ([4f38e24](https://github.com/floci-io/testcontainers-floci-python/commit/4f38e24145b42d3c9e006bb8fa650ff954fad37d))

## [0.5.0](https://github.com/floci-io/testcontainers-floci-python/compare/v0.4.0...v0.5.0) (2026-12-18)


### Features

* call the /_floci control plane on every cloud, with a fallback for older images ([#47](https://github.com/floci-io/testcontainers-floci-python/issues/47)) ([9160103](https://github.com/floci-io/testcontainers-floci-python/commit/9160103015ab55362c6715ed9af909a31dab7d17))


### Bug Fixes

* **aws:** mount Docker socket for EMR docker runner and set FLOCI_BASE_URL ([#49](https://github.com/floci-io/testcontainers-floci-python/issues/49)) ([55458f4](https://github.com/floci-io/testcontainers-floci-python/commit/55458f406409e36c9d14ff949424e54ce47b0388)), closes [#40](https://github.com/floci-io/testcontainers-floci-python/issues/40)
* **container:** preserve the platform when inspecting images ([14bd3c9](https://github.com/floci-io/testcontainers-floci-python/commit/14bd3c94fdd35fdc6ae2eb52f6c1e6b515b41d1f))
* **container:** preserve the platform when inspecting images ([0415eb9](https://github.com/floci-io/testcontainers-floci-python/commit/0415eb9ffe2f2d7705a046b016834a26f92ef968))
* **container:** reconcile automatic socket mounts on restart ([4e65e0e](https://github.com/floci-io/testcontainers-floci-python/commit/4e65e0e8eb0f8ea849a2d720a34639724b3661a4))
* **container:** reconcile automatic socket mounts on restart ([26a07e5](https://github.com/floci-io/testcontainers-floci-python/commit/26a07e5661884a33fee6e9b4b20bc1bacac29bc2))
* **core:** wait for initialization hooks during startup ([#57](https://github.com/floci-io/testcontainers-floci-python/issues/57)) ([697a046](https://github.com/floci-io/testcontainers-floci-python/commit/697a046cd3532569ac0a163c614961a774ef80e6))


### Documentation

* point Slack links at floci.io/slack ([#44](https://github.com/floci-io/testcontainers-floci-python/issues/44)) ([a9eafff](https://github.com/floci-io/testcontainers-floci-python/commit/a9eafff95471fa6e90900c8ccd11f681b26326b6))

## [0.4.0](https://github.com/floci-io/testcontainers-floci-python/compare/v0.3.0...v0.4.0) (2026-10-15)


### Features

* **az:** add the Azure module floci.az with FlociAzContainer ([#21](https://github.com/floci-io/testcontainers-floci-python/issues/21)) ([91782ac](https://github.com/floci-io/testcontainers-floci-python/commit/91782ac836529592f956addb881b0b69a2be1637))
* **gcp:** add the GCP module floci.gcp with FlociGcpContainer ([#23](https://github.com/floci-io/testcontainers-floci-python/issues/23)) ([aab62be](https://github.com/floci-io/testcontainers-floci-python/commit/aab62be0f74247536804641edb95e2f1f737d358))
* **oci:** add the OCI module floci.oci with FlociOciContainer ([#25](https://github.com/floci-io/testcontainers-floci-python/issues/25)) ([3429485](https://github.com/floci-io/testcontainers-floci-python/commit/3429485dfd2ef8f28f9fcf7b7aa4ab387aef9fb9))

## [0.3.0](https://github.com/floci-io/testcontainers-floci-python/compare/0.2.0...v0.3.0) (2026-10-10)


### Features

* shared core with a cloud descriptor; AWS module moves to floci.aws ([#11](https://github.com/floci-io/testcontainers-floci-python/issues/11)) ([cb8119b](https://github.com/floci-io/testcontainers-floci-python/commit/cb8119bba6a0e55db9766f3e3b9ef5903d44ead9))


### Bug Fixes

* remove Floci's sibling containers on stop; advertise a reachable RDS endpoint ([#12](https://github.com/floci-io/testcontainers-floci-python/issues/12)) ([cef0249](https://github.com/floci-io/testcontainers-floci-python/commit/cef0249e2f2bb217db345b9fb84cc289e69b8561))

## 0.2.0 (2026-10-07)

First release from `main`. 0.1.1 was cut from the retired `release/0.1.x` branch and predates
everything below.

### Features

* add the missing service configs `BackupConfig`, `Route53Config`, `TextractConfig` and
  `TransferFamilyConfig`, plus `TlsConfig`, `StorageConfig` and `with_log_level()` ([#1](https://github.com/floci-io/testcontainers-floci-python/issues/1))
* add `with_access_key()` and `with_secret_key()` setters ([#1](https://github.com/floci-io/testcontainers-floci-python/issues/1))

### Bug Fixes

* `with_dedicated_network()` now creates the Docker network it promises ([#1](https://github.com/floci-io/testcontainers-floci-python/issues/1))
* service ports are exposed in one place, so a config's ports are exposed exactly once ([#1](https://github.com/floci-io/testcontainers-floci-python/issues/1))

### Other

* `LICENSE`, `CODE_OF_CONDUCT.md`, `SECURITY.md` and a standardized README ([#2](https://github.com/floci-io/testcontainers-floci-python/issues/2), [#5](https://github.com/floci-io/testcontainers-floci-python/issues/5))
* CI integration tests run again (`pytest-timeout`) and install from `uv.lock` ([#6](https://github.com/floci-io/testcontainers-floci-python/issues/6), [#7](https://github.com/floci-io/testcontainers-floci-python/issues/7))
