# template-pipeline-github.yml

AWS CodePipeline for automated SAM deployments from GitHub repositories using AWS CodeConnections.

**Version:** v2.0.7  
**Last Updated:** 2026-12-08  
**Template:** [templates/v2/pipeline/template-pipeline-github.yml](../../../../templates/v2/pipeline/template-pipeline-github.yml)

## Overview

This template creates a complete CI/CD pipeline for AWS SAM applications using GitHub as the source repository via AWS CodeConnections (formerly CodeStar Connections). The pipeline automates the entire deployment process from GitHub commits to production deployment.

### Pipeline Stages

1. **Source**: Monitors GitHub repository for changes to specified branch via CodeConnections
2. **Build**: Executes buildspec.yml to build, test, and package the application
3. **Deploy**: Creates and executes CloudFormation changeset to deploy infrastructure
4. **PostDeploy** (Optional): Runs post-deployment tasks like integration tests or API documentation export
5. **ApproveToPromote** (Optional): Manual approval gate before promoting the build to the next stage
6. **Promote** (Optional): Hands the built commit to the next stage (same or cross account/region) by writing it to the receiving account's S3 promotions area

### Key Features

- **GitHub Integration**: Direct integration with GitHub repositories via AWS CodeConnections
- **Automated Triggers**: Pipeline automatically triggers on GitHub commits
- **Build Caching**: Local caching in CodeBuild for faster subsequent builds
- **Modern Build Environment**: CodeBuild image upgraded to amazonlinux-x86_64-standard:5.0 (Amazon Linux 2023)
- **Flexible Buildspec**: Supports local or S3-hosted buildspec files
- **PostDeploy Stage**: Optional stage for integration tests, validation, and artifact export
- **Promotion (Send to Next Stage)**: Optional, default-off Approve-to-Promote gate and Promote stage that hand the built commit to a downstream stage (same or cross account/region) via the receiving account's S3 promotions area
- **Comprehensive Notifications**: Email notifications for pipeline start, success, and failure
- **Security**: Least-privilege IAM roles with permissions boundary support
- **Multi-Environment**: Supports DEV, TEST, and PROD deployment environments
- **Lambda Layers**: Automatic access to AWS Lambda Insights and Parameters/Secrets extensions
- **Modular Architecture**: 17 pipeline resources provided via AWS::Include modules for maintainability

### Use Cases

- Serverless applications hosted on GitHub
- Teams using GitHub for source control and collaboration
- Projects requiring GitHub Actions integration
- Open source projects with public GitHub repositories
- Organizations standardizing on GitHub for version control

### Prerequisites

- GitHub repository with application code
- AWS CodeConnections connection to GitHub (must be created separately)
- S3 bucket for build artifacts
- (Optional) S3 bucket for static hosting
- (Optional) Permissions boundary policy
- (Optional) External managed policies for additional permissions

> **Important:** You must create a GitHub connection in AWS CodeConnections before deploying this template. The connection ARN is required as a parameter.

> **Deployer-role prerequisite:** The CloudFormation Pipeline Management service role that deploys this stack (`${PrefixUpper}-CloudFormation-Service-Role-Pipeline-Management`) must be authorized to pass the GitHub connection to CodePipeline (`codestar-connections:PassConnection`), otherwise stack creation fails with an AccessDenied on `PassConnection`. Provision the prefix via [prefix-based-infrastructure](../account/prefix-based-infrastructure-README.md) with `EnableGitHubConnectionAccess = "true"` (and a valid `OrgPrefix`) before deploying this pipeline. This is distinct from the connection permission the pipeline's own runtime role carries — see the CodePipelineServiceRole note below.

## Parameters

### Application Resource Naming

Parameters for naming and organizing pipeline resources.

- [Prefix](#prefix)
- [ProjectId](#projectid)
- [StageId](#stageid)
- [S3BucketNameOrgPrefix](#s3bucketnameorgprefix)
- [RolePath](#rolepath)
- [PermissionsBoundaryArn](#permissionsboundaryarn)

### Module Source

Parameters for locating AWS::Include modules in S3.

- [S3ModuleLocation](#s3modulelocation)
- [S3ModuleNamespace](#s3modulenamespace)

#### Prefix

Prefix prepended to all resources for namespace identification and access control.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | acme |
| Allowed Pattern | `^[a-z][a-z0-9-]{0,6}[a-z0-9]$` |
| Min Length | 2 |
| Max Length | 8 |
| Constraint Description | 2 to 8 characters. Lower case alphanumeric and dashes. Must start with a letter and end with a letter or number. Length of Prefix + Project ID should not exceed 28 characters. |

Short, descriptive 2-6 character values work best. Resources are named `<Prefix>-<ProjectId>-<StageId>-<ResourceId>`.

#### ProjectId

Project or Application Identifier.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | None |
| Allowed Pattern | `^[a-z][a-z0-9-]{0,24}[a-z0-9]$` |
| Min Length | 2 |
| Max Length | 26 |
| Constraint Description | Minimum of 2 characters (suggested maximum of 20). Lower case alphanumeric and dashes. Must start with a letter and end with a letter or number. Length of Prefix + Project ID should not exceed 28 characters. |

If you receive 'S3 bucket name too long' errors, shorten the Project ID or use an S3 Org Prefix.

#### StageId

Alias for the branch, used in resource naming.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | None |
| Allowed Pattern | `^[a-z][a-z0-9-]{0,6}[a-z0-9]$` |
| Min Length | 2 |
| Max Length | 8 |
| Constraint Description | 2 to 8 characters. Lower case alphanumeric and dashes. Must start with a letter and end with a letter or number. |

Does not need to match RepositoryBranch or DeployEnvironment. Provides shorter names without special characters. For example, branch 'test/feature-98' could use StageId 'tf98'.

#### S3BucketNameOrgPrefix

Optional organization prefix for S3 bucket names to enforce uniqueness.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | "" (empty) |
| Allowed Pattern | `^[a-z0-9][a-z0-9-]{0,18}[a-z0-9]$\|^$` |
| Constraint Description | May be empty or 2 to 20 characters (8 or less recommended). Lower case alphanumeric and dashes. Must start and end with a letter or number. |

By default, buckets include account and region in the name. Use this parameter to specify your own prefix (like an org code) instead.

#### RolePath

Path for IAM Roles and Policies.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | / |
| Allowed Pattern | `^\\/([a-zA-Z0-9-_]+[\\/])+$\|^\\/$` |
| Constraint Description | May only contain alphanumeric characters, forward slashes, underscores, and dashes. Must begin and end with a slash. |

Separate applications from users or create separate paths per prefix or application. Examples: `/ws-hello-world-test/` or `/app_role/`

#### PermissionsBoundaryArn

Optional IAM Permissions Boundary policy ARN.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | "" (empty) |
| Allowed Pattern | `^$\|^arn:aws:iam::\\d{12}:policy\\/[\\w+=,.@\\-\\/]*[\\w+=,.@\\-]+$` |
| Constraint Description | Must be empty or a valid IAM Policy ARN in the format: arn:aws:iam::{account_id}:policy/{policy_name} |

Permissions Boundary is a policy attached to a role to further restrict the role's permissions.

#### S3ModuleLocation

S3 bucket name where AWS::Include modules are stored.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | None (required) |
| Allowed Pattern | `^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$` |
| Constraint Description | Must be a valid S3 bucket name. May only contain lowercase alphanumeric characters and dashes. |

This template uses AWS::Include to reference modular CloudFormation resources stored in S3. The S3ModuleLocation specifies the bucket name where these modules are located. The deploying role must have `s3:GetObject` permission on this bucket.

#### S3ModuleNamespace

Namespace prefix for module paths in S3.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | atlantis |
| Allowed Pattern | `^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$` |
| Constraint Description | Must be a valid S3 path prefix. May only contain lowercase alphanumeric characters and dashes. |

Modules are resolved from `s3://${S3ModuleLocation}/${S3ModuleNamespace}/templates/v2/modules/pipeline/<module-name>.yml`. The default namespace is "atlantis".

### Deployment Environment Information

Parameters for deployment environment configuration.

- [DeployEnvironment](#deployenvironment)
- [S3ArtifactsBucket](#s3artifactsbucket)
- [S3StaticHostBucket](#s3statichostbucket)
- [BuildSpec](#buildspec)

#### DeployEnvironment

Deployment/testing environment designation.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | PROD |
| Allowed Values | DEV, TEST, PROD |
| Constraint Description | Must specify DEV, TEST, or PROD. |

An environment can contain multiple stages. Use this to determine tests, app logging levels, and template conditionals.

**Suggested use:**
- DEV: Local SAM deployment
- TEST: Test/QA deployments
- PROD: Stage, beta, and main/prod deployments

#### S3ArtifactsBucket

Existing S3 bucket name for build artifacts.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | None |
| Allowed Pattern | `^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$` |
| Constraint Description | May only contain alphanumeric characters, dashes, and must begin and end with a letter or number. |

Must be in the same AWS account and region as the stack.

#### S3StaticHostBucket

Optional existing S3 bucket for static content hosting.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | "" (empty) |
| Allowed Pattern | `^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$\|^$` |
| Constraint Description | May only contain alphanumeric characters, dashes, and must begin and end with a letter or number. |

Passed as `S3_STATIC_HOST_BUCKET` environment variable to CodeBuild. Used primarily for hosting static content (JS, CSS, HTML, React, etc.) from S3.

#### BuildSpec

Path to CodeBuild buildspec file (local or S3).

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | application-infrastructure/buildspec.yml |
| Allowed Pattern | `^s3:\\/\\/[a-zA-Z0-9][a-zA-Z0-9\\-]{1,61}[a-zA-Z0-9]\\/.*$\|^([a-zA-Z0-9][a-zA-Z0-9_\\-\\/]*)?(buildspec\\.yml)$\|^$` |
| Constraint Description | Must be a valid S3 URI or a local path ending with 'buildspec.yml'. |

Best practice is to have a single buildspec file for all instances of an application.

### Post Deploy Environment Information

Parameters for optional PostDeploy stage configuration.

> **Important:** The PostDeploy stage is designed for tasks that require the application infrastructure to be deployed first, such as integration tests, configuration validation, or exporting configurations. Pre-deployment tasks should be done in the Build stage.

- [PostDeployStageEnabled](#postdeploystageenabled)
- [PostDeployS3StaticHostBucket](#postdeploys3statichostbucket)
- [PostDeployBuildSpec](#postdeploybuildspec)

#### PostDeployStageEnabled

Controls whether the PostDeploy stage is created.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | false |
| Allowed Values | true, false |
| Constraint Description | Must specify true or false. |

When enabled, creates a final pipeline stage to run integration tests, configuration checks, or export configurations (such as OpenAPI specifications from API Gateway). Setting to 'true' creates PostDeployServiceRole, PostDeployProject, PostDeployLogGroup, and adds the PostDeploy stage to the pipeline.

**Usage Patterns:**
1. **API Documentation Export**: Export OpenAPI specs from deployed API Gateway to S3
2. **Integration Testing**: Run integration tests against deployed endpoints
3. **Configuration Validation**: Validate deployed resources meet requirements
4. **Disabled** (default): No PostDeploy resources created, pipeline has only 3 stages (plus any promotion stages)

#### PostDeployS3StaticHostBucket

Optional S3 bucket for PostDeploy stage artifacts.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | "" (empty) |
| Allowed Pattern | `^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$\|^$` |
| Constraint Description | May only contain alphanumeric characters, dashes, and must begin and end with a letter or number. |

Passed as `POST_DEPLOY_S3_STATIC_HOST_BUCKET` environment variable to the PostDeploy CodeBuild project. Used primarily to store artifacts that will be picked up by another process such as static API specification documentation or exported configuration files.

#### PostDeployBuildSpec

Path to PostDeploy buildspec file (local or S3).

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | application-infrastructure/buildspec-postdeploy.yml |
| Allowed Pattern | `^s3:\\/\\/[a-zA-Z0-9][a-zA-Z0-9\\-]{1,61}[a-zA-Z0-9]\\/.*$\|^([a-zA-Z0-9][a-zA-Z0-9_\\-\\/]*)?(buildspec-postdeploy\\.yml)$\|^$` |
| Constraint Description | Must be a valid S3 URI or a local path ending with 'buildspec-postdeploy.yml'. For example, 'buildspec-postdeploy.yml', 'application-infrastructure/buildspec-postdeploy.yml' or 's3://mybucket/buildspec-postdeploy.yml'. May not be empty. |

Best practice is to have a single file for all instances of an application. Default is 'application-infrastructure/buildspec-postdeploy.yml', and leaving blank will use the SAM default buildspec-postdeploy.yml in the root of the repository.

### Promotion (Send to Next Stage)

Additive, default-off parameters that hand a validated build off to the next stage (same or cross account/region) via the receiving account's S3 promotions area.

> **Important:** With all of these parameters at their defaults, the pipeline is structurally unchanged — no `Promote` or `ApproveToPromote` stage is created, and no promotion resources (`PromoteServiceRole`, `PromoteProject`, `PromoteLogGroup`) are created. Promotion is only enabled when `PromoteTargetStageId` is set to a non-empty value.

- [PromoteTargetStageId](#promotetargetstageid)
- [PromoteApprovalRequired](#promoteapprovalrequired)
- [PromoteTargetAccountId](#promotetargetaccountid)
- [PromoteTargetRegion](#promotetargetregion)
- [PromoteTargetBucket](#promotetargetbucket)

#### PromoteTargetStageId

The receiving stage's StageId (the target of promotion).

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | "" (empty) |
| Allowed Pattern | `^$\|^[a-z][a-z0-9-]{0,6}[a-z0-9]$` |
| Constraint Description | May be empty (promotion disabled) or 2 to 8 characters. Lower case alphanumeric and dashes. Must start with a letter and end with a letter or number. |

A non-empty value **enables** the Promote stage (and the Approve-to-Promote gate unless `PromoteApprovalRequired` is `false`); empty (default) disables promotion entirely. Must equal the receiving pipeline's `StageId`. Promotions are written to `promotions/<Prefix>-<ProjectId>/<PromoteTargetStageId>/source.zip` in the target bucket.

#### PromoteApprovalRequired

Controls whether the manual Approve-to-Promote gate is inserted before the Promote stage.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | true |
| Allowed Values | true, false |
| Constraint Description | Must specify true or false. |

> **Warning:** Setting this to `false` removes the human gate and promotes automatically. If the receiving pipeline also has `ReleaseApprovalRequired=false`, the artifact will build and deploy into the target environment with no human review at any point, **including into PROD stages**. Only takes effect when `PromoteTargetStageId` is non-empty.

#### PromoteTargetAccountId

The AWS account ID of the promotion target.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | "" (empty) |
| Allowed Pattern | `^$\|^\\d{12}$` |
| Constraint Description | Must be empty or a 12-digit AWS account ID. |

Leave empty (default) for same-account promotion (the target account is the current account). When non-empty, promotion writes cross-account into the target account's artifacts bucket, and that account must allow this account in its `PromotionSourceAccountIds`.

#### PromoteTargetRegion

The AWS region of the promotion target.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | "" (empty) |
| Allowed Pattern | `^$\|^[a-z]{2}-[a-z]+-\\d$` |
| Constraint Description | Must be empty or a valid AWS region name (e.g., us-east-1). |

Leave empty (default) to use the current region. When non-empty, promotion targets the specified region (cross-region promotion); the only cross-region operation is the S3 write into the receiving-region bucket.

#### PromoteTargetBucket

Explicit name of the target account-wide artifacts bucket to write promotions into.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | "" (empty) |
| Allowed Pattern | `^$\|^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$` |
| Constraint Description | Must be empty or a valid S3 bucket name between 3 and 63 characters. Lower case alphanumeric and dashes. Must start and end with a letter or number. |

Leave empty (default) to derive it as `<S3BucketNameOrgPrefix->cf-artifacts-<targetAccount>-<targetRegion>-an` from the resolved target account/region and this template's `S3BucketNameOrgPrefix`. Set only when the derived name does not match the target bucket.

### External Resources

Parameters for external resources and notifications.

- [ParameterStoreHierarchy](#parameterstorehierarchy)
- [AlarmNotificationEmail](#alarmnotificationemail)
- [CloudFormationSvcRoleIncludeManagedPolicyArns](#cloudformationsvcr oleincludemanagedpolicyarns)
- [CodeBuildSvcRoleIncludeManagedPolicyArns](#codebuildsvcr oleincludemanagedpolicyarns)
- [PostDeploySvcRoleIncludeManagedPolicyArns](#postdeploysvcroleincludemanagedpolicyarns)

#### ParameterStoreHierarchy

SSM Parameter Store hierarchy for application parameters.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | / |
| Allowed Pattern | `^\\/([a-zA-Z0-9_.\\-]*[\\/])*$\|^$` |
| Constraint Description | Must only contain alpha-numeric, dashes, underscores, or slashes. Must be a single slash or begin and end with a slash. |

Parameters specific to the application may be organized within a hierarchy. For example, `/Finance/ops/` would generate `/Finance/ops/<DeployEnvironment>/<Prefix>-<ProjectId>-<StageId>/<parameterName>`.

#### AlarmNotificationEmail

Email address for pipeline notifications.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | None |
| Allowed Pattern | `^[\\w\\-\\.]+@([\\w\\-]+\\.)+[\\w\\-]{2,4}$` |
| Constraint Description | A valid email address |

Email address to send notifications to when pipeline events occur. Be sure to check the inbox for SNS subscription confirmation.

#### CloudFormationSvcRoleIncludeManagedPolicyArns

Additional managed policies for CloudFormation service role.

| Attribute | Setting |
|-----------|---------|
| Type | CommaDelimitedList |
| Default | "" (empty) |
| Allowed Pattern | `^$\|^arn:aws:iam::\\d{12}:policy\\/[a-zA-Z0-9_\\-]+(?:\\/[a-zA-Z0-9_\\-]+)*$` |
| Constraint Description | Must be an empty string or comma delimited valid IAM Policy ARNs |

List of IAM Managed Policy ARNs to add to the CloudFormation Service Role.

#### CodeBuildSvcRoleIncludeManagedPolicyArns

Additional managed policies for CodeBuild service role.

| Attribute | Setting |
|-----------|---------|
| Type | CommaDelimitedList |
| Default | "" (empty) |
| Allowed Pattern | `^$\|^arn:aws:iam::\\d{12}:policy\\/[a-zA-Z0-9_\\-]+(?:\\/[a-zA-Z0-9_\\-]+)*$` |
| Constraint Description | Must be an empty string or comma delimited valid IAM Policy ARNs |

List of IAM Managed Policy ARNs to add to the CodeBuild Service Role.

#### PostDeploySvcRoleIncludeManagedPolicyArns

Additional managed policies for PostDeploy service role.

| Attribute | Setting |
|-----------|---------|
| Type | CommaDelimitedList |
| Default | "" (empty) |
| Allowed Pattern | `^$\|^arn:aws:iam::\\d{12}:policy\\/[a-zA-Z0-9_\\-]+(?:\\/[a-zA-Z0-9_\\-]+)*$` |
| Constraint Description | Must be an empty string or comma delimited valid IAM Policy ARNs in the format: arn:aws:iam::{account_id}:policy/{policy_name} |

List of IAM Managed Policy ARNs to add to the Post Deploy Stage Service Role. Use when external resources provide policies to interact with them.

### Code Repository

Parameters for GitHub repository configuration.

- [Repository](#repository)
- [RepositoryBranch](#repositorybranch)
- [GitHubConnectionArn](#githubconnectionarn)

#### Repository

GitHub repository in owner/repository format.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | None |
| Allowed Pattern | `^[a-zA-Z0-9][a-zA-Z0-9_\\-]{0,62}[a-zA-Z0-9]\\/[a-zA-Z0-9][a-zA-Z0-9_\\-]{0,62}[a-zA-Z0-9]$` |
| Min Length | 2 |
| Constraint Description | Must be a valid owner/repository format for GitHub |

For GitHub repositories, use the format 'username/my-repo' or 'organization/my-repo'.

#### RepositoryBranch

Branch of GitHub repository to monitor.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | main |
| Allowed Pattern | `^[a-zA-Z0-9][a-zA-Z0-9_\\-\\/]{0,14}[a-zA-Z0-9]$` |
| Constraint Description | Must be a valid branch name |

Typically this is the same name as the stage, but may be different if there are multiple deploys operating off the same branch.

#### GitHubConnectionArn

ARN of the GitHub connection in AWS CodeConnections.

| Attribute | Setting |
|-----------|---------|
| Type | String |
| Default | None |
| Allowed Pattern | `^arn:aws:codeconnections:\\S+:\\d{12}:connection\\/\\S+$` |
| Constraint Description | A valid ARN for a GitHub connection |

The ARN of the GitHub connection to use for the repository. You must create a GitHub connection first in AWS CodeConnections. The ARN is in the connection details page.

> **Note:** To create a GitHub connection, go to AWS CodeConnections in the AWS Console, create a new connection, and authorize it with your GitHub account. Copy the connection ARN for use in this parameter.

## Resources

This template creates the following resources:

- [SourceEventServiceRole](#sourceeventservicerole) - AWS::IAM::Role (Conditional: IsNotDevelopment)
- [CodePipelineServiceRole](#codepipelineservicerole) - AWS::IAM::Role (Conditional: IsNotDevelopment)
- [CodeBuildServiceRole](#codebuildservicerole) - AWS::IAM::Role (Conditional: IsNotDevelopment)
- [PostDeployServiceRole](#postdeployservicerole) - AWS::IAM::Role (Conditional: IsPostDeployEnabledAndNotDev)
- [CodeDeployServiceRole](#codedeployservicerole) - AWS::IAM::Role
- [CloudFormationSvcRole](#cloudformationsvcr ole) - AWS::IAM::Role
- [CodeBuildProject](#codebuildproject) - AWS::CodeBuild::Project (Conditional: IsNotDevelopment)
- [CodeBuildLogGroup](#codebuildloggroup) - AWS::Logs::LogGroup (Conditional: IsNotDevelopment)
- [PostDeployProject](#postdeployproject) - AWS::CodeBuild::Project (Conditional: IsPostDeployEnabledAndNotDev)
- [PostDeployLogGroup](#postdeployloggroup) - AWS::Logs::LogGroup (Conditional: IsPostDeployEnabledAndNotDev)
- [PromoteServiceRole](#promoteservicerole) - AWS::IAM::Role (Conditional: IsPromoteEnabledAndNotDev)
- [PromoteProject](#promoteproject) - AWS::CodeBuild::Project (Conditional: IsPromoteEnabledAndNotDev)
- [PromoteLogGroup](#promoteloggroup) - AWS::Logs::LogGroup (Conditional: IsPromoteEnabledAndNotDev)
- [ProjectPipeline](#projectpipeline) - AWS::CodePipeline::Pipeline (Conditional: IsNotDevelopment)
- [PipelineNotificationTopic](#pipelinenotificationtopic) - AWS::SNS::Topic
- [PipelineStartedRule](#pipelinestartedrule) - AWS::Events::Rule
- [PipelineSucceededRule](#pipelinesucceededrule) - AWS::Events::Rule
- [PipelineFailedRule](#pipelinefailedrule) - AWS::Events::Rule
- [PipelineNotificationTopicPolicy](#pipelinenotificationtopicpolicy) - AWS::SNS::TopicPolicy

### SourceEventServiceRole

Type: AWS::IAM::Role  
Condition: IsNotDevelopment

Service role that allows EventBridge to trigger CodePipeline execution. This role has permission to start the pipeline execution.

**Key Properties:**
- Allows events.amazonaws.com to assume the role
- Grants codepipeline:StartPipelineExecution permission for the specific pipeline

### CodePipelineServiceRole

Type: AWS::IAM::Role  
Condition: IsNotDevelopment

Service role for CodePipeline to access resources during pipeline execution.

**Key Permissions:**
- **Build Phase**: Full access to CodeBuild project and report groups
- **Deploy Phase**: Full access to CloudFormation stack operations
- **Artifacts**: Read/write access to S3 artifacts bucket
- **IAM**: PassRole permission for CloudFormation service role
- **CodeConnections**: UseConnection permission for GitHub connection
- **SNS**: sns:Publish to the pipeline notification topic (for manual approval action notifications)

> **Important:** This role includes permissions for both CodeConnections and the deprecated CodeStar Connections. The Pipeline Source Stage currently only works with CodeStar Connections provider, though CodeConnections is the recommended approach.

> **Two different roles use the connection.** This `CodePipelineServiceRole` is the pipeline's **runtime** role — it holds `UseConnection` and is what CodePipeline assumes when the Source action runs. It is *not* the role that fails the deploy if connection permissions are missing. At **deploy time**, CloudFormation acts as the separate **Pipeline Management** service role to create the pipeline, and CodePipeline requires that role to hold `codestar-connections:PassConnection` on the connection. That `PassConnection` grant lives on the Pipeline Management role and is enabled per prefix via `EnableGitHubConnectionAccess` on [prefix-based-infrastructure](../account/prefix-based-infrastructure-README.md) — not in this template.

### CodeBuildServiceRole

Type: AWS::IAM::Role  
Condition: IsNotDevelopment

Service role for CodeBuild to access resources during the build phase.

**Key Permissions:**
- **Logs**: Full access to its CodeBuild log group and that group's log streams (granted by two statements, one on the log group ARN and one on the log stream ARN)
- **Artifacts**: Read/write access to S3 artifacts bucket
- **SSM**: Read/write access to Parameter Store hierarchy
- **S3 Assets**: Copy assets to S3 buckets by path, application tag, or deployment tag
- **Static Host**: Access to S3StaticHostBucket if specified
- **Remote Buildspec**: Access to S3-hosted buildspec file if specified

### PostDeployServiceRole

Type: AWS::IAM::Role  
Condition: IsPostDeployEnabledAndNotDev

Service role for PostDeploy CodeBuild project. Only created when PostDeployStageEnabled="true". Provides similar permissions to CodeBuildServiceRole for consistent execution environment.

**Key Permissions:**
- **Logs**: Full access to its CodeBuild log group and that group's log streams (granted by two statements, one on the log group ARN and one on the log stream ARN)
- **Artifacts**: Read/write access to S3 artifacts bucket
- **SSM**: Read/write access to Parameter Store hierarchy
- **S3 Assets**: Same access patterns as CodeBuildServiceRole
- **Static Host**: Access to PostDeployS3StaticHostBucket if specified
- **Remote Buildspec**: Access to S3-hosted buildspec-postdeploy file if specified
- **Stack Read**: Read-only access (`cloudformation:Describe*`, `Get*`, `List*`) to this deployment's application stack (`${Prefix}-${ProjectId}-${StageId}-application`)
- **API Gateway Read**: Read-only access (`apigateway:Get*`, `List*`) to REST APIs, stages, and deployments tagged `atlantis:ApplicationDeploymentId = ${Prefix}-${ProjectId}-${StageId}`, for exports such as OpenAPI specifications
- **Managed Policies**: Any ARNs passed in PostDeploySvcRoleIncludeManagedPolicyArns. Access to the resources the application creates must come from one of these.

**Use Cases:**
- Integration tests against deployed application
- Configuration validation and health checks
- Exporting configurations (e.g., OpenAPI specs from API Gateway)
- Post-deployment data migration or setup tasks

### CodeDeployServiceRole

Type: AWS::IAM::Role

Service role passed to application infrastructure for Lambda function deployments.

**Key Properties:**
- Allows codedeploy.amazonaws.com to assume the role
- Attached managed policy: AWSCodeDeployRoleForLambda

### CloudFormationSvcRole

Type: AWS::IAM::Role

Service role for CloudFormation to create and manage application infrastructure resources.

**Key Permissions:**
- **IAM**: Full access to worker roles and policies for this deployment
- **CloudFormation**: Full access to application stack and transforms
- **CodeDeploy**: Full CRUD for deployment resources
- **Artifacts**: Read/write access to S3 artifacts bucket
- **API Gateway**: Full CRUD with tag-based scoping
- **EventBridge**: Full CRUD for rules and schedules
- **SQS/SNS**: Full CRUD for queues and topics
- **Step Functions**: Full CRUD for state machines
- **S3**: Full CRUD for deployment-specific buckets
- **Lambda**: Full CRUD for functions, layers, and event source mappings
- **DynamoDB**: Full CRUD for tables
- **CloudWatch**: Limited CRUD for dashboards, alarms, and log groups, plus `logs:DescribeLogGroups` on `*` (list-only, the action has no resource type)
- **SSM**: Read-only access to Parameter Store
- **Secrets Manager**: Create, update, delete, and tag secrets named for this deployment (no read of secret values)
- **Lambda Layers**: Access to AWS-provided Lambda Insights and Parameters/Secrets extensions

**Secrets Manager Access:**
The role includes two Secrets Manager policy statements:
- `SecretsManagerCRUDThisDeploymentOnly`: `secretsmanager:CreateSecret`, `secretsmanager:UpdateSecret`, `secretsmanager:DeleteSecret`, `secretsmanager:PutSecretValue`, `secretsmanager:DescribeSecret`, `secretsmanager:TagResource`, and `secretsmanager:UntagResource` on `arn:aws:secretsmanager:<region>:<account>:secret:<Prefix>-<ProjectId>-<StageId>-*`
- `SecretsManagerGetRandomPassword`: `secretsmanager:GetRandomPassword` on `*` (this action has no resource type). It supports `GenerateSecretString` when the application stack creates a secret.

> **Note:** `secretsmanager:GetSecretValue` is intentionally **not** granted. The role can create and manage the secrets of this deployment but cannot read their values. This enables the application stack to create the `<Prefix>-<ProjectId>-<StageId>-OriginSecret` secret that the network template reads for `ApiOriginProtection` (see [template-network-route53-cloudfront-s3-apigw](../network/template-network-route53-cloudfront-s3-apigw-README.md)).
>
> Applications receive these statements at their next pipeline stack update (the role is created by each pipeline stack), not when the service roles are updated.

### CodeBuildProject

Type: AWS::CodeBuild::Project  
Condition: IsNotDevelopment

CodeBuild project for building and packaging the SAM application.

**Key Properties:**
- **Compute**: BUILD_GENERAL1_SMALL Linux container
- **Image**: aws/codebuild/amazonlinux-x86_64-standard:5.0 (Amazon Linux 2023 with Node 22, Python 3.13, Java corretto21)
- **Caching**: Local custom cache for faster builds
- **Artifacts**: Packaged as ZIP from CodePipeline
- **Environment Variables**: Comprehensive set including AWS_REGION, PREFIX, PROJECT_ID, STAGE_ID, DEPLOY_ENVIRONMENT, etc.

### CodeBuildLogGroup

Type: AWS::Logs::LogGroup  
Condition: IsNotDevelopment

CloudWatch log group for CodeBuild project logs with 90-day retention policy.

### PostDeployProject

Type: AWS::CodeBuild::Project  
Condition: IsPostDeployEnabledAndNotDev

CodeBuild project for post-deployment tasks. Only created when PostDeployStageEnabled="true".

**Key Properties:**
- **Compute**: Same as CodeBuildProject (BUILD_GENERAL1_SMALL)
- **Image**: Same as CodeBuildProject for consistency
- **Caching**: Local custom cache
- **Artifacts**: Packaged as ZIP from CodePipeline
- **Environment Variables**: Same as CodeBuildProject, plus POST_DEPLOY_S3_STATIC_HOST_BUCKET
- **Buildspec**: Supports local or S3-hosted buildspec-postdeploy files

**Use Cases:**
- Running integration tests against deployed endpoints
- Validating deployed resources meet requirements
- Exporting API documentation from deployed API Gateway
- Post-deployment configuration tasks

### PostDeployLogGroup

Type: AWS::Logs::LogGroup  
Condition: IsPostDeployEnabledAndNotDev

CloudWatch log group for PostDeploy CodeBuild project logs. Only created when PostDeployStageEnabled="true".

**Key Properties:**
- Log group name: `/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-PostDeploy`
- Retention: 90 days (matches Build stage)
- Deletion policy: Delete
- Update/replace policy: Retain

### PromoteServiceRole

Type: AWS::IAM::Role  
Condition: IsPromoteEnabledAndNotDev

Sourced from the `promote-service-role.yml` module via `AWS::Include`. This is the **sole** cross-account writer for promotion — the `CodeBuildServiceRole` is never granted cross-account promotion write permissions. Only created when `PromoteTargetStageId` is non-empty (promotion enabled) and `DeployEnvironment` is not `DEV`.

**Key Permissions:**
- **Logs**: Full access to its CodeBuild log group (`PromoteLogGroup`) and that group's log streams (granted by two statements, one on the log group ARN and one on the log stream ARN)
- **Read local SourceArtifact**: Read access to the local `S3ArtifactsBucket` (to read the pipeline's SourceArtifact)
- **Write promotion to target**: `s3:PutObject`, `s3:GetObject`, `s3:GetObjectVersion` scoped to `arn:aws:s3:::<resolved PromoteTargetBucket>/promotions/*` only (plus `s3:PutObjectAcl` when the target bucket ownership is not enforced)

**Least privilege:** write access is confined to the `promotions/*` prefix in the resolved target bucket; the role cannot access any other key or bucket.

### PromoteProject

Type: AWS::CodeBuild::Project  
Condition: IsPromoteEnabledAndNotDev

Sourced from the `promote-project.yml` module via `AWS::Include`. A dedicated CodeBuild project (named `${Prefix}-${ProjectId}-${StageId}-Promote`) that re-uploads the pipeline's existing SourceArtifact as `source.zip` to the target bucket and writes the audit manifest (`promote.json`). Uses the same compute/image as the Build stage, but with a framework-owned inline buildspec (no app-repo buildspec override is supported for promotion).

**Key Properties:**
- **Service role**: `PromoteServiceRole`
- **Inline buildspec**: resolves the commit SHA (`CODEBUILD_RESOLVED_SOURCE_VERSION`), zips the SourceArtifact contents, writes `promote.json` first, then `source.zip` last (so the EventBridge trigger on the receiving side only fires once the manifest already exists)
- **Environment Variables**: `PREFIX`, `PROJECT_ID`, `STAGE_ID`, `PROMOTE_TARGET_STAGE_ID`, `PROMOTE_TARGET_BUCKET`, `PROMOTE_TARGET_REGION`, `PROMOTE_TARGET_ACCOUNT_ID`, `SOURCE_ACCOUNT_ID`, `AWS_REGION`, `PROMOTION_KEY_PREFIX`

### PromoteLogGroup

Type: AWS::Logs::LogGroup  
Condition: IsPromoteEnabledAndNotDev

Sourced from the `promote-log-group.yml` module via `AWS::Include`. Dedicated CloudWatch log group for the Promote CodeBuild project logs.

**Key Properties:**
- Log group name: `/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Promote`
- Retention: 90 days (matches Build stage)

### ProjectPipeline

Type: AWS::CodePipeline::Pipeline  
Condition: IsNotDevelopment

The main CodePipeline that orchestrates the entire CI/CD workflow.

**Pipeline Structure (PostDeploy Disabled):**
1. **Source Stage**: Retrieves code from GitHub repository via CodeConnections
2. **Build Stage**: Executes CodeBuild project to build and package
3. **Deploy Stage**: 
   - GenerateChangeSet: Creates CloudFormation changeset
   - ExecuteChangeSet: Executes the changeset to deploy infrastructure

**Pipeline Structure (PostDeploy Enabled):**
1. **Source Stage**: Retrieves code from GitHub repository via CodeConnections
2. **Build Stage**: Executes CodeBuild project to build and package
3. **Deploy Stage**: 
   - GenerateChangeSet: Creates CloudFormation changeset
   - ExecuteChangeSet: Executes the changeset to deploy infrastructure
4. **PostDeploy Stage**: Executes PostDeploy CodeBuild project (action named `PackageExport`)

**Pipeline Structure (Promotion Enabled):**

When `PromoteTargetStageId` is non-empty, the pipeline gains one or two additional stages appended after Deploy/PostDeploy:
5. **ApproveToPromote Stage** (only when `PromoteApprovalRequired="true"`, the default): A manual approval action named `ApproveToPromote` that publishes to `PipelineNotificationTopic` and must be approved before the Promote stage runs.
6. **Promote Stage**: Runs the `PromoteProject` CodeBuild project (action named `Promote`), which reuses the Source stage's `SourceArtifact` (no re-clone) to write `source.zip` and `promote.json` to the receiving account's S3 promotions area.

With all promotion parameters left at their defaults (`PromoteTargetStageId=""`), neither stage is added and the pipeline is structurally identical to the pre-promotion pipeline.

**Key Properties:**
- Source provider: CodeStarSourceConnection (deprecated but required for functionality)
- Connection: Uses GitHubConnectionArn parameter
- Artifact store: S3ArtifactsBucket
- Service role: CodePipelineServiceRole
- Artifacts: SourceArtifact, BuildArtifact, PostDeployArtifact (if enabled)

> **Note:** The Source stage uses CodeStarSourceConnection provider (deprecated) instead of CodeConnections because the Pipeline Source Stage currently only works with CodeStar. AWS recommends using CodeConnections for new connections, but the pipeline configuration must use the deprecated provider name.

### PipelineNotificationTopic

Type: AWS::SNS::Topic

SNS topic for pipeline execution notifications with email subscription.

### PipelineStartedRule

Type: AWS::Events::Rule

EventBridge rule that sends notification when pipeline execution starts.

**Notification Format:**
- Subject: `Pipeline <pipeline-name> Started`
- Message body uses labeled fields on separate lines (Status, Pipeline, Execution ID, Time, Console Link) with blank-line separation between the header summary and detail fields

### PipelineSucceededRule

Type: AWS::Events::Rule

EventBridge rule that sends notification when pipeline execution succeeds.

**Notification Format:**
- Subject: `Pipeline <pipeline-name> Succeeded`
- Message body uses labeled fields on separate lines (Status, Pipeline, Execution ID, Time, Console Link) with blank-line separation between the header summary and detail fields

### PipelineFailedRule

Type: AWS::Events::Rule

EventBridge rule that sends notification when pipeline execution fails.

**Notification Format:**
- Subject: `ALERT: Pipeline <pipeline-name> Failed`
- Message body uses labeled fields on separate lines (Status, Pipeline, Execution ID, Time, Console Link) with blank-line separation between the header summary and detail fields
- Includes call-to-action: "Please check the pipeline for errors."

### PipelineNotificationTopicPolicy

Type: AWS::SNS::TopicPolicy

Policy that allows EventBridge to publish messages to the notification topic.

## Outputs

### ProjectPipeline

Condition: IsNotDevelopment

Direct link to the CodePipeline in AWS Console.

**Value:** `https://${AWS::Region}.console.aws.amazon.com/codesuite/codepipeline/pipelines/${Prefix}-${ProjectId}-${StageId}-Pipeline/view?region=${AWS::Region}`

### Repository

Direct link to the GitHub repository.

**Value:** `https://github.com/${Repository}`

## Conditions

The template uses several conditions to control resource creation:

- **IsNotDevelopment**: True when DeployEnvironment is not "DEV"
- **UseS3BucketNameOrgPrefix**: True when S3BucketNameOrgPrefix is not empty
- **HasPermissionsBoundaryArn**: True when PermissionsBoundaryArn is not empty
- **HasS3StaticHostBucket**: True when S3StaticHostBucket is not empty
- **HasS3BuildSpecLocation**: True when BuildSpec starts with "s3:"
- **UseDefaultBuildSpecLocation**: True when BuildSpec is empty
- **HasManagedPoliciesForCloudFormationSvcRole**: True when CloudFormationSvcRoleIncludeManagedPolicyArns is not empty
- **HasManagedPoliciesForCodeBuildSvcRole**: True when CodeBuildSvcRoleIncludeManagedPolicyArns is not empty
- **IsPostDeployEnabled**: True when PostDeployStageEnabled is "true" - controls inclusion of the PostDeploy stage
- **HasPostDeployS3StaticHostBucket**: True when PostDeployS3StaticHostBucket is not empty
- **HasPostDeployBuildSpecS3Location**: True when PostDeployBuildSpec starts with "s3:" and PostDeploy is enabled
- **UseDefaultPostDeployBuildSpecLocation**: True when PostDeployBuildSpec is empty
- **HasManagedPoliciesForPostDeploySvcRole**: True when PostDeploySvcRoleIncludeManagedPolicyArns is not empty
- **IsPostDeployEnabledAndNotDev**: True when both IsNotDevelopment and IsPostDeployEnabled are true — controls creation of PostDeployServiceRole, PostDeployProject, and PostDeployLogGroup
- **IsPromoteEnabled**: True when PromoteTargetStageId is not empty
- **IsPromoteApprovalRequired**: True when PromoteApprovalRequired is "true"
- **IsPromoteEnabledAndApprovalRequired**: True when both IsPromoteEnabled and IsPromoteApprovalRequired are true — controls creation of the ApproveToPromote stage
- **IsPromoteEnabledAndNotDev**: True when both IsNotDevelopment and IsPromoteEnabled are true — controls creation of PromoteServiceRole, PromoteProject, and PromoteLogGroup
- **HasPromoteTargetAccount**: True when PromoteTargetAccountId is not empty
- **HasPromoteTargetRegion**: True when PromoteTargetRegion is not empty
- **HasPromoteTargetBucket**: True when PromoteTargetBucket is not empty

## Examples

### Basic GitHub Deployment

```yaml
Parameters:
  Prefix: "acme"
  ProjectId: "myapp"
  StageId: "prod"
  DeployEnvironment: "PROD"
  S3ArtifactsBucket: "aws-sam-cli-managed-default-samclisourcebucket-abc123"
  BuildSpec: "application-infrastructure/buildspec.yml"
  AlarmNotificationEmail: "devops@example.com"
  Repository: "myorg/my-serverless-app"
  RepositoryBranch: "main"
  GitHubConnectionArn: "arn:aws:codeconnections:us-east-1:123456789012:connection/abc123-def456"
```

### With Static Hosting

```yaml
Parameters:
  Prefix: "acme"
  ProjectId: "webapp"
  StageId: "prod"
  DeployEnvironment: "PROD"
  S3ArtifactsBucket: "aws-sam-cli-managed-default-samclisourcebucket-abc123"
  S3StaticHostBucket: "acme-webapp-static-content"
  AlarmNotificationEmail: "devops@example.com"
  Repository: "myorg/webapp"
  RepositoryBranch: "main"
  GitHubConnectionArn: "arn:aws:codeconnections:us-east-1:123456789012:connection/abc123-def456"
```

### With PostDeploy Stage for API Documentation Export

```yaml
Parameters:
  Prefix: "acme"
  ProjectId: "api-service"
  StageId: "prod"
  DeployEnvironment: "PROD"
  S3ArtifactsBucket: "aws-sam-cli-managed-default-samclisourcebucket-abc123"
  PostDeployStageEnabled: "true"
  PostDeployS3StaticHostBucket: "acme-api-docs-bucket"
  PostDeployBuildSpec: "application-infrastructure/buildspec-postdeploy.yml"
  AlarmNotificationEmail: "devops@example.com"
  Repository: "myorg/api-service"
  RepositoryBranch: "main"
  GitHubConnectionArn: "arn:aws:codeconnections:us-east-1:123456789012:connection/abc123-def456"
```

### With Promotion to a Downstream Stage

```yaml
Parameters:
  Prefix: "acme"
  ProjectId: "myapp"
  StageId: "test"
  DeployEnvironment: "TEST"
  S3ArtifactsBucket: "aws-sam-cli-managed-default-samclisourcebucket-abc123"
  AlarmNotificationEmail: "devops@example.com"
  Repository: "myorg/my-serverless-app"
  RepositoryBranch: "test"
  GitHubConnectionArn: "arn:aws:codeconnections:us-east-1:123456789012:connection/abc123-def456"
  PromoteTargetStageId: "beta"
  PromoteApprovalRequired: "true"
  PromoteTargetAccountId: "222233334444"
  PromoteTargetRegion: ""
  PromoteTargetBucket: ""
```

This promotes a validated `test`-stage build to the `beta` stage in account `222233334444` (same region), pausing for manual `ApproveToPromote` approval before the Promote stage writes the archive. Deploy [template-pipeline-s3-source.yml](template-pipeline-s3-source-README.md) as the `beta` pipeline in the target account to receive it.

## Troubleshooting

### GitHub Connection Issues

**Symptom:** Pipeline fails to retrieve source from GitHub.

**Possible Causes:**
- GitHub connection not authorized
- Connection ARN incorrect
- Repository or branch doesn't exist
- Insufficient permissions on GitHub repository

**Solutions:**
1. Verify GitHub connection is in "Available" status in AWS CodeConnections
2. Re-authorize the connection if needed
3. Verify Repository parameter matches GitHub repository (owner/repo format)
4. Check GitHub repository permissions allow AWS access

### Pipeline Not Triggering

**Symptom:** Pipeline doesn't start when code is pushed to GitHub.

**Possible Causes:**
- GitHub webhooks not configured
- Connection not properly authorized
- Branch name doesn't match parameter

**Solutions:**
1. Check GitHub webhooks are configured for the repository
2. Verify connection is authorized and active
3. Manually trigger pipeline to test if issue is with automatic triggering

### Build Stage Fails

**Symptom:** Build stage fails with errors in CodeBuild logs.

**Solutions:**
1. Review CodeBuild logs in CloudWatch
2. Verify buildspec.yml syntax and commands
3. Check CodeBuildServiceRole has necessary permissions
4. Test build locally using SAM CLI

### Deploy Stage Fails

**Symptom:** Deploy stage fails during changeset creation or execution.

**Solutions:**
1. Review CloudFormation changeset for errors
2. Check CloudFormationSvcRole has permissions for all resources
3. Verify parameter overrides match template parameters

### PostDeploy Stage Fails

**Symptom:** PostDeploy stage fails with errors in CodeBuild logs.

**Possible Causes:**
- buildspec-postdeploy.yml syntax errors
- Deployed resources not accessible
- Insufficient IAM permissions
- Integration tests failing

**Solutions:**
1. Review PostDeploy CodeBuild logs in CloudWatch
2. Verify deployed resources are accessible and healthy
3. Check PostDeployServiceRole has necessary permissions (add access to application resources through PostDeploySvcRoleIncludeManagedPolicyArns)
4. Test integration tests locally if possible
5. Verify POST_DEPLOY_S3_STATIC_HOST_BUCKET is correct

### Promote Stage Fails or Receiving Pipeline Doesn't Trigger

**Symptom:** The Promote stage succeeds but the receiving pipeline never starts, or the Promote stage fails with an S3 access error.

**Possible Causes:**
- `PromoteTargetStageId` does not match the receiving pipeline's `StageId`
- Cross-account promotion but the receiving account's `PromotionSourceAccountIds` does not include this account
- The receiving account's account-wide artifacts bucket does not have EventBridge notifications enabled (`EnablePromotionTrigger`)
- `PromoteTargetBucket` (or the derived bucket name) does not match the actual target bucket

**Solutions:**
1. Verify `PromoteTargetStageId` equals the receiving pipeline's `StageId` exactly
2. For cross-account promotion, confirm the target account's `account-wide-infrastructure.yml` stack includes this account in `PromotionSourceAccountIds`
3. Confirm the target account-wide bucket was deployed with `EnablePromotionTrigger="true"`
4. Check the Promote CodeBuild logs (`/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Promote`) for the exact S3 error
5. If using an explicit `PromoteTargetBucket`, verify it matches the receiving account's actual bucket name

## Related Templates

This template is commonly used with:

- **Service Role Templates**: 
  - [template-service-role-pipeline.yml](../service-role/template-service-role-pipeline-README.md)

- **Storage Templates**:
  - [template-storage-s3-artifacts.yml](../storage/template-storage-s3-artifacts-README.md)
  - [template-storage-s3-devops.yml](../storage/template-storage-s3-devops-README.md)

- **Promotion**:
  - [template-pipeline-s3-source.yml](template-pipeline-s3-source-README.md) - Receiving pipeline for the Promote stage's output; deploy this in the target account/stage when using the Promotion parameter group
  - [account-wide-infrastructure.yml](../account/account-wide-infrastructure-README.md) - Provides the account-wide artifacts bucket, cross-account promotion bucket policy, and EventBridge opt-in that the receiving pipeline depends on

- **Application Infrastructure**: Your SAM template being deployed by the pipeline

## Use With

- Application Infrastructure (API Gateway, Event Bridge, Lambda, Step Functions, S3, DynamoDB, etc)
- OPTIONAL: Route53 and CloudFront for custom domains

## Security Considerations

1. **GitHub Connection Security**: GitHub connections use OAuth for secure authentication
2. **Least Privilege**: All IAM roles follow least-privilege principles
3. **Permissions Boundaries**: Support for permissions boundaries to enforce organizational policies
4. **Resource Tagging**: All resources tagged with atlantis:ApplicationDeploymentId
5. **Promotion Approval Gates**: `PromoteApprovalRequired` defaults to `true`. Setting it to `false` removes the human Approve-to-Promote gate; combined with `ReleaseApprovalRequired=false` on the receiving pipeline, this yields a fully ungated path into the target environment, including PROD stages. Disabling both is auditable via the admin-ops approval-audit CLI (see `docs/admin-ops/`).
6. **Cross-Account Write Scope**: Promotion cross-account writes are performed solely by `PromoteServiceRole`, scoped to the `promotions/*` prefix of the resolved target bucket — no other role can write cross-account.

## Cost Considerations

**Monthly Costs (approximate):**
- CodePipeline: $1 per active pipeline
- CodeBuild: $0.005 per build minute (BUILD_GENERAL1_SMALL)
- S3: Storage costs for artifacts
- CloudWatch Logs: $0.50 per GB ingested + $0.03 per GB stored
- SNS: $0.50 per million notifications (minimal)
- CodeConnections: No additional charge

## Additional Resources

- [AWS CodeConnections Documentation](https://docs.aws.amazon.com/codeconnections/latest/userguide/)
- [AWS CodePipeline User Guide](https://docs.aws.amazon.com/codepipeline/latest/userguide/)
- [AWS CodeBuild User Guide](https://docs.aws.amazon.com/codebuild/latest/userguide/)
- [GitHub Repository](https://github.com/63Klabs/atlantis-sam-templates/)
