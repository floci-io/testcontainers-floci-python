"""The pinned images the integration tests run against, from ``.github/docker-images.txt``."""

from pathlib import Path


def pinned_images(prefix: str) -> list[str]:
    """Every pinned image starting with ``prefix``, in file order: contract, then pre-contract."""
    path = Path(__file__).resolve().parent.parent / ".github" / "docker-images.txt"
    images = [
        line.strip() for line in path.read_text().splitlines() if line.strip().startswith(prefix)
    ]
    if len(images) != 2:
        raise LookupError(
            f"expected a contract and a pre-contract {prefix} image in "
            f".github/docker-images.txt, found {images}"
        )
    return images


def pinned_image(prefix: str) -> str:
    """The pinned contract image starting with ``prefix``, from its one declaration."""
    return pinned_images(prefix)[0]


def legacy_image(prefix: str) -> str:
    """The pinned pre-contract image starting with ``prefix``, for the fallback tests."""
    return pinned_images(prefix)[1]


TEST_IMAGE = pinned_image("floci/floci:")
"""The pinned floci/floci tag every integration test runs against."""

AZ_TEST_IMAGE = pinned_image("floci/floci-az:")
"""The pinned floci/floci-az tag every Azure integration test runs against."""

GCP_TEST_IMAGE = pinned_image("floci/floci-gcp:")
"""The pinned floci/floci-gcp tag every GCP integration test runs against."""

OCI_TEST_IMAGE = pinned_image("floci/floci-oci:")
"""The pinned floci/floci-oci tag every OCI integration test runs against."""

LEGACY_TEST_IMAGE = legacy_image("floci/floci:")
"""The pre-contract floci/floci tag the fallback test runs against."""

LEGACY_AZ_TEST_IMAGE = legacy_image("floci/floci-az:")
"""The pre-contract floci/floci-az tag the fallback test runs against."""

LEGACY_GCP_TEST_IMAGE = legacy_image("floci/floci-gcp:")
"""The pre-contract floci/floci-gcp tag the fallback test runs against."""

LEGACY_OCI_TEST_IMAGE = legacy_image("floci/floci-oci:")
"""The pre-contract floci/floci-oci tag the fallback test runs against."""
