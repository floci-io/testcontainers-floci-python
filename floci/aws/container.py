"""FlociContainer: Testcontainers module for the Floci local AWS emulator."""

from __future__ import annotations

from typing import Any

from floci.aws.config import SERVICE_CONFIGS
from floci.aws.config.services import (
    AccessAnalyzerConfig,
    AccountConfig,
    AcmConfig,
    AmazonMqConfig,
    ApiGatewayConfig,
    ApiGatewayV2Config,
    AppConfigConfig,
    AppConfigDataConfig,
    AppIntegrationsConfig,
    ApplicationAutoScalingConfig,
    AppSyncConfig,
    ApsConfig,
    AthenaConfig,
    BackupConfig,
    BatchConfig,
    BcmDataExportsConfig,
    BcmPricingCalculatorConfig,
    BedrockAgentCoreConfig,
    BedrockAgentCoreControlConfig,
    BedrockConfig,
    BedrockRuntimeConfig,
    BudgetsConfig,
    CloudControlConfig,
    CloudFormationConfig,
    CloudFrontConfig,
    CloudHsmV2Config,
    CloudMapConfig,
    CloudTrailConfig,
    CloudWatchLogsConfig,
    CloudWatchMetricsConfig,
    CodeArtifactConfig,
    CodeBuildConfig,
    CodeDeployConfig,
    CodeGuruReviewerConfig,
    CodePipelineConfig,
    CognitoConfig,
    CognitoIdentityConfig,
    ComprehendConfig,
    ConfigServiceConfig,
    ConnectConfig,
    ControlCatalogConfig,
    ControlTowerConfig,
    CostExplorerConfig,
    CurConfig,
    DataSyncConfig,
    DetectiveConfig,
    DlmConfig,
    DmsConfig,
    DocumentDbConfig,
    DsqlConfig,
    DynamoDbConfig,
    Ec2Config,
    Ec2InstanceConnectConfig,
    EcrConfig,
    EcsConfig,
    EfsConfig,
    EksConfig,
    ElastiCacheConfig,
    ElasticBeanstalkConfig,
    ElbConfig,
    ElbV2Config,
    EmrConfig,
    EmrContainersConfig,
    EmrServerlessConfig,
    EventBridgeConfig,
    EventBridgeV2Config,
    FirehoseConfig,
    FisConfig,
    GlobalAcceleratorConfig,
    GlueConfig,
    GuardDutyConfig,
    IamConfig,
    IdentityStoreConfig,
    Inspector2Config,
    IotConfig,
    IotDataConfig,
    KinesisAnalyticsConfig,
    KinesisConfig,
    KmsConfig,
    LakeFormationConfig,
    LambdaConfig,
    LightsailConfig,
    Macie2Config,
    MarketplaceConfig,
    MemoryDbConfig,
    MskConfig,
    MwaaConfig,
    NeptuneConfig,
    NetworkFirewallConfig,
    OamConfig,
    OpenSearchConfig,
    OrganizationsConfig,
    PaymentCryptographyConfig,
    PipesConfig,
    PricingConfig,
    QuickSightConfig,
    RamConfig,
    RdsConfig,
    RdsDataConfig,
    RedshiftConfig,
    RedshiftDataConfig,
    RedshiftServerlessConfig,
    RekognitionConfig,
    ResourceExplorer2Config,
    ResourceGroupsConfig,
    ResourceGroupsTaggingConfig,
    Route53Config,
    Route53ResolverConfig,
    RumConfig,
    S3Config,
    S3TablesConfig,
    S3VectorsConfig,
    SageMakerConfig,
    SchedulerConfig,
    SecretsManagerConfig,
    SecurityHubConfig,
    ServiceCatalogConfig,
    ServiceQuotasConfig,
    SesConfig,
    SesV2Config,
    SignerConfig,
    SnsConfig,
    SqsConfig,
    SsmConfig,
    SsoAdminConfig,
    SsoOidcConfig,
    StepFunctionsConfig,
    SwfConfig,
    TextractConfig,
    TimestreamInfluxDbConfig,
    TranscribeConfig,
    TransferFamilyConfig,
    TranslateConfig,
    VerifiedPermissionsConfig,
    WafV2Config,
    XrayConfig,
)
from floci.aws.config.top_level import StorageConfig, TlsConfig
from floci.core import (
    CONTRACT_HEALTH_PATH,
    CONTRACT_INIT_PATH,
    CONTRACT_RESET_PATH,
    CloudDescriptor,
    ControlPlanePaths,
    FlociBaseContainer,
    HostSetting,
    SocketService,
)
from floci.core.descriptor import Setting


def _needs_docker_runner(setting: Setting) -> bool:
    mode = setting("RUNNER_MODE")
    return mode is not None and mode.strip().lower() == "docker"


def _appsync_spawns(setting: Setting) -> bool:
    return setting("GRAPHQL_URL") is None or (
        (setting("JS_RUNTIME_ENABLED") or "true").lower() != "false"
        and setting("JS_RUNTIME_URL") is None
    )


def _cedar_spawns(setting: Setting) -> bool:
    return setting("CEDAR_URL") is None


def _dsql_spawns(setting: Setting) -> bool:
    backend = setting("BACKEND")
    return backend is None or backend.strip().lower() == "docker"


DEFAULT_IMAGE = "floci/floci"
DEFAULT_TAG = "latest"

AWS = CloudDescriptor(
    name="aws",
    image=DEFAULT_IMAGE,
    port=4566,
    env_prefix="FLOCI_",
    health_path=CONTRACT_HEALTH_PATH,
    reset_path=CONTRACT_RESET_PATH,
    log_level_env="QUARKUS_LOG_CATEGORY__IO_GITHUB_HECTORVENT__LEVEL",
    # Services that spawn sibling containers, mirroring requiresDockerSocket() in the Java module.
    socket_services=(
        SocketService("AMAZONMQ", mockable=True),
        SocketService("APPSYNC", spawns=_appsync_spawns),
        SocketService("BATCH", spawns=_needs_docker_runner),
        SocketService("CODEARTIFACT"),
        SocketService("DOCDB", mockable=True),
        SocketService("DSQL", mockable=True, spawns=_dsql_spawns),
        SocketService("KINESIS_ANALYTICS", mockable=True),
        SocketService("MEMORYDB", mockable=True),
        SocketService("MWAA", mockable=True),
        SocketService("REDSHIFT"),
        SocketService("SAGEMAKER"),
        SocketService("TIMESTREAM_INFLUXDB", mockable=True),
        SocketService("VERIFIEDPERMISSIONS", spawns=_cedar_spawns),
        SocketService("ATHENA", mockable=True),
        SocketService("CODEBUILD"),
        SocketService("EC2", mockable=True),
        SocketService("ECR"),
        SocketService("ECS", mockable=True),
        SocketService("EKS", mockable=True),
        SocketService("ELASTICACHE"),
        SocketService("EMR", spawns=_needs_docker_runner),
        SocketService("EMRSERVERLESS", spawns=_needs_docker_runner),
        SocketService("EMRCONTAINERS", spawns=_needs_docker_runner),
        SocketService("GLUE", spawns=_needs_docker_runner),
        SocketService("LAMBDA"),
        SocketService("MSK", mockable=True),
        SocketService("NEPTUNE"),
        SocketService("OPENSEARCH", mockable=True),
        SocketService("RDS"),
    ),
    # RDS clients connect to the endpoint the API returns, so it must be reachable from the host.
    host_settings=(HostSetting("RDS", "ENDPOINT_HOST"),),
    # Images before 2.6.0 serve the same health, init and reset, but the certificate only as
    # the CA bundle.
    legacy=ControlPlanePaths(
        health=CONTRACT_HEALTH_PATH,
        reset=CONTRACT_RESET_PATH,
        tls_cert="/_floci/ca.pem",
        init=CONTRACT_INIT_PATH,
    ),
    base_url_env="FLOCI_BASE_URL",
    hostname_env="FLOCI_HOSTNAME",
)


class FlociContainer(FlociBaseContainer):
    """Testcontainers wrapper for the Floci local AWS emulator.

    Example::

        with FlociContainer() as floci:
            s3 = boto3.client(
                "s3",
                endpoint_url=floci.get_endpoint(),
                region_name=floci.get_region(),
                aws_access_key_id=floci.get_access_key(),
                aws_secret_access_key=floci.get_secret_key(),
            )

    The host Docker socket is mounted only while an enabled service needs it (Lambda, RDS,
    ElastiCache, ECS, ...); see :meth:`with_docker_socket` to force it either way.
    """

    DESCRIPTOR = AWS
    PORT = 4566
    DEFAULT_REGION = "us-east-1"
    DEFAULT_AVAILABILITY_ZONE = "us-east-1a"
    DEFAULT_ACCOUNT_ID = "000000000000"
    DEFAULT_ACCESS_KEY = "test"
    DEFAULT_SECRET_KEY = "test"
    STARTUP_TIMEOUT = 30

    def __init__(self, image: str = f"{DEFAULT_IMAGE}:{DEFAULT_TAG}", **kwargs: Any) -> None:
        super().__init__(image, **kwargs)
        self._region = self.DEFAULT_REGION
        self._availability_zone = self.DEFAULT_AVAILABILITY_ZONE
        self._account_id = self.DEFAULT_ACCOUNT_ID
        self._access_key = self.DEFAULT_ACCESS_KEY
        self._secret_key = self.DEFAULT_SECRET_KEY

        self.with_env("FLOCI_DEFAULT_REGION", self._region)
        self.with_env("FLOCI_DEFAULT_ACCOUNT_ID", self._account_id)
        self.with_env("FLOCI_DEFAULT_AVAILABILITY_ZONE", self._availability_zone)

    # ------------------------------------------------------------------
    # Connection properties
    # ------------------------------------------------------------------

    def get_region(self) -> str:
        return self._region

    def get_access_key(self) -> str:
        return self._access_key

    def get_secret_key(self) -> str:
        return self._secret_key

    def get_account_id(self) -> str:
        return self._account_id

    def get_availability_zone(self) -> str:
        return self._availability_zone

    # ------------------------------------------------------------------
    # General configuration
    # ------------------------------------------------------------------

    def with_region(self, region: str) -> FlociContainer:
        self._region = region
        self.with_env("FLOCI_DEFAULT_REGION", region)
        return self

    def with_account_id(self, account_id: str) -> FlociContainer:
        self._account_id = account_id
        self.with_env("FLOCI_DEFAULT_ACCOUNT_ID", account_id)
        return self

    def with_availability_zone(self, zone: str) -> FlociContainer:
        self._availability_zone = zone
        self.with_env("FLOCI_DEFAULT_AVAILABILITY_ZONE", zone)
        return self

    def with_access_key(self, access_key: str) -> FlociContainer:
        self._access_key = access_key
        return self

    def with_secret_key(self, secret_key: str) -> FlociContainer:
        self._secret_key = secret_key
        return self

    # ------------------------------------------------------------------
    # Top-level configuration helpers
    # ------------------------------------------------------------------

    def with_tls_config(self, config: TlsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_storage_config(self, config: StorageConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    # ------------------------------------------------------------------
    # Service configuration helpers
    # ------------------------------------------------------------------

    def with_acm_config(self, config: AcmConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_api_gateway_config(self, config: ApiGatewayConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_api_gateway_v2_config(self, config: ApiGatewayV2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_app_config_config(self, config: AppConfigConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_app_config_data_config(self, config: AppConfigDataConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_athena_config(self, config: AthenaConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_bedrock_runtime_config(self, config: BedrockRuntimeConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cloud_formation_config(self, config: CloudFormationConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cloud_watch_logs_config(self, config: CloudWatchLogsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cloud_watch_metrics_config(self, config: CloudWatchMetricsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_code_build_config(self, config: CodeBuildConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_code_deploy_config(self, config: CodeDeployConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cognito_config(self, config: CognitoConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_dynamo_db_config(self, config: DynamoDbConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_ec2_config(self, config: Ec2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_ecr_config(self, config: EcrConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_ecs_config(self, config: EcsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_eks_config(self, config: EksConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_elasti_cache_config(self, config: ElastiCacheConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_elb_v2_config(self, config: ElbV2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_event_bridge_config(self, config: EventBridgeConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_firehose_config(self, config: FirehoseConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_glue_config(self, config: GlueConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_iam_config(self, config: IamConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_kinesis_config(self, config: KinesisConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_kms_config(self, config: KmsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_lambda_config(self, config: LambdaConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_msk_config(self, config: MskConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_open_search_config(self, config: OpenSearchConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_pipes_config(self, config: PipesConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_rds_config(self, config: RdsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_resource_groups_tagging_config(
        self, config: ResourceGroupsTaggingConfig
    ) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_s3_config(self, config: S3Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_scheduler_config(self, config: SchedulerConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_secrets_manager_config(self, config: SecretsManagerConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_ses_config(self, config: SesConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_ses_v2_config(self, config: SesV2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_sns_config(self, config: SnsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_sqs_config(self, config: SqsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_ssm_config(self, config: SsmConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_step_functions_config(self, config: StepFunctionsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_backup_config(self, config: BackupConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_route53_config(self, config: Route53Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_textract_config(self, config: TextractConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_transfer_family_config(self, config: TransferFamilyConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_access_analyzer_config(self, config: AccessAnalyzerConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_account_config(self, config: AccountConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_app_integrations_config(self, config: AppIntegrationsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_aps_config(self, config: ApsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_bcm_pricing_calculator_config(
        self, config: BcmPricingCalculatorConfig
    ) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_bedrock_config(self, config: BedrockConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_bedrock_agent_core_control_config(
        self, config: BedrockAgentCoreControlConfig
    ) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_budgets_config(self, config: BudgetsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cloud_hsm_v2_config(self, config: CloudHsmV2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_code_guru_reviewer_config(self, config: CodeGuruReviewerConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cognito_identity_config(self, config: CognitoIdentityConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_comprehend_config(self, config: ComprehendConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_config_service_config(self, config: ConfigServiceConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_connect_config(self, config: ConnectConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_control_catalog_config(self, config: ControlCatalogConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_data_sync_config(self, config: DataSyncConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_detective_config(self, config: DetectiveConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_dlm_config(self, config: DlmConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_dms_config(self, config: DmsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_ec2_instance_connect_config(self, config: Ec2InstanceConnectConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_efs_config(self, config: EfsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_elastic_beanstalk_config(self, config: ElasticBeanstalkConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_event_bridge_v2_config(self, config: EventBridgeV2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_fis_config(self, config: FisConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_global_accelerator_config(self, config: GlobalAcceleratorConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_guard_duty_config(self, config: GuardDutyConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_inspector2_config(self, config: Inspector2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_iot_data_config(self, config: IotDataConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_lake_formation_config(self, config: LakeFormationConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_lightsail_config(self, config: LightsailConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_macie2_config(self, config: Macie2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_marketplace_config(self, config: MarketplaceConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_network_firewall_config(self, config: NetworkFirewallConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_oam_config(self, config: OamConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_payment_cryptography_config(self, config: PaymentCryptographyConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_ram_config(self, config: RamConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_rekognition_config(self, config: RekognitionConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_resource_explorer2_config(self, config: ResourceExplorer2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_resource_groups_config(self, config: ResourceGroupsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_route53_resolver_config(self, config: Route53ResolverConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_rum_config(self, config: RumConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_s3_tables_config(self, config: S3TablesConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_s3_vectors_config(self, config: S3VectorsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_security_hub_config(self, config: SecurityHubConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_service_catalog_config(self, config: ServiceCatalogConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_sso_admin_config(self, config: SsoAdminConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_transcribe_config(self, config: TranscribeConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_translate_config(self, config: TranslateConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_waf_v2_config(self, config: WafV2Config) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_xray_config(self, config: XrayConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_amazon_mq_config(self, config: AmazonMqConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_application_auto_scaling_config(
        self, config: ApplicationAutoScalingConfig
    ) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_app_sync_config(self, config: AppSyncConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_batch_config(self, config: BatchConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_bcm_data_exports_config(self, config: BcmDataExportsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_bedrock_agent_core_config(self, config: BedrockAgentCoreConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cost_explorer_config(self, config: CostExplorerConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cloud_control_config(self, config: CloudControlConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cloud_front_config(self, config: CloudFrontConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cloud_map_config(self, config: CloudMapConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cloud_trail_config(self, config: CloudTrailConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_code_artifact_config(self, config: CodeArtifactConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_code_pipeline_config(self, config: CodePipelineConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_control_tower_config(self, config: ControlTowerConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_cur_config(self, config: CurConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_document_db_config(self, config: DocumentDbConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_dsql_config(self, config: DsqlConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_elb_config(self, config: ElbConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_emr_config(self, config: EmrConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_emr_serverless_config(self, config: EmrServerlessConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_emr_containers_config(self, config: EmrContainersConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_identity_store_config(self, config: IdentityStoreConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_iot_config(self, config: IotConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_kinesis_analytics_config(self, config: KinesisAnalyticsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_memory_db_config(self, config: MemoryDbConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_mwaa_config(self, config: MwaaConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_neptune_config(self, config: NeptuneConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_organizations_config(self, config: OrganizationsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_pricing_config(self, config: PricingConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_quick_sight_config(self, config: QuickSightConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_rds_data_config(self, config: RdsDataConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_redshift_config(self, config: RedshiftConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_redshift_data_config(self, config: RedshiftDataConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_redshift_serverless_config(self, config: RedshiftServerlessConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_sage_maker_config(self, config: SageMakerConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_service_quotas_config(self, config: ServiceQuotasConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_signer_config(self, config: SignerConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_sso_oidc_config(self, config: SsoOidcConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_swf_config(self, config: SwfConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_timestream_influx_db_config(self, config: TimestreamInfluxDbConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def with_verified_permissions_config(self, config: VerifiedPermissionsConfig) -> FlociContainer:
        self.with_service_config(config)
        return self

    def disable_all_services(self) -> FlociContainer:
        """Disable every service, including EC2's independent Auto Scaling switch."""
        for factory in SERVICE_CONFIGS:
            config = factory(enabled=False)
            if isinstance(config, Ec2Config):
                config.auto_scaling_enabled = False
            self.with_service_config(config)
        return self
