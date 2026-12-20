"""Official OCI SDK scenarios and a real TLS-verified PostgreSQL data plane."""

from __future__ import annotations

import ssl
import sys
import time
import uuid
import warnings
from collections.abc import Iterator
from typing import Any

import pytest

from floci.oci import FlociOciContainer
from floci.oci.config import GovernanceRulesConfig, OrganizationsConfig, PsqlConfig
from tests.images import OCI_TEST_IMAGE

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def oci_container() -> Iterator[FlociOciContainer]:
    container = (
        FlociOciContainer(OCI_TEST_IMAGE)
        .disable_all_services()
        .with_organizations_config(OrganizationsConfig())
        .with_governancerules_config(GovernanceRulesConfig())
        .with_psql_config(PsqlConfig(mock=True))
    )
    with container:
        yield container


def client(container: FlociOciContainer, module: Any, name: str) -> Any:
    import oci

    return getattr(module, name)(
        container.get_config(),
        service_endpoint=container.get_endpoint(),
        retry_strategy=oci.retry.NoneRetryStrategy(),
    )


def test_organizations_child_membership(oci_container: FlociOciContainer) -> None:
    import oci

    module = oci.tenant_manager_control_plane
    organizations = client(oci_container, module, "OrganizationClient")
    work_requests = client(oci_container, module, "WorkRequestClient")
    created = organizations.create_child_tenancy(
        module.models.CreateChildTenancyDetails(
            compartment_id=oci_container.get_tenancy_id(),
            tenancy_name="parity-" + uuid.uuid4().hex[:10],
            home_region=oci_container.get_region(),
            admin_email="admin@example.com",
            features=["SUBSCRIPTION_SHARING"],
        )
    )
    work = work_requests.get_work_request(created.headers["opc-work-request-id"]).data
    assert work.status == "SUCCEEDED"
    child = work.resources[0].identifier
    organization = organizations.list_organizations(oci_container.get_tenancy_id()).data.items[0]
    members = organizations.list_organization_tenancies(organization.id).data.items
    assert child in {member.tenancy_id for member in members}


def test_governance_rule_round_trip(oci_container: FlociOciContainer) -> None:
    import oci

    module = oci.governance_rules_control_plane
    rules = client(oci_container, module, "GovernanceRuleClient")
    created = rules.create_governance_rule(
        module.models.CreateGovernanceRuleDetails(
            compartment_id=oci_container.get_tenancy_id(),
            display_name="parity-regions",
            description="Local integration rule",
            type="ALLOWED_REGIONS",
            creation_option="TEMPLATE",
            template=module.models.AllowedRegionsTemplate(
                display_name="Parity region", regions=[oci_container.get_region()]
            ),
        )
    ).data
    try:
        assert rules.get_governance_rule(created.id).data.display_name == "parity-regions"
        assert created.id in {
            item.id
            for item in rules.list_governance_rules(
                compartment_id=oci_container.get_tenancy_id()
            ).data.items
        }
    finally:
        rules.delete_governance_rule(created.id)


def test_psql_shapes(oci_container: FlociOciContainer) -> None:
    import oci

    postgres = client(oci_container, oci.psql, "PostgresqlClient")
    assert "VM.Standard.E4.Flex" in {
        shape.shape
        for shape in postgres.list_shapes(compartment_id=oci_container.get_tenancy_id()).data.items
    }


def test_real_psql_tls_network_and_cleanup() -> None:
    import oci
    import pg8000.dbapi

    container = (
        FlociOciContainer(OCI_TEST_IMAGE)
        .disable_all_services()
        .with_psql_config(PsqlConfig(mock=False))
        .with_dedicated_network()
        .with_env("FLOCI_OCI_DOCKER_ENDPOINT_MODE", "published")
    )
    network_name = container.get_dedicated_network_name()
    with container:
        postgres = client(container, oci.psql, "PostgresqlClient")
        network = client(container, oci.core, "VirtualNetworkClient")
        docker = container.get_docker_client().client
        before = {item.id for item in docker.containers.list(all=True)}
        db_id = subnet_id = vcn_id = None
        try:
            vcn_id = network.create_vcn(
                oci.core.models.CreateVcnDetails(
                    compartment_id=container.get_tenancy_id(),
                    display_name="parity-vcn",
                    cidr_block="10.0.0.0/16",
                )
            ).data.id
            subnet_id = network.create_subnet(
                oci.core.models.CreateSubnetDetails(
                    compartment_id=container.get_tenancy_id(),
                    vcn_id=vcn_id,
                    display_name="parity-subnet",
                    cidr_block="10.0.1.0/24",
                )
            ).data.id
            db_id = postgres.create_db_system(
                oci.psql.models.CreateDbSystemDetails(
                    compartment_id=container.get_tenancy_id(),
                    display_name="parity-db",
                    db_version="16",
                    shape="PostgreSQL.VM.Standard.E4.Flex.2.32GB",
                    storage_details=oci.psql.models.OciOptimizedStorageDetails(
                        is_regionally_durable=True
                    ),
                    network_details=oci.psql.models.NetworkDetails(subnet_id=subnet_id),
                    credentials=oci.psql.models.Credentials(
                        username="admin_user",
                        password_details=oci.psql.models.PlainTextPasswordDetails(
                            password="BEstrO0ng_#11"
                        ),
                    ),
                )
            ).data.id
            deadline = time.monotonic() + 150
            while True:
                state = postgres.get_db_system(db_id).data.lifecycle_state
                if state == "ACTIVE":
                    break
                assert state != "FAILED", "PostgreSQL provisioning failed"
                assert time.monotonic() < deadline, state
                time.sleep(1)
            children = [
                item
                for item in docker.containers.list(
                    all=True,
                    filters={"label": f"floci_namespace={container.get_resource_namespace()}"},
                )
                if item.id not in before
            ]
            assert len(children) == 1
            children[0].reload()
            assert (
                container.get_dedicated_network_name()
                in children[0].attrs["NetworkSettings"]["Networks"]
            )
            details = postgres.get_connection_details(db_id).data
            context = ssl.create_default_context(cadata=details.ca_certificate)
            connection = pg8000.dbapi.connect(
                user="admin_user",
                password="BEstrO0ng_#11",
                host=details.primary_db_endpoint.fqdn,
                port=details.primary_db_endpoint.port,
                database="postgres",
                timeout=10,
                ssl_context=context,
            )
            try:
                cursor = connection.cursor()
                cursor.execute("SHOW server_version")
                assert cursor.fetchone()[0].startswith("16.")
            finally:
                connection.close()
        finally:
            primary_failure = sys.exc_info()[0] is not None
            try:
                if db_id:
                    postgres.delete_db_system(db_id)
                    deadline = time.monotonic() + 45
                    while True:
                        try:
                            deleted = (
                                postgres.get_db_system(db_id).data.lifecycle_state == "DELETED"
                            )
                        except oci.exceptions.ServiceError as exc:
                            if exc.status != 404:
                                raise
                            deleted = True
                        if deleted:
                            break
                        assert time.monotonic() < deadline, "Database deletion did not complete"
                        time.sleep(0.5)
                if subnet_id:
                    network.delete_subnet(subnet_id)
                if vcn_id:
                    network.delete_vcn(vcn_id)
            except Exception as exc:
                if not primary_failure:
                    raise
                warnings.warn(
                    f"PostgreSQL cleanup also failed: {exc}", RuntimeWarning, stacklevel=2
                )

    from docker.errors import NotFound

    with pytest.raises(NotFound):
        docker.networks.get(network_name)
