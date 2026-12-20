"""Literal default environments captured from the pinned Java service contract."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULTS = json.loads((Path(__file__).parent / "fixtures/java-service-defaults.json").read_text())


def default_environment(cloud: str, config: Any) -> dict[str, str]:
    prefix = f"FLOCI_{cloud.upper()}_SERVICES_{config.TOKEN}_"
    settings = DEFAULTS.get(f"{cloud}/{config.__name__}")
    if settings is None:
        settings = {"ENABLED": "true"}
        instance = config()
        for field, key in (("mock", "MOCK"), ("mocked", "MOCKED")):
            if hasattr(instance, field):
                settings[key] = str(getattr(instance, field)).lower()
    return {prefix + key: value for key, value in settings.items()}
