"""Management API scenarios matching the Java reference and inline file interoperability."""

from __future__ import annotations

import io
import json
import tarfile
import time
import urllib.request
import uuid
from collections.abc import Iterator
from typing import Any

import pytest

from floci.az import FlociAzContainer
from floci.az.config import (
    ArmConfig,
    AuthorizationConfig,
    BlobConfig,
    DeploymentsConfig,
    ManagementGroupsConfig,
    ResourceGraphConfig,
)
from floci.gcp import FlociGcpContainer
from floci.gcp.config import CloudBillingConfig, ComputeConfig, ResourceManagerConfig
from tests.images import AZ_TEST_IMAGE, GCP_TEST_IMAGE

pytestmark = pytest.mark.integration


def request(container: Any, method: str, path: str, body: Any = None) -> dict[str, Any]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        container.get_endpoint() + path,
        data=data,
        method=method,
        headers={"Authorization": "Bearer test-token", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        payload = response.read()
        return json.loads(payload) if payload else {}


@pytest.fixture(scope="module")
def azure() -> Iterator[FlociAzContainer]:
    container = (
        FlociAzContainer(AZ_TEST_IMAGE)
        .disable_all_services()
        .with_arm_config(ArmConfig())
        .with_blob_config(BlobConfig())
        .with_authorization_config(AuthorizationConfig())
        .with_deployments_config(DeploymentsConfig())
        .with_management_groups_config(ManagementGroupsConfig())
        .with_resource_graph_config(ResourceGraphConfig())
        .with_docker_socket(False)
    )
    with container:
        yield container


def resource_group(container: FlociAzContainer) -> str:
    path = (
        f"/subscriptions/{container.get_subscription_id()}/resourceGroups/"
        f"parity-{uuid.uuid4().hex[:12]}"
    )
    request(container, "PUT", path + "?api-version=2024-03-01", {"location": "eastus"})
    return path


def test_authorization_role_assignment_round_trip(azure: FlociAzContainer) -> None:
    group = resource_group(azure)
    roles = f"/subscriptions/{azure.get_subscription_id()}/providers/Microsoft.Authorization"
    role = roles + "/roleDefinitions/acdd72a7-3385-48ef-bd42-f606fba81ae7"
    assignment = group + "/providers/Microsoft.Authorization/roleAssignments/" + str(uuid.uuid4())
    query = "?api-version=2022-04-01"
    principal = str(uuid.uuid4())
    try:
        request(
            azure,
            "PUT",
            assignment + query,
            {
                "properties": {
                    "roleDefinitionId": role,
                    "principalId": principal,
                    "principalType": "ServicePrincipal",
                }
            },
        )
        fetched = request(azure, "GET", assignment + query)
        assert fetched["properties"]["principalId"] == principal
        assert fetched["properties"]["scope"] == group
    finally:
        request(azure, "DELETE", group + "?api-version=2024-03-01")


def test_template_deploys_a_real_arm_resource(azure: FlociAzContainer) -> None:
    group = resource_group(azure)
    name = "parity" + uuid.uuid4().hex[:12]
    path = group + "/providers/Microsoft.Resources/deployments/storage?api-version=2025-04-01"
    template = {
        "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
        "contentVersion": "1.0.0.0",
        "resources": [
            {
                "type": "Microsoft.Storage/storageAccounts",
                "apiVersion": "2023-05-01",
                "name": name,
                "location": "eastus",
                "sku": {"name": "Standard_LRS"},
                "kind": "StorageV2",
            }
        ],
    }
    try:
        request(azure, "PUT", path, {"properties": {"mode": "Incremental", "template": template}})
        deadline = time.monotonic() + 30
        while True:
            result = request(azure, "GET", path)
            if result["properties"]["provisioningState"] == "Succeeded":
                break
            assert time.monotonic() < deadline, result
            time.sleep(0.25)
        account = request(
            azure,
            "GET",
            group
            + "/providers/Microsoft.Storage/storageAccounts/"
            + name
            + "?api-version=2023-05-01",
        )
        assert account["name"] == name
    finally:
        request(azure, "DELETE", group + "?api-version=2024-03-01")


def test_management_group_create_get_delete(azure: FlociAzContainer) -> None:
    path = "/providers/Microsoft.Management/managementGroups/parity-" + uuid.uuid4().hex[:12]
    query = "?api-version=2023-04-01"
    try:
        request(azure, "PUT", path + query, {"properties": {"displayName": "Parity group"}})
        assert request(azure, "GET", path + query)["properties"]["displayName"] == "Parity group"
    finally:
        request(azure, "DELETE", path + query)


def test_resource_graph_queries_the_created_resource_group(azure: FlociAzContainer) -> None:
    group = resource_group(azure)
    name = group.rsplit("/", 1)[1]
    try:
        result = request(
            azure,
            "POST",
            "/providers/Microsoft.ResourceGraph/resources?api-version=2024-04-01",
            {
                "query": f"resourcecontainers | where name == '{name}' | project name, location",
                "subscriptions": [azure.get_subscription_id()],
            },
        )
        assert result["totalRecords"] == 1
        assert result["data"][0]["name"] == name
    finally:
        request(azure, "DELETE", group + "?api-version=2024-03-01")


def test_cloud_billing_links_project_and_reads_account() -> None:
    container = (
        FlociGcpContainer(GCP_TEST_IMAGE)
        .disable_all_services()
        .with_cloudbilling_config(CloudBillingConfig())
        .with_resourcemanager_config(ResourceManagerConfig())
        .with_docker_socket(False)
    )
    project = "parity-" + uuid.uuid4().hex[:10]
    account = "billingAccounts/000000-AAAAAA-BBBBBB"
    with container:
        request(container, "POST", "/v1/projects", {"projectId": project, "displayName": project})
        path = "/v1/projects/" + project + "/billingInfo"
        try:
            request(container, "PUT", path, {"billingAccountName": account})
            info = request(container, "GET", path)
            assert info["billingEnabled"] is True
            assert info["billingAccountName"] == account
            assert request(container, "GET", "/v1/" + account)["open"] is True
        finally:
            request(container, "PUT", path, {"billingAccountName": ""})
            request(container, "DELETE", "/v1/projects/" + project)


def test_inline_compute_catalog_is_copied_before_readiness() -> None:
    catalog = '{"images":[]}'
    path = "/tmp/parity-image-catalog.json"
    container = (
        FlociGcpContainer(GCP_TEST_IMAGE)
        .disable_all_services()
        .with_compute_config(
            ComputeConfig(mock=True, image_catalog=catalog, image_catalog_path=path)
        )
    )
    with container:
        chunks, _metadata = container.get_wrapped_container().get_archive(path)
        with tarfile.open(fileobj=io.BytesIO(b"".join(chunks))) as archive:
            member = archive.extractfile(archive.getmembers()[0])
            assert member is not None
            assert member.read().decode() == catalog
