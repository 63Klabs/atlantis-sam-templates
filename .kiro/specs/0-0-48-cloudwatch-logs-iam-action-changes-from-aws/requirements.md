# Requirements Document

**Spec:** v0.0.48 CloudWatch Logs IAM Action Changes from AWS

## Introduction

AWS is changing how Amazon CloudWatch Logs authorizes IAM actions. The issue says the change takes effect April 26, 2027, and AWS is rolling it out region by region. After the change, an IAM statement must use a log group ARN (`arn:aws:logs:<region>:<account>:log-group:<name>`) to authorize log group actions. A log stream ARN (ending in `:*` or `:log-stream:<name>`) will authorize only the four log stream actions: `logs:CreateLogStream`, `logs:DeleteLogStream`, `logs:GetLogEvents`, and `logs:PutLogEvents`.

The CodeBuild, PostDeploy, and Promote service roles created by the pipeline templates grant `logs:*` only on the log stream form of their log group ARN, so they lose all log group actions after the change. Separately, `logs:DescribeLogGroups` has no resource type, and the roles that need it grant it on `log-group:*` or not at all. This spec covers four changes:
- Add a statement on the plain log group ARN to each of the CodeBuild, PostDeploy, and Promote roles.
- Grant `logs:DescribeLogGroups` on `Resource: "*"` to the storage management, pipeline management, and pipeline CloudFormation service roles.
- Add a regression test.
- Publish a developer advisory for applications built from the starters, which do not receive updates from this repository.

Every existing statement stays unchanged, as AWS's guidance asks, so no role loses access before, during, or after the regional rollout.

- **GitHub Issue**: [#12](https://github.com/63Klabs/atlantis-sam-templates/issues/12). Also addresses the `logs:DescribeLogGroups` part of [#13](https://github.com/63Klabs/atlantis-sam-templates/issues/13).
- **Type**: fix
- **Plan**: [PLAN.md](PLAN.md) (locked 2026-12-08, Decisions 1 to 6)
- **Related**: [#16](https://github.com/63Klabs/atlantis-sam-templates/issues/16) (codebuild-crud log group scope), [#17](https://github.com/63Klabs/atlantis-sam-templates/issues/17) (narrow `logs:*`), starter issues [00#9](https://github.com/63Klabs/atlantis-starter-00-basic-apigw-lambda-nodejs/issues/9), [01#7](https://github.com/63Klabs/atlantis-starter-01-basic-apigw-lambda-py/issues/7), [02#15](https://github.com/63Klabs/atlantis-starter-02-apigw-lambda-cache-data-nodejs/issues/15), [03#4](https://github.com/63Klabs/atlantis-starter-03-serverless-codebuild-container/issues/4)

## Glossary

- **Log group ARN**: `arn:aws:logs:<region>:<account>:log-group:<name>`, with nothing after the name.
- **Log stream ARN**: a log group ARN followed by `:*` or `:log-stream:<name>`. `Fn::GetAtt <LogGroup>.Arn` returns the `:*` form.
- **Stream actions**: `logs:CreateLogStream`, `logs:DeleteLogStream`, `logs:GetLogEvents`, `logs:PutLogEvents`.
- **CodeBuild-type roles**: the roles built from `templates/v2/modules/pipeline/codebuild-service-role.yml`, `postdeploy-service-role.yml`, and `promote-service-role.yml`.
- **Describe roles**: the roles built from `templates/v2/modules/management-roles/storage-mgmt-role.yml`, `templates/v2/modules/management-roles/pipeline-mgmt-role.yml`, and `templates/v2/modules/pipeline/cloudformation-svc-role.yml`.
- **Consuming templates**: the templates that include the changed modules through `AWS::Include`:
  - `template-pipeline.yml` (v2.0.24), `template-pipeline-github.yml` (v2.0.6), `template-pipeline-s3-source.yml` (v2.0.1), and `template-pipeline-build-only.yml` (v2.0.7), in `templates/v2/pipeline/`
  - `templates/v2/account/prefix-based-infrastructure.yml` (v2.0.2)
  - `template-service-role-pipeline.yml` (v0.0.19) and `template-service-role-storage.yml` (v0.0.4), in `templates/v2/service-role/`
- **Advisory**: the new end-user page `docs/end-user/cloudwatch-logs-log-group-arn-change.md`.
- **Test suite**: the fast unit tests under `tests/`, run with the repository `.venv`.

## Verified Behavior

These facts were confirmed during planning (PLAN.md Sections 2 and 3) and drive the requirements:

1. The Service Authorization Reference lists exactly four CloudWatch Logs actions with the required resource type `log-stream*`: the stream actions. `logs:CreateLogGroup` requires `log-group*`. `logs:DescribeLogGroups` has no resource type.
2. AWS's documented combined pattern (CloudWatch Logs identity-based policy Example 3c) uses one statement on the log group ARN and one on the log stream ARN.
3. The only statements in `templates/v2/` that grant non-stream actions on a log stream ARN with a literal log group name are `AllowCodeBuildToManageItsLogs` (`codebuild-service-role.yml:53`), `AllowPostDeployToManageItsLogs` (`postdeploy-service-role.yml:62`), and `AllowPromoteToManageItsLogs` (`promote-service-role.yml:63`). Every other `logs:` statement ends its log group name in a wildcard, or grants only stream actions, or uses `Resource: "*"`.
4. GitHub #13 shows CloudFormation Early Validation being denied `logs:DescribeLogGroups` by a role that grants `logs:*` on `log-group:/aws/codebuild/${Prefix}-*`. The action is not authorized against a named log group ARN.
5. Modules are included from `s3://${S3ModuleLocation}/${S3ModuleNamespace}/templates/v2/modules/...` with no `versionId`. A stack picks up the current module at its next update, even when the parent template's `versionId` is pinned.
6. The worst-case rendered size of the `cloudformation-svc-role.yml` inline policy is 9,470 characters, and the IAM inline policy limit is 10,240.

## Out of Scope

- Narrowing `logs:*` in any role (tracked in #17).
- The `events:ListTargetsByRule` and `events:ListTagsForResource` part of #13.
- The log group scope of `templates/v2/modules/pipeline-policies/codebuild-crud.yml` (tracked in #16).
- Changes to starter repositories or other application repositories (tracked in their own issues).
- Replacing the deprecated actions `logs:TagLogGroup`, `logs:UntagLogGroup`, and `logs:ListTagsLogGroup`.
- Removing `logs:DescribeLogGroups` from existing statements where it is ineffective.
- Any change to account-wide modules or `templates/v2/account/account-wide-infrastructure.yml`.

## Requirements

### 1. Log Group Statement for CodeBuild-Type Roles

**User Story:** As a developer whose pipeline runs CodeBuild, PostDeploy, or Promote projects, I want each project's service role to keep its log group permissions after the CloudWatch Logs change, so that builds keep working without action on my part beyond a pipeline redeploy.

#### Acceptance Criteria

1.1 THE `codebuild-service-role.yml` module SHALL contain a statement with Sid `AllowCodeBuildToManageItsLogGroup`, Effect `Allow`, Action `logs:*`, and Resource `Fn::Sub: "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Build"`.

1.2 THE `postdeploy-service-role.yml` module SHALL contain a statement with Sid `AllowPostDeployToManageItsLogGroup`, Effect `Allow`, Action `logs:*`, and Resource `Fn::Sub: "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-PostDeploy"`.

1.3 THE `promote-service-role.yml` module SHALL contain a statement with Sid `AllowPromoteToManageItsLogGroup`, Effect `Allow`, Action `logs:*`, and Resource `Fn::Sub: "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Promote"`.

1.4 EACH new statement in 1.1 to 1.3 SHALL be placed directly after the existing `Allow*ToManageItsLogs` statement of the same module.

1.5 EACH new Resource in 1.1 to 1.3 SHALL be a single log group ARN with no wildcard and no trailing `:*`. Its log group name SHALL equal the `LogGroupName` of the matching log group module (`codebuild-log-group.yml`, `postdeploy-log-group.yml`, `promote-log-group.yml`).

1.6 EACH new statement SHALL be preceded by a comment that says the role needs both ARN forms, states that log group actions require the log group ARN from April 26, 2027, and states that the log stream statement remains for the stream actions.

### 2. `DescribeLogGroups` on All Resources for Describe Roles

**User Story:** As an account administrator and as a developer, I want the roles that let CloudFormation manage log groups to hold `logs:DescribeLogGroups` in a form that does not depend on how CloudWatch Logs evaluates it, so that stack deployments and Early Validation keep working after the change.

#### Acceptance Criteria

2.1 EACH Describe role module SHALL contain exactly one statement with Sid `LogGroupsDescribeAll`, Effect `Allow`, Action `logs:DescribeLogGroups` and no other action, and Resource `"*"`.

2.2 IN `storage-mgmt-role.yml` and `cloudformation-svc-role.yml`, THE `LogGroupsDescribeAll` statement SHALL be placed directly after the existing `LogGroupsListAll` statement.

2.3 IN `pipeline-mgmt-role.yml`, THE `LogGroupsDescribeAll` statement SHALL be placed directly after the existing `ManageLogsByResourcePrefix` statement.

2.4 EACH `LogGroupsDescribeAll` statement SHALL be preceded by a comment that says `logs:DescribeLogGroups` has no resource type in the Service Authorization Reference, so `"*"` is required, and that the action is list-only.

2.5 THE `pipeline-mgmt-role.yml` module SHALL NOT gain any `events:` action as part of this spec.

### 3. Existing Statements and Scope Preserved

**User Story:** As a security reviewer, I want the change to add only the statements described here, so that access does not widen or narrow anywhere else.

#### Acceptance Criteria

3.1 THE existing statements `AllowCodeBuildToManageItsLogs`, `AllowPostDeployToManageItsLogs`, `AllowPromoteToManageItsLogs`, `ManageLogsByResourcePrefix`, both `LogGroupsListAll` statements, and both `LogGroupsLimitedCRUDThisDeploymentOnly` statements SHALL remain unchanged in Sid, Effect, Action, Resource, and Condition.

3.2 THE changed modules SHALL contain no other added, removed, or modified IAM statement, and no other change to role properties (name, path, trust policy, permissions boundary, managed policy ARNs, condition).

3.3 THE change SHALL NOT modify any file under `templates/v2/modules/account-wide/`, `templates/v2/modules/pipeline-policies/`, `templates/v2/modules/s3-access-logs/`, `templates/v2/modules/cache-data/`, or `templates/v2/account/account-wide-infrastructure.yml`.

3.4 THE changed modules SHALL follow `.kiro/steering/template-module-standards.md`: no logical ID, no `Resources:` block, and long-form intrinsic functions only. They SHALL use the `arn:aws:` form that each module already uses.

3.5 THE change SHALL NOT replace any IAM role. Each stack update SHALL modify the role's inline policy in place.

### 4. Inline Policy Size

**User Story:** As a maintainer, I want the changed roles to stay within the IAM inline policy limit, so that stack updates do not fail.

#### Acceptance Criteria

4.1 THE existing inline policy size test in `tests/test_pipeline_cfn_svc_role_secrets_unit.py` SHALL continue to pass for `cloudformation-svc-role.yml` with the new statement.

4.2 THE rendered inline policy of every changed role SHALL remain under 10,240 characters, using worst-case parameter lengths.

### 5. Template Versions

**User Story:** As a developer or administrator running the config script, I want the consuming templates to show a new version, so that I can see the change and choose to update.

#### Acceptance Criteria

5.1 THE consuming templates SHALL have their `# Version:` header PATCH component incremented by one, with the header date set to the date of the change:
- `template-pipeline.yml` v2.0.25
- `template-pipeline-github.yml` v2.0.7
- `template-pipeline-s3-source.yml` v2.0.2
- `template-pipeline-build-only.yml` v2.0.8
- `prefix-based-infrastructure.yml` v2.0.3
- `template-service-role-pipeline.yml` v0.0.20
- `template-service-role-storage.yml` v0.0.5

5.2 THE consuming templates SHALL contain no change other than the version header line, unless a header comment that lists the role's permissions must be updated to stay accurate.

5.3 THE version pins in `tests/test_pipeline_cfn_svc_role_secrets_unit.py` and `tests/test_consuming_templates_artifacts_params_unit.py` SHALL be updated to the versions in 5.1.

### 6. Regression Tests

**User Story:** As a maintainer, I want tests that fail when the old ARN patterns return, so that new or edited modules cannot reintroduce the problem.

#### Acceptance Criteria

6.1 THE test suite SHALL include `tests/test_cloudwatch_logs_arn_form_unit.py`, which parses every YAML file under `templates/v2/` using the existing `tests/cfn_test_utils.py` loader.

6.2 (Rule A) THE test SHALL fail WHEN a policy contains an `Allow` statement with a `logs:` action and a log stream ARN resource that names a literal log group (a resource matching `log-group:<name>:*` where `<name>` contains no wildcard, or containing `:log-stream:`), AND that statement grants an action other than the stream actions (including `logs:*`), AND no statement in the same policy document grants those actions on the matching log group ARN.

6.3 (Rule B) THE test SHALL fail WHEN an identity policy document lists the action `logs:DescribeLogGroups` by name AND no statement in the same policy document grants `logs:DescribeLogGroups` on `"*"`. An identity policy document is an inline policy of an `AWS::IAM::Role`, or the document of an `AWS::IAM::Policy` or `AWS::IAM::ManagedPolicy`. The managed policy module `templates/v2/modules/pipeline-policies/codebuild-crud.yml` SHALL be the only allowlisted exception. The allowlist SHALL be a named constant with a comment giving the reason.

6.4 THE test SHALL assert the exact Sid, Effect, Action, and Resource of each statement required by 1.1 to 1.3 and 2.1, and the placement required by 1.4, 2.2, and 2.3.

6.5 THE test SHALL assert that the statements listed in 3.1 are unchanged.

6.6 THE test SHALL include negative cases that run Rule A and Rule B against small in-memory policy documents, and confirm each rule rejects the old pattern and accepts the fixed pattern.

6.7 THE new tests SHALL be unit tests with no network access, SHALL each complete in under 1 second, and SHALL NOT use property-based testing.

6.8 WHEN the full test suite runs, including the cfn-lint template validation test, THE suite SHALL pass.

### 7. Template Documentation

**User Story:** As a reader of the template documentation, I want the documented role permissions and versions to match the templates.

#### Acceptance Criteria

7.1 THE files `template-pipeline-README.md`, `template-pipeline-github-README.md`, `template-pipeline-build-only-README.md`, and `template-pipeline-s3-source-README.md` in `docs/templates/v2/pipeline/` SHALL describe the CodeBuild, PostDeploy, and Promote role log permissions as covering both the log group and its log streams. They SHALL also show the CloudFormation service role's `logs:DescribeLogGroups` grant where its permissions are listed, and the versions in 5.1.

7.2 THE files `docs/templates/v2/account/prefix-based-infrastructure-README.md`, `docs/templates/v2/service-role/template-service-role-pipeline-README.md`, and `docs/templates/v2/service-role/template-service-role-storage-README.md` SHALL list the `LogGroupsDescribeAll` statement in the CloudWatch Logs permissions of the management roles, and show the versions in 5.1.

7.3 WHEN documentation files are edited, THE edits SHALL preserve all existing blockquotes and custom sections, as `.kiro/steering/documentation-end-user-cfn-templates.md` requires.

### 8. Developer Advisory

**User Story:** As a developer whose application was created from an Atlantis starter, I want one page that tells me what changed, what I must do, and how to fix my application template, so that my application keeps working after April 26, 2027.

#### Acceptance Criteria

8.1 THE advisory SHALL be published at `docs/end-user/cloudwatch-logs-log-group-arn-change.md`, and `docs/end-user/README.md` SHALL link to it under "Standards and Guides".

8.2 THE advisory SHALL explain the change: the two ARN forms, the four stream actions, that `Fn::GetAtt <LogGroup>.Arn` returns the log stream form while `Ref` returns the name, and the April 26, 2027 date with region-by-region rollout. It SHALL link to the AWS documentation used in this spec.

8.3 THE advisory SHALL state who acts on what:
- Pipeline stacks pick up the fix at their next redeploy, with no template version change required.
- Account administrators redeploy each prefix-based stack (or the deprecated pipeline and storage service-role stacks).
- Organizations that self-host modules sync the updated modules first.
- Developers update their own application templates.
- All of the above must happen before April 26, 2027.

8.4 THE advisory SHALL explain how to find affected statements in an application template: a log stream ARN (including `!GetAtt <LogGroup>.Arn`) used with any action other than the stream actions, and `logs:DescribeLogGroups` granted only on a log group ARN.

8.5 THE advisory SHALL give before-and-after YAML for the starter patterns. One example SHALL be the Lambda execution role pattern used by starters 00 and 01, and one SHALL be the CodeBuild role pattern used by starter 03. Both SHALL match the pattern on `main` in starter 02, and the advisory SHALL link to the starter issues listed in the Introduction.

8.6 THE advisory SHALL include read-only AWS CLI commands an administrator can run to list:
- pipeline CodeBuild, PostDeploy, and Promote roles whose inline policy lacks the new Sid from Requirement 1
- Describe roles whose inline policy lacks `LogGroupsDescribeAll`

8.7 THE advisory SHALL include a prompt that a developer can give the Atlantis MCP server to review an application template for this change.

8.8 THE advisory SHALL follow `.kiro/steering/markdown-format.md`.

### 9. Changelog

**User Story:** As a maintainer and as a user reading release notes, I want the change and the required update steps recorded under the unreleased version.

#### Acceptance Criteria

9.1 THE `CHANGELOG.md` SHALL contain, under `## v0.0.48 (unreleased)`, a `### Fixed` entry that does all of the following:
- links to this spec and states that it addresses [#12]
- states that it addresses the `logs:DescribeLogGroups` part of [#13]
- names the six changed modules and the seven consuming templates with their new versions

9.2 THE `CHANGELOG.md` SHALL contain, under `## v0.0.48 (unreleased)`, `### Update-Time Notes` that state:
- Redeploy every pipeline stack before April 26, 2027.
- Redeploy each prefix-based stack (or the deprecated pipeline and storage service-role stacks) before April 26, 2027.
- Self-hosted module buckets must be synced first.
- After the prefix-based update, CloudFormation Early Validation checks pipeline log groups and reports real name conflicts at change set creation.
- Developers update application templates following the advisory, which the entry links to.

9.3 THE entries SHALL follow `.kiro/steering/changelog.md`.

9.4 THE documentation and changelog updates SHALL be the final required task in `tasks.md`.

### 10. Release Verification

**User Story:** As a maintainer, I want to confirm the change works in a deployed pipeline, so that the release is known to be safe before developers are told to redeploy.

#### Acceptance Criteria

10.1 AFTER the modules are published, WHEN one TEST pipeline stack and its prefix-based stack are updated in a test account, THE change set for each SHALL show only in-place `Modify` actions on IAM roles (`Replacement: False`) and no other resource changes.

10.2 AFTER the update in 10.1, a pipeline build SHALL succeed and write its logs to its `/aws/codebuild/...-Build` log group.

10.3 AFTER the update in 10.1, `aws iam simulate-principal-policy` SHALL return `allowed` for:
- the CodeBuild role, `logs:CreateLogGroup` on the plain log group ARN
- the pipeline CloudFormation service role, `logs:DescribeLogGroups` on `*`
- the pipeline management role, `logs:DescribeLogGroups` on `*`

10.4 AFTER the update in 10.1, a `CREATE` change set for a pipeline stack using the pipeline management role SHALL NOT report `NAME_CONFLICT_VALIDATION` as `SKIPPED` for `CodeBuildLogGroup` because of `logs:DescribeLogGroups`.

10.5 THE release verification SHALL be run only by the maintainer, who chooses the account. It SHALL make no change other than the stack updates in 10.1 and a change set that is deleted after inspection.

## Open Items to Carry into Design

- The exact regular expressions for Rule A (6.2), including how the test pairs a log stream ARN with its log group ARN when both are `Fn::Sub` strings.
- How the test identifies "inline role policy" versus managed policy documents for Rule B (6.3) across modules and parent templates.
- The exact AWS CLI commands for 8.6, which must be read-only and must work without knowing every pipeline's name in advance.
- Whether any consuming template header comment lists role permissions and needs an update under 5.2.
