"""Image inspection preserves the pull configuration used to launch Floci."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from docker.errors import ImageNotFound

from floci.aws import FlociContainer
from floci.core.container import _inspect_image_command


@pytest.mark.parametrize("platform", [None, "linux/amd64", "linux/arm64/v8"])
def test_missing_image_is_pulled_for_the_requested_platform(platform: str | None) -> None:
    image = "mirror.example/floci/floci:release"
    info = SimpleNamespace(attrs={"Config": {"Entrypoint": ["/opt/floci"], "Cmd": ["--serve"]}})
    images = Mock()
    images.get.side_effect = [ImageNotFound("not cached"), info]

    assert _inspect_image_command(SimpleNamespace(images=images), image, platform) == (
        ["/opt/floci"],
        ["--serve"],
    )

    images.get.assert_any_call(image)
    images.pull.assert_called_once_with(image, **({"platform": platform} if platform else {}))


def test_cached_image_is_inspected_without_an_extra_pull() -> None:
    images = Mock()
    images.get.return_value.attrs = {"Config": {"Entrypoint": ["/opt/floci"], "Cmd": None}}
    assert _inspect_image_command(SimpleNamespace(images=images), "floci/floci:release") == (
        ["/opt/floci"],
        [],
    )
    images.pull.assert_not_called()


def test_wrapper_passes_the_resolved_image_and_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    inspect = Mock(return_value=(["/opt/floci"], ["--serve"]))
    monkeypatch.setattr("floci.core.container._inspect_image_command", inspect)
    container = FlociContainer(platform="linux/amd64")

    container._prepare_base_url_wrapper()

    inspect.assert_called_once_with(
        container.get_docker_client().client, container.image, "linux/amd64"
    )
    assert container._kwargs["platform"] == "linux/amd64"
    assert container._start_script_command == ["/opt/floci", "--serve"]


def test_failed_inspection_warns_and_keeps_the_original_startup(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    inspect = Mock(side_effect=RuntimeError("registry unavailable"))
    monkeypatch.setattr("floci.core.container._inspect_image_command", inspect)
    container = FlociContainer(command=["--serve"])

    container._prepare_base_url_wrapper()

    assert container._start_script_command is None
    assert container._command == ["--serve"]
    assert "entrypoint" not in container._kwargs
    assert "starting without the mapped base URL" in caplog.text
    assert "registry unavailable" in caplog.text
