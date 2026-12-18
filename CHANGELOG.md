# Change Log

All notable changes to this project will be documented in this file.

Released versions are freely available for your use from the public S3 bucket `63klabs` and mirrored for deployment in US regions:

- `63klabs` (us-east-2)
- `63klabs-atlas-us-east-1`
- `63klabs-zenith-us-east-2`
- `63klabs-fabric-us-west-1`
- `63klabs-orbit-us-west-2`

When deploying to other regions you may need to [self-host under certain deployment scenarios](https://github.com/63Klabs/atlantis-platform-admin).

The Atlantis Templates Repository is free and open source. Templates and build/deploy scripts for both CodePipeline and GitHub Pipeline are available from the [Atlantis SAM Templates repository on GitHub](https://github.com/63Klabs/atlantis-sam-templates).

## v0.0.49 (2026-12-18)

### Added

- **Pipeline: modules/pipeline/cloudformation-svc-role.yml** Added `sid: LambdaLayersGetLayerForPowertoolsTypeScriptV2FromAWS` with `Action: lambda:GetLayerVersion` and `Resource: arn:aws:lambda:${AWS::Region}:094274105915:layer:AWSLambdaPowertoolsTypeScriptV2:*` so that the PowerTools layer can be used. 

## v0.0.48 (2026-12-09)

### Fixed
- **Network: template-network-route53-cloudfront-s3-apigw.yml v0.2.1** [Spec: 0-0-48-network-template-allowedpattern-yaml-escape](.kiro/specs/0-0-48-network-template-allowedpattern-yaml-escape/) - The `StaticOriginPath` and `ApiOriginPath` `AllowedPattern` values no longer use the YAML 1.2 `\/` escape, which CloudFormation's own YAML parser rejects (`YAML not well-formed (line 354, column 27)`). Both patterns now use a plain `/`. Deployments through the Atlantis CLI and SAM CLI were not affected. The decoded pattern (`^$|^/$|^/[a-zA-Z0-9/_-]+[^/]$`) and the accepted values are unchanged, and a unit test now rejects the `\/` escape in all `templates/v2` files. v0.2.1 ends development mode for this template, so later breaking changes require a new versioned file.
- **CloudWatch Logs Log Group ARN Change** [Spec: 0-0-48-cloudwatch-logs-iam-action-changes-from-aws](.kiro/specs/0-0-48-cloudwatch-logs-iam-action-changes-from-aws/) addresses [#12](https://github.com/63Klabs/atlantis-sam-templates/issues/12) and the `logs:DescribeLogGroups` part of [#13](https://github.com/63Klabs/atlantis-sam-templates/issues/13) - AWS is changing how CloudWatch Logs authorizes log group actions, so actions that act on a log group (such as `logs:CreateLogGroup`) must be granted on the log group ARN instead of the log stream ARN, and `logs:DescribeLogGroups` must be granted on `*`. The pipeline and management roles now include statements in the new form, and every existing statement is kept, so no access is lost before or after AWS begins enforcing the change.
  - Modules: codebuild-service-role.yml, postdeploy-service-role.yml, promote-service-role.yml - Added `Allow*ToManageItsLogGroup` (`logs:*` on the plain log group ARN); the existing log stream ARN statement is unchanged
  - Modules: cloudformation-svc-role.yml, storage-mgmt-role.yml, pipeline-mgmt-role.yml - Added `LogGroupsDescribeAll` (`logs:DescribeLogGroups` on `*`; the action has no resource type)
  - Pipeline: template-pipeline.yml v2.0.25, template-pipeline-github.yml v2.0.7, template-pipeline-s3-source.yml v2.0.2, template-pipeline-build-only.yml v2.0.8 - Version bumps for the module changes
  - Account: prefix-based-infrastructure.yml v2.0.3 - Version bump for the management role changes
  - Service Role: template-service-role-pipeline.yml v0.0.20, template-service-role-storage.yml v0.0.5 - Version bumps for the management role changes
  - Documentation: [docs/end-user/cloudwatch-logs-log-group-arn-change.md](docs/end-user/cloudwatch-logs-log-group-arn-change.md) - New developer advisory explaining the change, how to find affected roles and application templates, and how to update application templates
  - Documentation: template-pipeline-github-README.md - Added the missing PostDeploy stage documentation (parameters, resources, conditions, pipeline structure, example, troubleshooting)
- **CodeBuild CRUD Policy: Read Projects by Name** [Spec: 0-0-48-codebuild-crud-policy-batchgetprojects-tag](.kiro/specs/0-0-48-codebuild-crud-policy-batchgetprojects-tag/) addresses [#14](https://github.com/63Klabs/atlantis-sam-templates/issues/14) and [#15](https://github.com/63Klabs/atlantis-sam-templates/issues/15) - Stacks that add an `AWS::CodeBuild::Project` through a pipeline that attaches the account-wide CodeBuild CRUD policy failed with `AccessDenied` for `codebuild:BatchGetProjects` on the new project, because the policy allowed that action only on projects that already carry the `atlantis:ApplicationDeploymentId` tag, and a project that does not exist yet has no tags. The policy now also allows `BatchGetProjects` on projects whose name starts with the caller's deployment ID. No other permission changed. A follow-up audit of all `pipeline-policies` managed policies is tracked in [#18](https://github.com/63Klabs/atlantis-sam-templates/issues/18).
  - Modules: pipeline-policies/codebuild-crud.yml - Added `CodeBuildReadOwnDeploymentByName` (`codebuild:BatchGetProjects` on `project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*`, no tag condition); `CodeBuildManageWithTagMatch` is unchanged
  - Account: account-wide-infrastructure.yml v2.1.0 - Policy names corrected from `ProjectPipeline-` to the real `ManagedPolicyForPipeline-` names in the `OrgPrefix` description and the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` outputs, and the five policy exports renamed (see Breaking Changes); date-only header bump, development mode
  - Documentation: account-wide-infrastructure-README.md, account/README.md - Corrected the CodeBuild and Cognito policy names, ARN examples (including `RolePath`), and export names; documented the read-by-name statement and its tag and naming requirements; added a migration section
- **Management Roles: EventBridge Rule Read Access** [Spec: 0-0-48-pipeline-mgmt-role-missing-events](.kiro/specs/0-0-48-pipeline-mgmt-role-missing-events/) addresses the `events:` part of [#13](https://github.com/63Klabs/atlantis-sam-templates/issues/13) - The pipeline and storage management roles could manage EventBridge rules named `<Prefix>-*` but lacked `events:ListTargetsByRule` and `events:ListTagsForResource`, so CloudFormation Early Validation reported the name conflict check for `AWS::Events::Rule` as `SKIPPED`, and a real conflict surfaced only during stack creation. Both read actions are now granted on the same `rule/${Prefix}-*` resource. The `AWS::Events::Rule` resource handler also uses them to read rules, and uses `events:ListTargetsByRule` to delete them. The `logs:DescribeLogGroups` part of #13 is covered by the CloudWatch Logs entry above.
  - Modules: pipeline-mgmt-role.yml, storage-mgmt-role.yml - Added `events:ListTargetsByRule` and `events:ListTagsForResource` to `ManageEventRulesByResourcePrefix`
  - Account: prefix-based-infrastructure.yml v2.0.4 - Version bump for the management role changes
  - Service Role: template-service-role-pipeline.yml v0.0.21, template-service-role-storage.yml v0.0.6 - Version bumps for the management role changes
  - Documentation: prefix-based-infrastructure-README.md, template-service-role-pipeline-README.md, template-service-role-storage-README.md - Listed the two read actions and the new versions

### Breaking Changes
- **Account: account-wide-infrastructure.yml v2.1.0** [Spec: 0-0-48-codebuild-crud-policy-batchgetprojects-tag](.kiro/specs/0-0-48-codebuild-crud-policy-batchgetprojects-tag/) - The five policy ARN exports were renamed from `<OrgPrefix>-ProjectPipeline-<Policy>-Arn` to `<OrgPrefix>-ManagedPolicyForPipeline-<Policy>-Arn` (`CodeBuildCrud`, `CognitoCrud`, `SecretsReadDeployment`, `SecretsReadApplication`, `SecretsReadPrefix`), and the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` output values changed from `<OrgPrefix>-ProjectPipeline-<Policy>` to the real policy names `<OrgPrefix>-ManagedPolicyForPipeline-<Policy>`. The old output values never named a real policy. No template in this repository imports these exports. A stack that imports an old export name blocks the account-wide stack update until it is switched to the new name. Applied in place per the template's development-mode governance (v2.1.0, PATCH 0); no new versioned file.
  - **Migration Guide:** [docs/templates/v2/account/account-wide-infrastructure-README.md#migration-from-v0047-names](docs/templates/v2/account/account-wide-infrastructure-README.md#migration-from-v0047-names)

### Update-Time Notes
- **CloudWatch Logs log group ARN change: redeploy before April 26, 2027** [Spec: 0-0-48-cloudwatch-logs-iam-action-changes-from-aws](.kiro/specs/0-0-48-cloudwatch-logs-iam-action-changes-from-aws/)
  - Redeploy every pipeline stack before April 26, 2027. The new statements reach the CloudFormation, CodeBuild, PostDeploy, and Promote roles only when the pipeline stack is updated
  - Redeploy each prefix-based stack (`prefix-based-infrastructure.yml`) before April 26, 2027. If you still use the deprecated `template-service-role-pipeline.yml` and `template-service-role-storage.yml` stacks, redeploy those instead
  - If you host the templates and modules in your own S3 bucket, sync the updated modules to the bucket first. A redeploy from an unsynced bucket succeeds but keeps the old statements
  - After the prefix-based stack is updated, CloudFormation Early Validation checks pipeline log groups and reports real name conflicts at change set creation
  - Developers update their application templates by following the advisory [docs/end-user/cloudwatch-logs-log-group-arn-change.md](docs/end-user/cloudwatch-logs-log-group-arn-change.md)
- **CodeBuild CRUD policy and renamed policy exports** [Spec: 0-0-48-codebuild-crud-policy-batchgetprojects-tag](.kiro/specs/0-0-48-codebuild-crud-policy-batchgetprojects-tag/)
  - If you host the templates and modules in your own S3 bucket, sync `templates/v2/modules/pipeline-policies/codebuild-crud.yml` first. An update from an unsynced bucket succeeds but keeps the old policy
  - Before the update, run `aws cloudformation list-imports --export-name <old name>` for each of the five old `-ProjectPipeline-` export names. The update fails for any export that another stack imports. Switch importers and scripts to the new names first
  - Then update the account-wide stack (`account-wide-infrastructure.yml`) in each account. Pipeline stacks need no update; attached roles get the new statement immediately
  - The read-by-name statement requires the `atlantis:ApplicationDeploymentId` tag on the pipeline CloudFormation service role and project names that start with `<Prefix>-<ProjectId>-<StageId>-`
- **EventBridge rule read access for management roles** [Spec: 0-0-48-pipeline-mgmt-role-missing-events](.kiro/specs/0-0-48-pipeline-mgmt-role-missing-events/)
  - If you host the templates and modules in your own S3 bucket, sync `templates/v2/modules/management-roles/pipeline-mgmt-role.yml` and `storage-mgmt-role.yml` first. An update from an unsynced bucket succeeds but keeps the old statements
  - Then redeploy each prefix-based stack (`prefix-based-infrastructure.yml`), or the deprecated `template-service-role-pipeline.yml` and `template-service-role-storage.yml` stacks. Pipeline and storage stacks need no update
  - After the update, CloudFormation Early Validation checks EventBridge rules and reports real rule name conflicts at change set creation

## v0.0.47 (2026-11-12)

### Added
- **Secrets Manager Read Managed Policies (Tag-Matched)** [Spec: 0-0-47-secrets-read-managed-policy](.kiro/specs/0-0-47-secrets-read-managed-policy/) - Added three account-wide, read-only IAM managed policies that let a pipeline role read only the Secrets Manager secrets whose tag matches the same tag on the calling role (attribute-based access control). Attach an exported policy ARN to the `CloudFormationSvcRoleIncludeManagedPolicyArns`, `CodeBuildSvcRoleIncludeManagedPolicyArns`, or `PostDeploySvcRoleIncludeManagedPolicyArns` parameter of a pipeline stack. Each policy contains a single statement that allows exactly `secretsmanager:GetSecretValue` and `secretsmanager:DescribeSecret`, guarded by a tag-match condition (`aws:ResourceTag/<key>` equals `${aws:PrincipalTag/<key>}`) and a tag-presence condition (`Null` is `"false"` for both the principal tag and the resource tag, so untagged roles and secrets get no access). `secretsmanager:ListSecrets` and `secretsmanager:BatchGetSecretValue` are not granted.
  - Account: account-wide-infrastructure.yml v2.1.0 - Added three `AWS::Include` managed policy resources, three exported policy ARN outputs, and three policy name outputs (no exports). No parameters were added, and no existing parameter, resource, output, or export changed
  - Modules: pipeline-policies/secrets-read-deployment.yml - Managed policy `${OrgPrefix}-ManagedPolicyForPipeline-SecretsReadDeployment`, matched on the `atlantis:ApplicationDeploymentId` tag (one deployment); export `${OrgPrefix}-ProjectPipeline-SecretsReadDeployment-Arn`
  - Modules: pipeline-policies/secrets-read-application.yml - Managed policy `${OrgPrefix}-ManagedPolicyForPipeline-SecretsReadApplication`, matched on the `atlantis:Application` tag (all stages of one application); export `${OrgPrefix}-ProjectPipeline-SecretsReadApplication-Arn`
  - Modules: pipeline-policies/secrets-read-prefix.yml - Managed policy `${OrgPrefix}-ManagedPolicyForPipeline-SecretsReadPrefix`, matched on the `atlantis:Prefix` tag (all applications under one prefix); export `${OrgPrefix}-ProjectPipeline-SecretsReadPrefix-Arn`

### Update-Time Notes
- **Secrets read managed policies require matching `atlantis:*` tags** [Spec: 0-0-47-secrets-read-managed-policy](.kiro/specs/0-0-47-secrets-read-managed-policy/)
  - No pipeline template changed. The policies take effect only when an exported ARN is passed to a pipeline stack's `*SvcRoleIncludeManagedPolicyArns` parameter
  - Both the role and the secret must carry the matching tag, or access is denied. `atlantis:ApplicationDeploymentId` = `<Prefix>-<ProjectId>-<StageId>`, `atlantis:Application` = `<Prefix>-<ProjectId>`, and `atlantis:Prefix` = `<Prefix>`

## v0.0.46 (2026-11-09)

### Added
- **API Origin Protection (Origin Secret Header)** [Spec: 0-0-46-network-template-apioriginprotection-origin](.kiro/specs/0-0-46-network-template-apioriginprotection-origin/) - Added opt-in protection for an API Gateway origin behind CloudFront. When enabled, CloudFront adds the `X-Atlantis-Origin-Secret` header to every origin request to the API, overwriting any viewer-sent header of the same name. The value comes from the Secrets Manager secret `<Prefix>-<ProjectId>-<StageId>-OriginSecret`, which the application stack creates; the application accepts requests only when the header matches. Default behavior is unchanged (`ApiOriginProtection="false"`).
  - Network: template-network-route53-cloudfront-s3-apigw.yml v0.2.0 - Added `ApiOriginProtection` (default `"false"`), the `ApiOriginSecretRevision` rotation parameter (optional; when set, it is included in the distribution `Comment` so that changing it makes CloudFormation re-resolve the secret), an `API Origin Protection` parameter group, a `UseApiOriginProtection` condition, a `Rules` section requiring `ApiGatewayId` and an empty `DomainForApiGateway` when protection is enabled, and `OriginCustomHeaders` on the API origin using a versionless `{{resolve:secretsmanager:...}}` dynamic reference
  - Modules: network-cloudfront-mgmt-policy.yml - Added the `SecretsManagerOriginSecretRead` statement granting `secretsmanager:GetSecretValue` on `${Prefix}-*-OriginSecret-??????` in the stack's account and region, so the network service role can resolve the dynamic reference
  - Modules: cloudformation-svc-role.yml - Added the `SecretsManagerCRUDThisDeploymentOnly` statement (create, update, delete, put value, describe, tag, and untag on `${Prefix}-${ProjectId}-${StageId}-*` secrets; no `GetSecretValue`) and the `SecretsManagerGetRandomPassword` statement (`secretsmanager:GetRandomPassword`, which has no resource type), so the application stack can create its origin secret with `GenerateSecretString`
  - Pipeline: template-pipeline.yml v2.0.24, template-pipeline-github.yml v2.0.6, template-pipeline-s3-source.yml v2.0.1 - Version bumps for the `cloudformation-svc-role.yml` module change
  - Documentation: docs/end-user/api-ingress-standard.md - New API ingress page covering Regional vs edge-optimized APIs, viewer address handling, the origin secret pattern, rotation steps, who can read the value, and optional web ACL enforcement

### Changed
- **Viewer Minimum TLS Version** [Spec: 0-0-46-network-template-apioriginprotection-origin](.kiro/specs/0-0-46-network-template-apioriginprotection-origin/)
  - Network: template-network-route53-cloudfront-s3-apigw.yml v0.2.0 - Added the `ViewerMinimumTlsVersion` parameter (default `TLSv1.2_2021`) in the `Routing for CloudFront` group; it sets `MinimumProtocolVersion` on the `ViewerCertificate` when a custom domain (alias certificate) is used. See Breaking Changes
- **Documentation of the Distribution-Wide 403/404 Error Rewrite** [Spec: 0-0-46-network-template-apioriginprotection-origin](.kiro/specs/0-0-46-network-template-apioriginprotection-origin/)
  - Documentation: template-network-route53-cloudfront-s3-apigw-README.md, api-ingress-standard.md - Documented that the `CustomErrorResponses` rewrite of 403 and 404 responses applies to the whole distribution when a static origin exists, including API responses
- **Removed Origin-Event Function Associations** [Spec: 0-0-46-network-template-apioriginprotection-origin](.kiro/specs/0-0-46-network-template-apioriginprotection-origin/)
  - Network: template-network-route53-cloudfront-s3-apigw.yml v0.2.0 - Removed the `origin-request` and `origin-response` `FunctionAssociations` from the static and API behaviors, because CloudFront Functions run only on viewer events and these associations never worked, and removed the four conditions that referenced them (`HasStaticFunctionOriginRequest`, `HasStaticFunctionOriginResponse`, `HasApiFunctionOriginRequest`, `HasApiFunctionOriginResponse`). Viewer-request and viewer-response associations are unchanged

### Deprecated
- **Origin-Event CloudFront Function Parameters** [Spec: 0-0-46-network-template-apioriginprotection-origin](.kiro/specs/0-0-46-network-template-apioriginprotection-origin/)
  - Network: template-network-route53-cloudfront-s3-apigw.yml v0.2.0 - `CloudFrontStaticFunctionOriginRequest`, `CloudFrontStaticFunctionOriginResponse`, `CloudFrontApiFunctionOriginRequest`, and `CloudFrontApiFunctionOriginResponse` are deprecated and their values are ignored. The parameters remain defined so existing stacks and parameter files continue to work

### Breaking Changes
- **Network: template-network-route53-cloudfront-s3-apigw.yml v0.2.0** [Spec: 0-0-46-network-template-apioriginprotection-origin](.kiro/specs/0-0-46-network-template-apioriginprotection-origin/) - For distributions with a custom domain, the minimum viewer TLS version changes from the implicit `TLSv1` to `TLSv1.2_2021` (the new `ViewerMinimumTlsVersion` default). Clients that do not support TLS 1.2 stop connecting. Set `ViewerMinimumTlsVersion="TLSv1"` to keep the previous behavior. Applied in place per the template's development-mode governance (v0.x with PATCH 0); no new versioned file.

### Update-Time Notes
- **API Origin Protection deployment order** [Spec: 0-0-46-network-template-apioriginprotection-origin](.kiro/specs/0-0-46-network-template-apioriginprotection-origin/)
  - Redeploy the network service role (`prefix-based-infrastructure.yml`, `template-service-role-network-cloudfront.yml`, or `template-service-role-network-full.yml`) BEFORE updating the network stack with `ApiOriginProtection="true"`. Without `SecretsManagerOriginSecretRead`, CloudFormation cannot resolve the secret and the update fails with `AccessDenied`
  - The `cloudformation-svc-role.yml` change reaches an application at its next pipeline stack update; the application stack must create the origin secret before the network stack is updated with `ApiOriginProtection="true"`
  - Updating only the secret value does not update the distribution. Change `ApiOriginSecretRevision` to make CloudFormation re-resolve the secret

## v0.0.45 (2026-10-13)

### Added
- **Opt-in GitHub Connection Access for Pipeline Management Role** [Spec: 0-0-45-codestar-connection-pipeline-permissions](.kiro/specs/0-0-45-codestar-connection-pipeline-permissions/)
  - Account: prefix-based-infrastructure.yml v2.0.2 - Added `EnableGitHubConnectionAccess` parameter (default `"false"`), a `"GitHub Connection Access"` parameter group, and a `HasGitHubConnection` condition
  - Modules: pipeline-mgmt-role.yml - Added a conditional `codestar-connections`/`codeconnections` statement granting `PassConnection`, `UseConnection`, `GetConnection`, `GetConnectionToken`, and `ListTagsForResource` scoped to the account-wide connection ARN imported from `${OrgPrefix}-GitHub-Connection-Arn` and constrained to CodePipeline via the `PassedToService` condition; emitted only when `EnableGitHubConnectionAccess="true"`

### Fixed
- **GitHub Pipeline deploy failed with `codestar-connections:PassConnection` AccessDenied** [Spec: 0-0-45-codestar-connection-pipeline-permissions](.kiro/specs/0-0-45-codestar-connection-pipeline-permissions/) - The prefix Pipeline Management service role (`${PrefixUpper}-CloudFormation-Service-Role-Pipeline-Management`) had no `codestar-connections`/`codeconnections` permissions, so CloudFormation could not pass the account-wide GitHub connection to CodePipeline when creating `template-pipeline-github.yml`. The grant is now available per prefix (opt-in, least-privilege, scoped to the single imported connection ARN) via `EnableGitHubConnectionAccess`. Default behavior is unchanged for prefixes that leave the toggle `"false"`.

## v0.0.44 (2026-09-28)

### Added
- **Bedrock Large Object (Media) Logging to S3** [Spec: 0-0-44-bedrock-media-and-log-prefix-segmentation](.kiro/specs/0-0-44-bedrock-media-and-log-prefix-segmentation/) - Added opt-in delivery of Bedrock image/video/large-binary invocation payloads to S3 (text/embedding continue to CloudWatch), filling the v0.0.43 gap where image/video delivery was disabled. Activation remains a manual per-region CLI step; the `BedrockModelInvocationLoggingEnableCommand` output now includes `cloudWatchConfig.largeDataDeliveryS3Config` (keyPrefix `bedrock`) and enables image/video when `EnableBedrockLargeObjectLogging` is `true`.
  - Account: account-wide-infrastructure.yml v2.1.0 - Added `EnableBedrockLargeObjectLogging` (default `"false"`), `BedrockLargeObjectLogExpirationInDays` (default 90), and `BedrockLargeObjectLogBucketName` parameters; a new `"S3 Bedrock Large Object Logs"` parameter group; a `Rules` section enforcing that media logging requires a destination and `EnableBedrockInvocationLogs`; and a conditional Bedrock `s3:PutObject` statement (scoped to `bedrock/AWSLogs/<account>/BedrockModelInvocationLogs/*`) on the access log bucket policy
  - Modules: s3-access-log-bucket-policy.yml - Added conditional `bedrock.amazonaws.com` delivery statement
- **CloudFront Legacy (v1) Logging Bucket** [Spec: 0-0-44-bedrock-media-and-log-prefix-segmentation](.kiro/specs/0-0-44-bedrock-media-and-log-prefix-segmentation/) - `AllowLegacyCloudFrontLogs` now provisions a dedicated ACL-enabled `cloudfront-logs-legacy` bucket (exported as `${OrgPrefix}-CloudFront-Legacy-Log-Bucket-Name`/`-Arn`), isolating the ACL requirement so the main access log bucket can stay ACLs-off for Bedrock S3 delivery
  - Modules: cloudfront-legacy-log-bucket.yml, cloudfront-legacy-log-bucket-policy.yml - New account-wide ACL-enabled CloudFront v1 logging bucket and policy
- **CloudFront Standard Logging v2** [Spec: 0-0-44-bedrock-media-and-log-prefix-segmentation](.kiro/specs/0-0-44-bedrock-media-and-log-prefix-segmentation/)
  - Network: template-network-route53-cloudfront-s3-apigw.yml v0.1.0 - Added `CloudFrontLoggingVersion` (`none`/`v1`/`v2`, default `v1`) and `OrgPrefix` parameters, an `IsUsEast1`-gated set of `AWS::Logs::DeliverySource`/`DeliveryDestination`/`Delivery` resources for v2 delivery to the `cloudfront/` prefix, and a `CloudFrontLoggingMode` output

### Changed
- **Log Prefix Segmentation and Per-Service Lockdown** [Spec: 0-0-44-bedrock-media-and-log-prefix-segmentation](.kiro/specs/0-0-44-bedrock-media-and-log-prefix-segmentation/) - Reorganized the account-wide logging bucket by provider prefix (`cloudfront/`, `s3access/<type>/<bucket-name>/`, `bedrock/`) with one lifecycle rule per prefix, and tightened the bucket policy so each log-delivery principal is scoped to its own prefix (no whole-bucket grants)
  - Account: account-wide-infrastructure.yml v2.1.0 - Added `S3AccessLogExpirationInDays`; main bucket is now unconditionally `BucketOwnerEnforced` (ACLs disabled); `LogExpirationInDays` and `AllowLegacyCloudFrontLogs` descriptions updated
  - Modules: s3-access-log-bucket.yml - Replaced the single lifecycle rule with per-prefix rules (`cloudfront/`, four `s3access/*`, conditional `bedrock/`) and set `BucketOwnerEnforced`
  - Modules: s3-access-log-bucket-policy.yml - Scoped `logging.s3.amazonaws.com` to `s3access/*` (with `*-an` source-ARN pattern) and added an always-on CloudFront v2 `delivery.logs.amazonaws.com` statement on `cloudfront/*`
  - Modules: s3-artifacts-bucket.yml - Artifacts server access logs now use the `s3access/cf-artifacts/<bucket-name>/` prefix
- **Producer Log Destinations** [Spec: 0-0-44-bedrock-media-and-log-prefix-segmentation](.kiro/specs/0-0-44-bedrock-media-and-log-prefix-segmentation/) - Producer buckets now auto-target the account-wide access log bucket via `OrgPrefix` import (with `S3LogBucketName` override) under provider-specific `s3access/<type>/` prefixes
  - Storage: template-storage-s3-oac-for-cloudfront.yml v0.2.0 - Added `OrgPrefix`; logs to `s3access/cloudfront-oac/<bucket-name>/`
  - Storage: template-storage-s3-devops.yml v0.1.0 - Added `OrgPrefix`; logs to `s3access/devops/<bucket-name>/`
  - Storage: template-storage-s3-artifacts.yml v0.1.0 - Added `OrgPrefix`; logs to `s3access/cf-artifacts/<bucket-name>/`
- **Documentation** [Spec: 0-0-44-bedrock-media-and-log-prefix-segmentation](.kiro/specs/0-0-44-bedrock-media-and-log-prefix-segmentation/) - Updated docs/admin-ops/bedrock-model-invocation-logging.md (S3 large-object/media delivery), the account-wide and network template READMEs, the OAC/devops/artifacts storage READMEs, and the s3-access-logs module-sync steering (Option A supersets)
- **Account: account-wide-infrastructure.yml (v2.1.0)** - Changed the `EnableBedrockInvocationLogs` parameter default from `"true"` to `"false"`, making Bedrock model invocation logging infrastructure opt-in [Spec: 0-0-44-bedrock-invocation-logs-default-off](.kiro/specs/0-0-44-bedrock-invocation-logs-default-off/). The feature already required a manual, per-region activation command to actually log, and invocation logs capture full prompt/response content, so it should be enabled by explicit choice. **Update-time note:** a stack that relied on the previous default (never set the parameter) will resolve to `"false"` on its next update, deleting the `${OrgPrefix}-Bedrock-CloudWatch-Role` IAM role; the log group is retained via `DeletionPolicy: Retain`. Set `EnableBedrockInvocationLogs="true"` to keep the infrastructure.
- **IAM RoleName Length Compliance** [Spec: 0-0-44-iam-role-name-length](.kiro/specs/0-0-44-iam-role-name-length/) - Shortened the promotion source-event service role name to fit the 64-character IAM role name limit at the recommended naming footprint
  - Modules: promotion-source-event-service-role.yml - Renamed the rendered `RoleName` from `${Prefix}-Worker-${ProjectId}-${StageId}-PromotionSourceEventServiceRole` to `${Prefix}-Worker-${ProjectId}-${StageId}-PromoteSrcEventSvcRole`; the logical ID `PromotionSourceEventServiceRole` and the inline policy name are unchanged. **One-time effect:** updating an existing receiving-pipeline stack replaces this EventBridge-invoked IAM role (new name, new ARN); apply the update when no promotion pipeline execution is in flight.
- **CloudFront Log Prefix Identity Segmentation** [Spec: 0-0-44-cloudfront-log-prefix-identity](.kiro/specs/0-0-44-cloudfront-log-prefix-identity/) - CloudFront log objects (both v1 and v2) now land under `cloudfront/<Prefix>-<ProjectId>-<StageId>/` instead of a flat `cloudfront/`, so each deployment's logs are separated from every other distribution in the shared account-wide logging buckets. No account-wide or module template changes were required: the identity segment sits after `cloudfront/`, so the existing per-prefix lifecycle rules and bucket-policy resource scopes continue to match. Objects already written under the flat prefix stay where they are and expire under the same lifecycle rule; only newly delivered objects use the new path. **Update-time note:** updating an existing v2 stack replaces the `AWS::Logs::DeliveryDestination` and, through the reference, the dependent `AWS::Logs::Delivery`; both are stateless, so expect a brief gap in delivery rather than data loss.
  - Network: template-network-route53-cloudfront-s3-apigw.yml v0.1.0 - The v1 `DistributionConfig.Logging.Prefix` and the v2 delivery destination prefix now include the `${Prefix}-${ProjectId}-${StageId}` identity (v1 keeps the trailing slash, v2 omits it per the documented destination-prefix form); added a `HasCloudFrontLogging` condition (`!Or` over `HasV1Destination` and `CreateV2Delivery`) and widened the `CloudFrontLogPrefix` output condition from `HasLogBucket` to it, so the prefix is reported whenever logging is active (including when the destination bucket comes from the account-wide import) and its value now includes the trailing slash. Date-only header bump; the template stays at v0.1.0 per development-mode governance
  - Documentation: template-network-route53-cloudfront-s3-apigw-README.md - Corrected the v2 object-key layout (the previous `cloudfront/AWSLogs/<account>/CloudFront/...` claim was wrong; the destination prefix replaces the default `AWSLogs/<account>/<service>/` path) and updated the `CloudFrontLogPrefix` output section, the v0.0.44 CloudFront logging notes, and the affected examples

### Fixed
- **Modules: network-cloudfront-mgmt-policy.yml** - Added an `S3BucketAclForCloudFrontLegacyLogging` statement granting `s3:GetBucketAcl` and `s3:PutBucketAcl` on the account-wide `cloudfront-logs-legacy-<account>-<region>-an` bucket (and its `S3BucketNameOrgPrefix` variant) plus prefix-namespaced buckets [Spec: 0-0-44-bedrock-media-and-log-prefix-segmentation](.kiro/specs/0-0-44-bedrock-media-and-log-prefix-segmentation/). CloudFront standard logging (legacy/v1) rewrites the destination bucket ACL to grant the `awslogsdelivery` account `FULL_CONTROL`, so the calling CloudFormation service role must hold both ACL actions; without them, creating or updating a distribution with `CloudFrontLoggingVersion="v1"` failed with `AccessDenied` / "You don't have permission to access the S3 bucket for CloudFront logs". Redeploy the network service-role stack (`template-service-role-network-cloudfront.yml` or `template-service-role-network-full.yml`, or `prefix-based-infrastructure.yml`) before retrying the network stack.

### Breaking Changes
- **Account: account-wide-infrastructure.yml v2.1.0** - The access log bucket policy is now prefix-scoped; existing producers logging to legacy prefixes (bucket root, `cf-artifacts/`, `cf-templates-...`) will be denied delivery until their producer stacks are updated to the new `s3access/<type>/` prefixes. `AllowLegacyCloudFrontLogs` now provisions a separate bucket instead of toggling ACLs on the main bucket. Deploy the account-wide stack first, then update producer stacks. (Applied in place per beta-release governance; no new versioned file.)
- **Network: template-network-route53-cloudfront-s3-apigw.yml v0.1.0** - CloudFront logging is now selected via `CloudFrontLoggingVersion` (default `v1`); the log prefix changed to a flat `cloudfront/`, and v2 logging requires deployment in us-east-1.

## v0.0.43 (2026-09-22)

### Added
- **Bedrock Model Invocation Logging** [Spec: 0-0-43-enable-account-model-logs](.kiro/specs/0-0-43-enable-account-model-logs/) - Added account-wide, opt-in Bedrock model invocation logging prerequisites to `account-wide-infrastructure.yml`. **Note:** deploying the stack does not activate logging — a post-deployment `aws bedrock put-model-invocation-logging-configuration` command is required once per account per region; the `BedrockModelInvocationLoggingEnableCommand` stack output provides the ready-to-run payload.
  - Account: account-wide-infrastructure.yml v2.0.2 - Added `EnableBedrockInvocationLogs` (default `"true"`), `BedrockInvocationLogExpirationInDays`, and `BedrockInvocationLogKmsKeyArn` parameters; two new conditions; a new `"Bedrock Model Invocation Logs"` parameter group; two conditional `AWS::Include` resources; five conditional outputs (three exported); and a manual-activation header comment block
  - Modules: bedrock-cloudwatch-log-group.yml - New CloudWatch Logs log group module (`/aws/bedrock/${OrgPrefix}-ModelInvocations`) with `DeletionPolicy: Retain` for audit durability and optional KMS encryption
  - Modules: bedrock-cloudwatch-role.yml - New IAM role module (`${OrgPrefix}-Bedrock-CloudWatch-Role`) with `bedrock.amazonaws.com` trust policy (confused-deputy guards via `aws:SourceAccount` and `aws:SourceArn`) and least-privilege inline policy scoped to the log group and `aws/bedrock/modelinvocations` stream

## v0.0.42 (2026-09-03)

### Changed
- **Modules: pipeline-mgmt-role.yml** - Added CodeBuild service trust policy to enable CodeBuild to assume the pipeline management role

## v0.0.41 (2026-08-20)

### Changed
- **Documentation: account-wide-infrastructure-README.md** - Documented the `PromotionSourceAccountIds` and `EnablePromotionTrigger` parameters, the `AllowCrossAccountPromotionWrite` bucket policy statement, and the `BucketOwnerEnforced`/lifecycle/EventBridge notification changes to `S3ArtifactsBucketRegional` that shipped in v0.0.40 but were missing from the README; corrected the documented `LogExpirationInDays` default (180, not 90) to match the template
- **Documentation and Account Wide Defaults** - As templates evolve and require more complete infrastructure for logging, some features now require an explicit `false` value to disable rather than being disabled by default. While still available to be disabled, the practice of disabled by default is counter to the idea of a simple, easy to use template platform. Account-wide logging and artifact management are now enabled by default.

## v0.0.40 (2026-08-19)

### Added
- **Cross-Account Promotion Pipeline** [Spec: 0-0-40-pipeline-with-promotion-approval](.kiro/specs/0-0-40-pipeline-with-promotion-approval/) - Added a new S3-triggered receiving pipeline template and supporting modules for cross-account (or same-account) artifact promotion, with an optional manual approval gate
  - Pipeline: template-pipeline-s3-source.yml v0.0.0 - New receiving pipeline: Source (S3) -> [ApproveRelease] -> Build -> [Deploy] -> [PostDeploy] -> [ApproveToPromote] -> [Promote]
  - Modules: promote-service-role.yml - IAM role for the Promote CodeBuild project, scoped to read the local artifacts bucket and read/write the target promotion bucket's promotions/* prefix
  - Modules: promote-project.yml - CodeBuild project that packages and uploads the promoted source artifact and manifest to the target account/bucket
  - Modules: promote-log-group.yml - CloudWatch log group for the Promote CodeBuild project
  - Modules: promotion-source-event-rule.yml - EventBridge rule that starts the receiving pipeline when a promotion artifact is written to S3
  - Modules: promotion-source-event-service-role.yml - IAM role allowing EventBridge to start the receiving pipeline
- **Approval-Audit CLI** [Spec: 0-0-40-pipeline-with-promotion-approval](.kiro/specs/0-0-40-pipeline-with-promotion-approval/) - Added docs/admin-ops/approval-audit-cli.md documenting CLI one-liners to enumerate deployed pipelines missing the ApproveToPromote or ApproveRelease manual approval gates
- **Promotion Integration Test Procedure** [Spec: 0-0-40-pipeline-with-promotion-approval](.kiro/specs/0-0-40-pipeline-with-promotion-approval/) - Added docs/maintainer/promotion-integration-test.md documenting a manual two-account (and same-account) end-to-end promotion validation procedure

### Changed
- **Promotion (Send to Next Stage) Capability** [Spec: 0-0-40-pipeline-with-promotion-approval](.kiro/specs/0-0-40-pipeline-with-promotion-approval/) - Added optional, additive, default-off Promote/ApproveToPromote stages and a new "Promotion (Send to Next Stage)" parameter group to the origin pipeline templates; existing deployments render identically until promotion is explicitly enabled
  - Pipeline: template-pipeline.yml v2.0.23 - Added optional Promote/ApproveToPromote stages and Promotion (Send to Next Stage) parameter group
  - Pipeline: template-pipeline-github.yml v2.0.5 - Added optional Promote/ApproveToPromote stages and Promotion (Send to Next Stage) parameter group
  - Pipeline: template-pipeline-build-only.yml v2.0.7 - Added optional Promote/ApproveToPromote stages and Promotion (Send to Next Stage) parameter group
- **Account: account-wide-infrastructure.yml (v0.0.0, development mode)** [Spec: 0-0-40-pipeline-with-promotion-approval](.kiro/specs/0-0-40-pipeline-with-promotion-approval/) - Added PromotionSourceAccountIds and EnablePromotionTrigger parameters, consumed by the s3-artifacts-bucket-policy.yml module (optional cross-account promotions/* write statement) and the s3-artifacts-bucket.yml module (optional EventBridge notifications, BucketOwnerEnforced ownership, and NoncurrentVersionExpirationInDays raised from 30 to 365)
  - Modules: s3-artifacts-bucket.yml - Additive changes: BucketOwnerEnforced ownership controls, conditional EventBridge notifications, NoncurrentVersionExpirationInDays raised from 30 to 365
  - Modules: s3-artifacts-bucket-policy.yml - Additive change: optional cross-account write statement scoped to promotions/* for configured PromotionSourceAccountIds
- **Documentation: Pipeline Template READMEs** [Spec: 0-0-40-pipeline-with-promotion-approval](.kiro/specs/0-0-40-pipeline-with-promotion-approval/) - Updated template-pipeline-README.md, template-pipeline-github-README.md, and template-pipeline-build-only-README.md, and the pipeline category README, to document the new promotion parameters, stages, and resources; added template-pipeline-s3-source-README.md

## v0.0.39 (2026-08-11)

### Added
- **Pipeline Modules** [Spec: 0-0-39-pipeline-module-extraction](.kiro/specs/0-0-39-pipeline-module-extraction/) - Created 15 reusable pipeline modules in templates/v2/modules/pipeline/ for shared pipeline infrastructure components
  - Modules: pipeline-notification-topic.yml - SNS topic for pipeline state notifications
  - Modules: pipeline-notification-started-rule.yml - EventBridge rule for STARTED pipeline state
  - Modules: pipeline-notification-succeeded-rule.yml - EventBridge rule for SUCCEEDED pipeline state
  - Modules: pipeline-notification-failed-rule.yml - EventBridge rule for FAILED pipeline state
  - Modules: pipeline-notification-topic-policy.yml - SNS topic policy allowing EventBridge to publish notifications
  - Modules: source-event-service-role.yml - IAM role for CodeCommit source event triggers
  - Modules: source-event-rule.yml - EventBridge rule for CodeCommit repository changes
  - Modules: codebuild-log-group.yml - CloudWatch log group for CodeBuild projects
  - Modules: codebuild-service-role.yml - IAM role for CodeBuild projects with reconciled permissions
  - Modules: codebuild-project.yml - CodeBuild project with standardized container image
  - Modules: cloudformation-svc-role.yml - IAM role for CloudFormation deployments
  - Modules: codedeploy-service-role.yml - IAM role for CodeDeploy operations
  - Modules: postdeploy-service-role.yml - IAM role for post-deployment validation
  - Modules: postdeploy-project.yml - CodeBuild project for post-deployment tasks
  - Modules: postdeploy-log-group.yml - CloudWatch log group for post-deployment builds
- **Cache-Data Modules** [Spec: 0-0-39-cache-data-modularization](.kiro/specs/0-0-39-cache-data-modularization/) - Created four reusable cache-data modules in templates/v2/modules/cache-data/ for shared, prefix-wide Cache-Data infrastructure consumed by prefix-based-infrastructure.yml
  - Modules: cache-dynamodb-table.yml - DynamoDB cache table with TTL (purge_ts) and PAY_PER_REQUEST billing
  - Modules: cache-s3-bucket.yml - Regional S3 cache bucket with AES256 encryption and lifecycle expiration of cache objects
  - Modules: cache-s3-bucket-policy.yml - S3 bucket policy enforcing secure transport and scoped Lambda read/write/delete access
  - Modules: cache-managed-lambda-policy.yml - Managed IAM policy granting Lambda execution roles scoped access to the cache-data S3 bucket and DynamoDB table
- **S3 Access-Logs Modules** - Created two reusable s3-access-logs modules in templates/v2/modules/s3-access-logs/ for a shared, account-wide S3 server access log bucket consumed by account-wide-infrastructure.yml
  - Modules: s3-access-log-bucket.yml - Account-wide regional S3 access log bucket with AES256 encryption, retention, lifecycle expiration, and optional legacy CloudFront ownership controls (Prefix/ProjectId naming tokens dropped)
  - Modules: s3-access-log-bucket-policy.yml - S3 bucket policy enforcing secure transport and granting the S3 (and optional CloudFront) log delivery service write access
  - Steering: Added .kiro/steering/s3-access-logs-module-sync.md to keep the modules in sync with the standalone template-storage-s3-access-logs.yml

### Changed
- **Account: account-wide-infrastructure.yml v0.0.0** - Added opt-in account-wide S3 access log bucket via the EnableS3AccessLogBucket parameter (with LogExpirationInDays and AllowLegacyCloudFrontLogs), consuming the two s3-access-logs modules through AWS::Include with conditional resources and outputs. When enabled, the account-wide artifacts bucket logs to this bucket unless an explicit S3LogBucketName is supplied (which takes precedence)
- **Modules: s3-artifacts-bucket.yml** - Updated server access logging destination precedence to prefer an explicitly supplied S3LogBucketName, falling back to the account-wide access log bucket (AccessLogBucketRegional) when EnableS3AccessLogBucket is true, then to no logging; logs are written under the cf-artifacts/ prefix (backward compatible; default behavior unchanged)
- **Pipeline: template-pipeline.yml v2.0.21** [Spec: 0-0-39-pipeline-module-extraction](.kiro/specs/0-0-39-pipeline-module-extraction/) - Refactored to consume 15 pipeline modules via AWS::Include, replacing inline resource definitions with shared module references
- **Pipeline: template-pipeline-github.yml v2.0.4** [Spec: 0-0-39-pipeline-module-extraction](.kiro/specs/0-0-39-pipeline-module-extraction/) - Refactored to consume 14 pipeline modules via AWS::Include (excludes source-event-rule which is CodeCommit-specific)
- **Pipeline: template-pipeline-build-only.yml v2.0.6** [Spec: 0-0-39-pipeline-module-extraction](.kiro/specs/0-0-39-pipeline-module-extraction/) - Refactored to consume 10 pipeline modules via AWS::Include (excludes CloudFormation/CodeDeploy/PostDeploy modules)
- **CodeBuild Container Image Standardization** - CodeBuild image standardized to aws/codebuild/amazonlinux-x86_64-standard:5.0 (Amazon Linux 2023 with Node 22 / Python 3.13) across all pipeline templates for consistency
  - Pipeline: template-pipeline-github.yml - Upgraded from amazonlinux2-x86_64-standard:5.0 (Amazon Linux 2)
  - Pipeline: template-pipeline-build-only.yml - Upgraded from amazonlinux2-x86_64-standard:5.0 (Amazon Linux 2)
- **CodeBuild IAM Permissions Reconciliation** - Added s3:GetBucketLocation permission to CodeBuildServiceRole for reconciled IAM policies across all pipeline templates
  - Pipeline: template-pipeline.yml - Gained s3:GetBucketLocation read-only permission
  - Pipeline: template-pipeline-github.yml - Gained s3:GetBucketLocation read-only permission
- **Management Roles: S3 Module Bucket Read Access** [Spec: 0-0-39-mgmt-roles-s3module-access](.kiro/specs/0-0-39-mgmt-roles-s3module-access/) - Added S3ModuleBucketReadOnly IAM policy statement to enable CloudFormation AWS::Include transform to access module snippets from S3
  - Modules: pipeline-mgmt-role.yml - Added read-only S3 permissions scoped to module bucket and namespace
  - Modules: storage-mgmt-role.yml - Added read-only S3 permissions scoped to module bucket and namespace
  - Modules: network-cloudfront-mgmt-policy.yml - Added read-only S3 permissions scoped to module bucket and namespace
- **Account: prefix-based-infrastructure.yml v0.0.0** [Spec: 0-0-39-cache-data-modularization](.kiro/specs/0-0-39-cache-data-modularization/) - Added opt-in Cache-Data support via the EnableCacheData parameter, consuming the four cache-data modules through AWS::Include with conditional resources and outputs (export names preserved from template-storage-cache-data.yml)
- **Optional Shared S3 Artifacts Bucket Name** [Spec: 0-0-39-simplify-parameters-for-account-wide](.kiro/specs/0-0-39-simplify-parameters-for-account-wide/) - Made the shared S3 artifacts bucket name optional. Added an optional `OrgPrefix` parameter and made `S3ArtifactsBucket` optional and DEPRECATED. When `S3ArtifactsBucket` is empty, the bucket name is resolved at deploy time from the account-wide export `${OrgPrefix}-S3-Artifacts-Bucket-Name` via Fn::ImportValue, selected by a new `HasS3ArtifactsBucketOverride` condition. Backward compatible: no parameters removed/renamed, no required parameters added, no exports changed
  - Account: prefix-based-infrastructure.yml v0.0.2 - Added optional `OrgPrefix` parameter and made `S3ArtifactsBucket` optional and DEPRECATED
  - Service Role: template-service-role-pipeline.yml v0.0.19 - Added optional `OrgPrefix` parameter and made `S3ArtifactsBucket` optional and DEPRECATED
  - Service Role: template-service-role-storage.yml v0.0.4 - Added optional `OrgPrefix` parameter and made `S3ArtifactsBucket` optional and DEPRECATED
  - Modules: pipeline-mgmt-role.yml, storage-mgmt-role.yml - Gained an Fn::If export fallback that resolves the bucket name from `${OrgPrefix}-S3-Artifacts-Bucket-Name` when `S3ArtifactsBucket` is empty

## v0.0.38 (2026-06-12)

### Fixed
- **IAM TagRole/UntagRole Permissions Boundary Fix** [Spec: 0-0-38-iam-tagrole-permissions-boundary-fix](.kiro/specs/0-0-38-iam-tagrole-permissions-boundary-fix/) addresses [#5](https://github.com/63Klabs/atlantis-sam-templates/issues/5)
  - Modules: pipeline-mgmt-role.yml - Extracted `iam:TagRole` and `iam:UntagRole` into separate unconditional statement to prevent denial when PermissionsBoundaryArn is configured
  - Modules: storage-mgmt-role.yml - Same fix applied
- **AllowTransformOperations for Management Roles** [Spec: 0-0-38-mgmt-role-allow-transform-operations](.kiro/specs/0-0-38-mgmt-role-allow-transform-operations/) addresses [#6](https://github.com/63Klabs/atlantis-sam-templates/issues/6)
  - Modules: pipeline-mgmt-role.yml - Added `AllowTransformOperations` statement granting `cloudformation:CreateChangeSet` on AWS-managed transform ARNs to unblock SAM/LanguageExtensions/Include deployments
  - Modules: storage-mgmt-role.yml - Same fix applied
- **Network CloudFront Management Policy Permissions Gaps** [Spec: 0-0-38-network-cloudfront-mgmt-policy-gaps](.kiro/specs/0-0-38-network-cloudfront-mgmt-policy-gaps/) addresses [#8](https://github.com/63Klabs/atlantis-sam-templates/issues/8)
  - Modules: network-cloudfront-mgmt-policy.yml - Added `CloudFrontOriginRequestPolicyRead` statement for Origin Request Policy validation during CloudFront distribution deployments
  - Modules: network-cloudfront-mgmt-policy.yml - Added `ApiGatewayV2ReadApis` statement for API reference validation during ApiMapping creation
  - Modules: network-cloudfront-mgmt-policy.yml - Fixed `S3BucketReadForLogging` resource pattern to use `${Prefix}-*` instead of `${Prefix}-${AccountId}-${Region}-*`, matching actual bucket names that include ProjectId
- **Storage Management Role S3 Pattern Fix** [Spec: 0-0-38-storage-mgmt-role-s3-pattern-fix](.kiro/specs/0-0-38-storage-mgmt-role-s3-pattern-fix/) addresses [#7](https://github.com/63Klabs/atlantis-sam-templates/issues/7)
  - Modules: storage-mgmt-role.yml - Fixed `ManageBucketsByResourcePrefix` S3 resource pattern from `${Prefix}-${AccountId}-${Region}-*` to simplified `${Prefix}-*` wildcard that matches actual bucket names containing ProjectId
  - Modules: storage-mgmt-role.yml - Added `ManageManagedPoliciesByResourcePrefix` statement granting IAM managed policy CRUD operations scoped to `${RolePath}${Prefix}-*`

## v0.0.37 (2026-06-01)

### Added
- **S3 Artifacts Bucket Modules** [Spec: 0-0-37-s3-artifacts-module-extraction](.kiro/specs/0-0-37-s3-artifacts-module-extraction/) - Added account-wide S3 artifacts bucket modules and integration into the account-wide-infrastructure template, providing a shared artifacts bucket accessible by all pipeline roles in the account regardless of prefix
  - Account: account-wide-infrastructure.yml v0.0.0 - Added EnableS3ArtifactsBucket parameter, S3BucketNameOrgPrefix parameter, S3LogBucketName parameter, conditions, module references via AWS::Include, and conditional outputs
  - Modules: s3-artifacts-bucket.yml - New account-wide S3 bucket module with versioning, encryption, lifecycle rules, and conditional logging
  - Modules: s3-artifacts-bucket-policy.yml - New account-wide bucket policy module granting access to all pipeline service roles

## v0.0.36 (2026-05-27)

### Changed
- **Regional S3 Bucket for Module Resolution** [Spec: 0-0-36-add-mapping-for-regional-template-imports](.kiro/specs/0-0-36-add-mapping-for-regional-template-imports/) - Added regional S3 buckets for AWS::Include module resolution, enabling multi-region deployment without manual bucket specification
  - Account: account-wide-infrastructure.yml v0.0.0 - Added S3ModuleNamespace parameter
  - Account: prefix-based-infrastructure.yml v0.0.0 - Added S3ModuleNamespace parameter
  - Service Role: template-service-role-pipeline.yml v0.0.17 - Added S3ModuleNamespace parameter
  - Service Role: template-service-role-network-cloudfront.yml v0.0.0 - Added S3ModuleNamespace parameter
  - Service Role: template-service-role-network-full.yml v0.0.0 - Added S3ModuleNamespace parameter
  - Service Role: template-service-role-storage.yml v0.0.2 - Added S3ModuleNamespace parameter

## v0.0.35 (2026-05-04)

### Fixed
- **Storage: template-storage-s3-oac-for-cloudfront.yml v0.1.2** - Fixed OriginBucketDomainForCloudFront output to use regional S3 domain format (`<bucket>.s3.<region>.amazonaws.com`) instead of global format, preventing 307 redirects for CloudFront distributions using OAC [Spec: 0-0-35-s3-oac-domain-fix](../.kiro/specs/0-0-35-s3-oac-domain-fix/) addresses [#3](https://github.com/63Klabs/atlantis-sam-templates/issues/3)

## v0.0.34 (2026-05-01)

### Changed
- **Network: template-network-route53-cloudfront-s3-apigw.yml v0.0.18** - Added AllViewerExceptHostHeader origin request policy to API Gateway cache behaviors, replacing custom header forwarding via the cache policy with the modern origin request policy approach [Spec: cloudfront-origin-request-policy](../.kiro/specs/0-0-34-cloudfront-origin-request-policy/)

### Deprecated
- **Network: template-network-route53-cloudfront-s3-apigw.yml v0.0.18** - `HeadersToForwardToApi` parameter deprecated; header forwarding is now handled by the AllViewerExceptHostHeader origin request policy [Spec: cloudfront-origin-request-policy](../.kiro/specs/0-0-34-cloudfront-origin-request-policy/)

## v0.0.33 (2026-04-30)

### Added
- **Modules** - Template snipits, which can also be used as modules to insert into your CloudFormation templates, have been added to the repository! These will find their way into other templates to provide consistency and easy maintainability. Currently, there is no versioning. While a previous version can be retrieved from the AWS CLI, since they are still in the S3 bucket, CloudFormation does not support versions. An optimal solution for versioning will be developed later.
- **`account` category** - In addition to `network`, `pipeline`, and `storage` there is now an `account` template directory for admins managing account-wide resources.

### Updated
- **Pipelines: template-pipeline.yml, template-pipeline-github.yml** - Added `SsmParameterCRUDThisDeploymentOnly` IAM policy statement to CloudFormationSvcRole. This allows the application template to manage SSM Parameters under the `${ParameterStoreHierarchy}app-stack/` path. For example: `/sam-app/PROD/acme-myapp-prod/app-stack/*` Note the use of the additional path segment `app-stack` restricting the application infrastructure stack more than CodeBuild and PostDeploy permissions would. This should be used for resolving circular dependencies and storing configurations only, not for secrets. It is best practice to not store secrets as Environment variables or pass as parameters, but rather access SSM Parameter store at runtime.

### Deprecated
- **`service-role` category** - Deploying service-roles for each prefix was a temporary solution, never meant for developers. This process has been assumed into the `templates/v2/account/prefix-based-infrastructure.yml` template that admins can deploy at account creation time. This template also includes new `network` roles.

## v0.0.31 (2026-04-03)

### Updated
- **Pipeline: template-pipeline*.yml** - Added `SSMPublicParameterReadOnly` IAM policy statement to CloudFormationSvcRole, CodeBuildSvcRole, and PostDeploySvcRole on all 3 existing pipeline templates granting `ssm:GetParameter` and `ssm:GetParameters` on `/aws/service/*` public AWS SSM parameters, enabling `{{resolve:ssm:/aws/service/...}}` dynamic references in application templates [Spec: pipeline-ssm-parameter-access](../.kiro/specs/0-0-31-pipeline-ssm-parameter-access/)

### Changed
- **Pipeline Notification Formatting** [Spec: pipeline-notification-formatting](../.kiro/specs/0-0-31-pipeline-notification-formatting/)
  - Pipeline: template-pipeline.yml v2.0.20 - Switched notification messages from raw JSON-like format to human-readable plain text with labeled fields, blank-line separation, ALERT: prefix for failures, and call-to-action for failure notifications
  - Pipeline: template-pipeline-github.yml v2.0.3 - Switched notification messages from raw JSON-like format to human-readable plain text with labeled fields, blank-line separation, ALERT: prefix for failures, and call-to-action for failure notifications
  - Pipeline: template-pipeline-build-only.yml v2.0.5 - Switched notification messages from raw JSON-like format to human-readable plain text with labeled fields, blank-line separation, ALERT: prefix for failures, and call-to-action for failure notifications
- **S3 Regional Buckets** - Added support for S3 regional buckets.

## v0.0.30 (2026-03-17)

### Changed
- **Network: template-network-route53-cloudfront-s3-apigw.yml (v0.0.17)** [Spec: cloudfront-function-associations](../.kiro/specs/0-0-30-cloudfront-function-associations/)
  - CloudFront Function Associations: Added 8 optional parameters to associate existing CloudFront Functions with static and API cache behaviors for viewer-request, viewer-response, origin-request, and origin-response event types
- **Pipeline: template-pipeline.yml v2.0.18**
  - Added additional permissions to Post Deployment CodeBuild project so that it can read back the stack resources. This does not grant any access to the resources created. For that you will need to supply your own managed policy via `PostDeploySvcRoleIncludeManagedPolicyArns`. However, since accessing API Gateway is common post-deployment, read permissions have been included.
- **Storage: template-storage-s3-access-logs.yml v0.0.2**
  - Added optional CloudFront legacy logging support with AllowLegacyCloudFrontLogs parameter [Spec: cloudfront-logging-acl-fix](../.kiro/specs/0-0-30-cloudfront-logging-acl-fix/)

## v0.0.29 (2026-02-18)

### Added
- **Comprehensive Documentation**: Full documentation of the repository structure, templates, and contribution guidelines
- **Template Standards**: template-standard.md - Standardized template structure,naming conventions, and best practices
- **AI Steering Documents**: Initial AI steering documents to guide the development and maintenance of AI-related components

### Changed
- **Network: template-network-route53-cloudfront-s3-apigw.yml v0.0.14** - Added optional CloudFront logging with S3LogBucketName parameter [Spec: 0-0-29-network-cloudfront-logging](../.kiro/specs/0-0-29-network-cloudfront-logging/)
- **Network: template-network-route53-cloudfront-s3-apigw.yml v0.0.15** - Added StaticOriginPath and ApiOriginPath parameters for customizable CloudFront origin paths [Spec: 0-0-29-network-add-origin-path-to-static-and-api](../.kiro/specs/0-0-29-network-add-origin-path-to-static-and-api/)
- **Network: template-network-route53-cloudfront-s3-apigw.yml v0.0.16** - Added support for AWS managed cache policies with environment-based overrides [Spec: 0-0-29-network-add-managed-cache-policies](../.kiro/specs/0-0-29-network-add-managed-cache-policies/)

## v0.0.28 (2026-01-08)

### Added
- **CloudFormation Template Validation**: Automated validation of all CloudFormation templates using cfn-lint
  - Recursive template discovery in templates/v2 directory
  - Integration with pytest for local development testing
  - CI/CD pipeline integration via buildspec.yml
  - Comprehensive error reporting with file paths and violation details
  - Virtual environment isolation for cfn-lint dependencies
  - Property-based testing for validation consistency
  - Graceful error handling and recovery mechanisms

### Changed
- Enhanced README.md with CloudFormation validation documentation and setup instructions
- Updated buildspec.yml to include CFN template validation in build process

### Dependencies
- Added cfn-lint>=0.83.0 for CloudFormation template validation
- Added hypothesis>=6.92.0 for property-based testing
