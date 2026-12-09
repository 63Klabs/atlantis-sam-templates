# Implementation Plan

Tasks — v0.0.48 CloudWatch Logs IAM Action Changes from AWS

## Overview

Implementation task list for [design.md](design.md), derived from [requirements.md](requirements.md) and the locked [PLAN.md](PLAN.md). Six modules each gain one IAM statement. Seven consuming templates take a PATCH version bump. One test file is added, two tests get new version pins, and the docs and CHANGELOG are updated.

Notes for the implementer:
- Use long-form intrinsic functions in modules (`Fn::Sub`, `Ref`). Match each module's existing YAML style (quoted or unquoted Sid, list indentation), as shown in design.md "Module Design".
- Do not change any existing statement, Sid, role property, header comment, or README blockquote beyond what a task states (R3.1, R3.2, R7.3).
- Every consuming template is past PATCH 0, so each one gets a PATCH increment with the implementation date (R5.1).
- Unit tests only. Add no property-based tests (`testing-guidelines.md`).
- Run tests with the repository `.venv` (`steering/python-virtual-environment.md`).
- Line numbers in design.md refer to commit `4a4edb4`. In `template-pipeline-github-README.md`, find sections by heading, because task 0.1 moved its lines.

## Tasks

### 0. Pre-work (done)

- [x] 0.1 `docs/templates/v2/pipeline/template-pipeline-github-README.md`: add the missing PostDeploy documentation, ported from `template-pipeline-README.md`. Covers Overview stages and features, the "Post Deploy Environment Information" parameter group, `PostDeploySvcRoleIncludeManagedPolicyArns`, the three PostDeploy resources in the list and as sections, the `ProjectPipeline` structure, conditions, an example, and troubleshooting. Doc-only, requested by the maintainer and done 2026-12-08. Full suite passed afterwards (1097 tests). _(design "PostDeploy documentation gap")_

### 1. Regression test (write first)

- [x] 1.1 Create `tests/test_cloudwatch_logs_arn_form_unit.py` with the design helpers: `iter_yaml_files`, `iter_identity_policy_documents`, `iter_statements` (including `Fn::If`/`!If` branches), `as_list`, `resource_strings` (with the `UNRESOLVED` sentinel), `normalize`, `STREAM_STAR`, `STREAM_NAMED`, and `STREAM_ACTIONS`. Use `tests.cfn_test_utils.load_template`. _(R6.1, design D1, D2)_
- [x] 1.2 Implement Rule A and `test_rule_a_all_templates`, parametrized by file. Fail on `NotAction` or `NotResource` in `logs:` statements, and fail on `UNRESOLVED` resources with `logs:` actions. Use `fnmatch` (case-insensitive) for action coverage. _(R6.2, design Test Design)_
- [x] 1.3 Implement Rule B, `test_rule_b_all_templates`, and `test_rule_b_allowlist_not_stale`. Match only the literal `logs:DescribeLogGroups`. The `RULE_B_ALLOWLIST` constant contains only `modules/pipeline-policies/codebuild-crud.yml`, with the reason text from the design. _(R6.3, design D2, D3)_
- [x] 1.4 Add the negative and positive in-memory cases: `test_rule_a_rejects_old_pattern`, `test_rule_a_accepts_fixed_pattern`, `test_rule_b_rejects_old_pattern`, and `test_rule_b_accepts_fixed_pattern`, with the cases listed in the design table. _(R6.6)_
- [x] 1.5 Add `test_existing_statements_unchanged`, using snapshot constants copied from the current files:
  - `AllowCodeBuildToManageItsLogs`, `AllowPostDeployToManageItsLogs`, `AllowPromoteToManageItsLogs`
  - `ManageLogsByResourcePrefix`
  - both `LogGroupsListAll` statements
  - both `LogGroupsLimitedCRUDThisDeploymentOnly` statements

  Also add `test_pipeline_mgmt_role_no_new_events_actions` (the current seven actions of `ManageEventRulesByResourcePrefix`) and `test_unchanged_modules_have_no_new_logs_statements` (`account-wide/` and `pipeline-policies/` `logs:` Sids equal the PLAN.md Section 3 inventory). _(R2.5, R3.1, R3.3, R6.5)_
- [x] 1.6 Run the new file against the unmodified modules and confirm the expected findings:
  - Rule A reports exactly the three `Allow*ToManageItsLogs` statements.
  - Rule B reports exactly `storage-mgmt-role.yml` and `cloudformation-svc-role.yml`.
  - The other tests from 1.4 and 1.5 pass.

  Record the output in the task notes. _(design "Order of work")_

### 2. CodeBuild-type service roles

- [x] 2.1 `templates/v2/modules/pipeline/codebuild-service-role.yml`: directly after `AllowCodeBuildToManageItsLogs`, add the comment block and the `AllowCodeBuildToManageItsLogGroup` statement from the design. It grants `logs:*` on `arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Build`. _(R1.1, R1.4, R1.5, R1.6)_
- [x] 2.2 `templates/v2/modules/pipeline/postdeploy-service-role.yml`: the same, with Sid `AllowPostDeployToManageItsLogGroup` and suffix `-PostDeploy`, after `AllowPostDeployToManageItsLogs`. _(R1.2, R1.4, R1.5, R1.6)_
- [x] 2.3 `templates/v2/modules/pipeline/promote-service-role.yml`: the same, with Sid `AllowPromoteToManageItsLogGroup` and suffix `-Promote`, after `AllowPromoteToManageItsLogs`. _(R1.3, R1.4, R1.5, R1.6)_
- [x] 2.4 Add `test_codebuild_type_log_group_statement`, parametrized over the three modules. It checks Sid, Effect, `Action == ["logs:*"]`, exact `Fn::Sub` resource, placement (index of the existing statement plus one), that the log group name equals the `LogGroupName` in `codebuild-log-group.yml`, `postdeploy-log-group.yml`, or `promote-log-group.yml`, and that the comment is directly above the Sid in the raw file. _(R6.4, R1.5, R1.6)_

### 3. `DescribeLogGroups` statements

- [x] 3.1 `templates/v2/modules/management-roles/storage-mgmt-role.yml`: directly after `LogGroupsListAll`, add the comment block and `LogGroupsDescribeAll` (`logs:DescribeLogGroups` only, `Resource: "*"`) in this module's style. _(R2.1, R2.2, R2.4)_
- [x] 3.2 `templates/v2/modules/pipeline/cloudformation-svc-role.yml`: directly after `LogGroupsListAll`, add the comment block and `LogGroupsDescribeAll` in this module's style. _(R2.1, R2.2, R2.4)_
- [x] 3.3 `templates/v2/modules/management-roles/pipeline-mgmt-role.yml`: directly after `ManageLogsByResourcePrefix`, add the comment block (including the Early Validation and #13 sentence) and `LogGroupsDescribeAll`. Add no `events:` action. _(R2.1, R2.3, R2.4, R2.5)_
- [x] 3.4 Add `test_describe_all_statement`, parametrized over the three modules. It checks exact Sid, Effect, `Action == ["logs:DescribeLogGroups"]`, `Resource == "*"`, exactly one `LogGroupsDescribeAll` per module, placement, and the comment. _(R6.4)_

### 4. Size checks

- [x] 4.1 Add `test_inline_policy_size` for the CodeBuild, PostDeploy, Promote, storage management, and pipeline management roles. Use the existing `render` approach from `tests/test_pipeline_cfn_svc_role_secrets_unit.py` with worst-case `Prefix` (8), `ProjectId` (26), `StageId` (8), and `PrefixUpper` (8), and require each rendered policy to be under 10,240 characters. Reuse or import the existing `render` helper rather than copying it if it can be imported cleanly. _(R4.2, design "Size")_
- [x] 4.2 Confirm the existing `TestInlinePolicySize` in `tests/test_pipeline_cfn_svc_role_secrets_unit.py` still passes for `cloudformation-svc-role.yml`, and note the new rendered size (expected about 9,570). _(R4.1)_

### 5. Version management

- [x] 5.1 Change only the `# Version:` line to the new version and the implementation date in:
  - `templates/v2/pipeline/template-pipeline.yml` v2.0.24 → v2.0.25
  - `templates/v2/pipeline/template-pipeline-github.yml` v2.0.6 → v2.0.7
  - `templates/v2/pipeline/template-pipeline-s3-source.yml` v2.0.1 → v2.0.2
  - `templates/v2/pipeline/template-pipeline-build-only.yml` v2.0.7 → v2.0.8
  - `templates/v2/account/prefix-based-infrastructure.yml` v2.0.2 → v2.0.3
  - `templates/v2/service-role/template-service-role-pipeline.yml` v0.0.19 → v0.0.20
  - `templates/v2/service-role/template-service-role-storage.yml` v0.0.4 → v0.0.5

  _(R5.1, R5.2, design D5)_
- [x] 5.2 Update the version pins in `tests/test_pipeline_cfn_svc_role_secrets_unit.py` (`test_template_version_header`, four pipeline templates) and `tests/test_consuming_templates_artifacts_params_unit.py` (`EXPECTED_VERSIONS`, three templates). _(R5.3)_
- [x] 5.3 Add `test_consuming_template_versions` to the new test file, asserting the seven `# Version: vX.Y.Z/` prefixes. _(R5.1)_

### 6. Validation

- [x] 6.1 Run the new test file: all tests pass, and Rules A and B report no findings. _(R6.2, R6.3)_
- [x] 6.2 Run the full suite in `.venv` (`pytest tests/`), including the cfn-lint template validation, and confirm it passes with no new cfn-lint warnings. Confirm each new test runs in under 1 second, and that the suite still completes in about the same time as before (about 45 seconds today). _(R6.7, R6.8)_
- [x] 6.3 Review `git diff templates/` and confirm:
  - The only changes are the six statements with their comments and the seven version lines.
  - No other statement or role property changed.
  - No file under `account-wide/`, `pipeline-policies/`, `s3-access-logs/`, or `cache-data/` and no `account-wide-infrastructure.yml` changed.

  _(R3.2, R3.3)_

### 7. Documentation and changelog (final required task)

- [x] 7.1 Update the pipeline template READMEs (R7.1, design "Template READMEs"):
  - `docs/templates/v2/pipeline/template-pipeline-README.md`: version, the **Logs** bullets of `CodeBuildServiceRole`, `PostDeployServiceRole`, and `PromoteServiceRole`, and the `CloudFormationSvcRole` **CloudWatch** bullet.
  - `template-pipeline-github-README.md`: the same edits, including the `PostDeployServiceRole` bullet added in 0.1.
  - `template-pipeline-build-only-README.md`: version and the CodeBuild and Promote bullets.
  - `template-pipeline-s3-source-README.md`: version, the version in the "Released template" blockquote, and one sentence each in the CodeBuild, PostDeploy, Promote, and CloudFormation role sections.
  - `docs/templates/v2/pipeline/README.md`: versions and Last Updated dates for the four templates.
- [x] 7.2 Update the management role docs (R7.2):
  - `docs/templates/v2/account/prefix-based-infrastructure-README.md`: version, and one sentence each under `PrefixBasedCloudFormationPipelineMgmtServiceRole` and `PrefixBasedCloudFormationStorageMgmtServiceRole`.
  - `docs/templates/v2/service-role/template-service-role-pipeline-README.md`: version, and `LogGroupsDescribeAll` in item 4 **CloudWatch Logs**.
  - `docs/templates/v2/service-role/template-service-role-storage-README.md`: version, and `LogGroupsDescribeAll` in item 5 **CloudWatch Logs**.
- [x] 7.3 Create `docs/end-user/cloudwatch-logs-log-group-arn-change.md` with the nine sections in the design outline (R8.2 to R8.8):
  - what is changing
  - who acts on what
  - finding affected statements
  - the Lambda execution role fix for starters 00 and 01
  - the CodeBuild role fix for starter 03
  - `DescribeLogGroups` guidance
  - the inventory commands, with the stack to redeploy for each role-name suffix and the IAM permissions the commands need
  - the MCP prompt
  - related links (#12, starter issues 00#9, 01#7, 02#15, 03#4, starter 02 as the reference)

  Follow `markdown-format.md`, with no hard-wrapped prose.
- [x] 7.4 Link the advisory from `docs/end-user/README.md` under "Standards and Guides", using the link text in the design. _(R8.1)_
- [x] 7.5 `CHANGELOG.md`, under `## v0.0.48 (unreleased)` (R9.1 to R9.3):
  - Add the `### Fixed` entry from the design, with the spec link, `addresses [#12]`, the `logs:DescribeLogGroups` part of [#13], the module lines, the template version lines, and the documentation lines (including the github README PostDeploy fix).
  - Add `### Update-Time Notes` with the five notes from R9.2, linking the advisory.
  - If either heading already exists under v0.0.48, append to it instead of adding a second one.
- [x] 7.6 Verify that every changed doc keeps its existing blockquotes and custom sections, and that every link added in 7.1 to 7.5 resolves (relative paths and anchors). _(R7.3, R9.4)_

### 8. Release verification (maintainer, after publish)

- [x] 8.1 After the modules and templates are published, the maintainer picks a test account and updates one TEST pipeline stack and its prefix-based stack. Before executing, confirm that each change set shows only in-place `Modify` on IAM roles (`Replacement: False`) and nothing else. _(R10.1, R10.5)_
- [x] 8.2 Run a pipeline build and confirm it writes logs to `/aws/codebuild/<Prefix>-<ProjectId>-<StageId>-Build`. _(R10.2)_
- [x] 8.3 Run `aws iam simulate-principal-policy` and confirm `allowed` for:
  - the CodeBuild role, `logs:CreateLogGroup` on the plain log group ARN
  - the pipeline CloudFormation service role, `logs:DescribeLogGroups` on `*`
  - the pipeline management role, `logs:DescribeLogGroups` on `*`

  _(R10.3)_
- [x] 8.4 Create a `CREATE` change set for a pipeline stack with the pipeline management role. Confirm `CodeBuildLogGroup` no longer reports `NAME_CONFLICT_VALIDATION` `SKIPPED` because of `logs:DescribeLogGroups`, then delete the change set. _(R10.4, R10.5)_
- [x] 8.5 Run both inventory commands from the advisory in the test account. Confirm the updated roles are not listed and that any not-yet-updated roles are. Fix the advisory if a command does not work as written. _(R8.6, design D4)_
