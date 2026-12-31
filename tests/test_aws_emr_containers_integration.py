"""EMR on EKS (EMR Containers) through boto3, mirroring Java's EmrContainersServiceTest."""

from __future__ import annotations

import time
import uuid
from contextlib import closing

import pytest

from floci.aws import FlociContainer
from floci.aws.config import EmrContainersConfig
from tests.images import TEST_IMAGE
from tests.test_followups import _client

pytestmark = pytest.mark.integration

ROLE = "arn:aws:iam::000000000000:role/emr-job"

# No EKS cluster of this name exists, so a job run fails the way AWS documents it.
EKS_CLUSTER = "no-such-eks-cluster"


def test_emr_containers_virtual_cluster_and_job_run_lifecycle() -> None:
    container = (
        FlociContainer(TEST_IMAGE)
        .disable_all_services()
        .with_emr_containers_config(EmrContainersConfig())
    )
    with container, closing(_client(container, "emr-containers")) as emr:
        cluster_id = emr.create_virtual_cluster(
            name=f"test-virtual-cluster-{int(time.time() * 1000)}",
            clientToken=str(uuid.uuid4()),
            containerProvider={
                "type": "EKS",
                "id": EKS_CLUSTER,
                "info": {"eksInfo": {"namespace": "spark"}},
            },
        )["id"]
        assert cluster_id

        cluster = emr.describe_virtual_cluster(id=cluster_id)["virtualCluster"]
        assert cluster["state"] == "RUNNING"
        assert cluster["containerProvider"]["info"]["eksInfo"]["namespace"] == "spark"
        running = emr.list_virtual_clusters(states=["RUNNING"])["virtualClusters"]
        assert cluster_id in [c["id"] for c in running]

        run_id = emr.start_job_run(
            virtualClusterId=cluster_id,
            name="pi",
            clientToken=str(uuid.uuid4()),
            executionRoleArn=ROLE,
            releaseLabel="emr-7.5.0-latest",
            jobDriver={"sparkSubmitJobDriver": {"entryPoint": "s3://bucket/pi.py"}},
        )["id"]
        run = emr.describe_job_run(virtualClusterId=cluster_id, id=run_id)["jobRun"]
        assert run["state"] == "FAILED"
        assert run["failureReason"] == "CLUSTER_UNAVAILABLE"
        runs = emr.list_job_runs(virtualClusterId=cluster_id)["jobRuns"]
        assert run_id in [r["id"] for r in runs]

        emr.delete_virtual_cluster(id=cluster_id)
        running = emr.list_virtual_clusters(states=["RUNNING"])["virtualClusters"]
        assert cluster_id not in [c["id"] for c in running]
