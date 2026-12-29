"""Sibling cleanup and the RDS endpoint host, ported from the .NET and Go modules."""

from __future__ import annotations

import json
import os
import time
from contextlib import closing
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest

from floci import FlociContainer
from floci.aws.config import RdsConfig
from floci.core import NAMESPACE_LABEL
from tests.images import TEST_IMAGE


class _Env:
    def __init__(self) -> None:
        self.env: dict[str, str] = {}

    def with_env(self, key: str, value: str) -> _Env:
        self.env[key] = value
        return self


def test_rds_endpoint_host_is_emitted_only_when_set() -> None:
    target: Any = _Env()
    RdsConfig().apply_to(target)
    assert "FLOCI_SERVICES_RDS_ENDPOINT_HOST" not in target.env

    RdsConfig(endpoint_host="rds.example.com").apply_to(target)
    assert target.env["FLOCI_SERVICES_RDS_ENDPOINT_HOST"] == "rds.example.com"

    # A later config without endpoint_host drops the host the earlier config wrote...
    RdsConfig().apply_to(target)
    assert "FLOCI_SERVICES_RDS_ENDPOINT_HOST" not in target.env

    # ...but not one set deliberately with with_env.
    target.with_env("FLOCI_SERVICES_RDS_ENDPOINT_HOST", "db.internal")
    RdsConfig().apply_to(target)
    assert target.env["FLOCI_SERVICES_RDS_ENDPOINT_HOST"] == "db.internal"


def test_host_settings_skip_disabled_or_explicit_services() -> None:
    c = FlociContainer().with_service_config(RdsConfig(enabled=False))
    c._set_host_settings()
    assert "FLOCI_SERVICES_RDS_ENDPOINT_HOST" not in c.env

    c = FlociContainer().with_service_config(RdsConfig(endpoint_host="rds.example.com"))
    c._set_host_settings()
    assert c.env["FLOCI_SERVICES_RDS_ENDPOINT_HOST"] == "rds.example.com"


def _siblings(namespace: str) -> int:
    import docker

    client = docker.from_env()
    try:
        return len(
            client.containers.list(all=True, filters={"label": f"{NAMESPACE_LABEL}={namespace}"})
        )
    finally:
        client.close()


def _client(floci: FlociContainer, service: str) -> Any:
    import boto3

    return boto3.client(
        service,
        endpoint_url=floci.get_endpoint(),
        region_name=floci.get_region(),
        aws_access_key_id=floci.get_access_key(),
        aws_secret_access_key=floci.get_secret_key(),
    )


@pytest.mark.integration
def test_stop_removes_sibling_containers() -> None:
    floci = FlociContainer(TEST_IMAGE).start()
    namespace = floci.get_resource_namespace()
    try:
        # CreateRepository makes Floci start its ECR registry as a sibling container.
        _client(floci, "ecr").create_repository(repositoryName="cleanup-test")
        assert _siblings(namespace) > 0
    finally:
        floci.stop()
    assert _siblings(namespace) == 0


@pytest.mark.integration
# Startup, up to 120 s of provisioning, SQL, up to 30 s of deletion and cleanup exceed the
# suite-wide --timeout=120, so this test gets its own budget.
@pytest.mark.timeout(300)
def test_rds_endpoint_is_reachable_from_the_host() -> None:
    import pg8000.dbapi
    from botocore.exceptions import ClientError
    from docker.errors import NotFound

    config = RdsConfig(proxy_base_port=17000, proxy_port_count=3)
    floci = (
        FlociContainer(TEST_IMAGE)
        .disable_all_services()
        .with_rds_config(config)
        .with_dedicated_network()
    )
    name = "endpoint-" + floci.get_resource_namespace()
    created = False
    deleted = False
    query_value = None
    host_matches = False
    image_id = None
    namespace = floci.get_resource_namespace()
    network = floci.get_dedicated_network_name()
    docker = floci.get_docker_client().client
    with floci, closing(_client(floci, "rds")) as rds:
        wrapped = floci.get_wrapped_container()
        wrapped.reload()
        image_id = wrapped.attrs["Image"]
        try:
            response = rds.create_db_instance(
                DBInstanceIdentifier=name,
                DBInstanceClass="db.t3.micro",
                Engine="postgres",
                DBName="behavior",
                MasterUsername="admin",
                MasterUserPassword="password123",
                AllocatedStorage=20,
            )
            created = response["DBInstance"]["DBInstanceIdentifier"] == name
            assert created
            deadline = time.monotonic() + 120
            while True:
                instance = rds.describe_db_instances(DBInstanceIdentifier=name)["DBInstances"][0]
                if instance.get("DBInstanceStatus") == "available" and instance.get("Endpoint"):
                    break
                assert time.monotonic() < deadline, instance
                time.sleep(1)
            endpoint = instance["Endpoint"]
            host_matches = endpoint["Address"] == urlparse(floci.get_endpoint()).hostname
            assert host_matches
            children = docker.containers.list(
                all=True, filters={"label": f"{NAMESPACE_LABEL}={namespace}"}
            )
            assert children
            for child in children:
                child.reload()
                assert network in child.attrs["NetworkSettings"]["Networks"]
            connection = pg8000.dbapi.connect(
                user="admin",
                password="password123",
                database="behavior",
                host=endpoint["Address"],
                port=endpoint["Port"],
                timeout=10,
                ssl_context=False,
            )
            try:
                cursor = connection.cursor()
                cursor.execute("CREATE TABLE behavior_probe (value text NOT NULL)")
                cursor.execute("INSERT INTO behavior_probe VALUES (%s)", ("behavioral-rds",))
                connection.commit()
                cursor.execute("SELECT value FROM behavior_probe")
                query_value = cursor.fetchone()[0]
                assert query_value == "behavioral-rds"
            finally:
                connection.close()
        finally:
            if created:
                rds.delete_db_instance(DBInstanceIdentifier=name, SkipFinalSnapshot=True)
                deadline = time.monotonic() + 30
                while True:
                    try:
                        rds.describe_db_instances(DBInstanceIdentifier=name)
                    except ClientError as exc:
                        assert exc.response["Error"]["Code"] in (
                            "DBInstanceNotFound",
                            "DBInstanceNotFoundFault",
                        )
                        deleted = True
                        break
                    assert time.monotonic() < deadline, "RDS deletion did not complete"
                    time.sleep(0.5)
    siblings = _siblings(namespace)
    assert siblings == 0
    with pytest.raises(NotFound):
        docker.networks.get(network)
    observed = {
        "query_value": query_value,
        "created": created,
        "deleted": deleted,
        "siblings_after_stop": siblings,
        "advertised_endpoint_host_matches": host_matches,
    }
    contract = json.loads(
        (Path(__file__).resolve().parents[1] / "contract/service-behavior.json").read_text()
    )
    assert observed == contract["cases"]["aws.rds.sql-lifecycle"]["expected"]
    destination = os.environ.get("BEHAVIOR_RESULTS")
    if destination is not None:
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "schema": 1,
                    "language": "python",
                    "input_sha256": os.environ["BEHAVIOR_INPUT_SHA256"],
                    "contract_sha256": os.environ["BEHAVIOR_CONTRACT_SHA256"],
                    "results": [
                        {
                            "case_id": "aws.rds.sql-lifecycle",
                            "tier": "sdk",
                            "status": "pass",
                            "test_id": (
                                "tests.test_followups.test_rds_endpoint_is_reachable_from_the_host"
                            ),
                            "observed": observed,
                            "runtime": {"image": TEST_IMAGE, "image_id": image_id},
                        }
                    ],
                },
                indent=2,
            )
            + "\n"
        )
