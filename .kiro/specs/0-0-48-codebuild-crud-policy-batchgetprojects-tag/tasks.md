# Implementation Plan

Tasks — v0.0.48 CodeBuild CRUD policy: allow `BatchGetProjects` by project name

## Overview

Implementation task list for [design.md](design.md), derived from [requirements.md](requirements.md) and the locked [PLAN.md](PLAN.md). One module gains one IAM statement and a header note. Nine lines of the account template change: the header date, the `OrgPrefix` description example, five export names, and two policy name output values. One test file is added, one existing test file is updated, and the two account READMEs and the changelog are updated.

Notes for the implementer:

- Use long-form intrinsic functions in the module (`Fn::Sub`, `Ref`). Match the module's existing YAML style (six spaces before `- Sid:`, unquoted Sid, double-quoted `Fn::Sub`), as shown in design.md "Module Design".
- Do not change any existing statement, Sid, policy property, parameter, condition, or resource beyond what a task states (R2.1 to R2.4, R3.5).
- The account template stays at `v2.1.0` (development mode, PATCH 0). Change only the header date (R4.1).
- Unit tests only. Add no property-based tests (`.kiro/steering/testing-guidelines.md`).
- Run tests with the repository `.venv` (`.kiro/steering/python-virtual-environment.md`).
- Line numbers in design.md refer to commit `0aff18c`. Match on text, not line number.
- Do not fix any finding listed in GitHub #18. If one blocks a task, record it in `task-notes.md` and stop.

## Tasks

### 1. Tests (write first)

- [x] 1.1 Create `tests/test_codebuild_crud_batchgetprojects_unit.py` with the module docstring, shared data (`MODULE`, `COGNITO_MODULE`, `PARENT`, `NEW_SID`, `EXPECTED_SUB`, `EXPECTED_RENDERED`, `POLICY_EXPORTS`), and helpers (`statements`, `render_sub`, `statement_block`, `sub_value`) from design.md "Test Design". Load files with `tests.cfn_test_utils.load_template`. `render_sub` fails on any placeholder other than `${AWS::Region}`, `${AWS::AccountId}`, or `${!...}`. _(R5.1, design D1)_
- [x] 1.2 Add `PRESERVED_SNAPSHOTS` as parsed dict literals copied from the current `codebuild-crud.yml` for `CodeBuildCreateWithTagMatch`, `CodeBuildManageWithTagMatch`, `CodeBuildTagOperations`, `LogGroupCRUDForCodeBuild`, and `DenyCodeBuildTagTampering`. Add `test_preserved_statements_unchanged` (parametrized), `test_manage_statement_keeps_batchgetprojects`, and `test_policy_properties_unchanged`. _(R2.1 to R2.3, R5.5, design D2)_
- [x] 1.3 Add the module tests for the new statement from the design table: `test_new_statement_exists_once`, `test_new_statement_effect_action_no_condition`, `test_new_statement_resource_exact`, `test_new_statement_resource_renders`, `test_new_statement_position`, `test_only_one_statement_added`, `test_no_unconditioned_wide_batchgetprojects`, `test_new_statement_has_no_logs_text`, `test_header_states_tag_dependency`, and `test_new_statement_comment_warns_against_wildcard`. _(R1.1 to R1.5, R1.7, R1.8, R2.4, R5.2 to R5.4, R5.7)_
- [x] 1.4 Add `test_module_is_resource_body_only` and `test_module_has_no_shorthand_tags`. _(R1.6, R5.6)_
- [x] 1.5 Add the account template tests: `test_template_has_no_projectpipeline_text`, `test_policy_export_names` (parametrized over `POLICY_EXPORTS`, also checking each `Value` is a `Ref` to the expected logical ID), `test_name_outputs_equal_module_policy_names` (CodeBuild and Cognito, no `Export`), `test_orgprefix_description_names_real_policy`, and `test_module_policy_names_unchanged`. _(R3.1 to R3.4, R3.6, R3.7, R5.9)_
- [x] 1.6 Run the new file against the unchanged code and confirm the expected results: the snapshot, property, body-only, shorthand, and module policy name tests pass; the new-statement tests, the header test, and the account template tests (except `test_module_policy_names_unchanged`) fail. `test_no_unconditioned_wide_batchgetprojects` passes on the current code. Record the output in `task-notes.md`.

### 2. CodeBuild CRUD module

- [x] 2.1 `templates/v2/modules/pipeline-policies/codebuild-crud.yml`: replace the leading comment block with the header from design.md "Header comment". Keep `Type`, `ManagedPolicyName`, `Description`, and `Path` unchanged. _(R1.7, R2.3)_
- [x] 2.2 In the same file, directly after `CodeBuildCreateWithTagMatch` and before the `CodeBuild Project - Update, Delete, Read` banner, add the comment banner and the `CodeBuildReadOwnDeploymentByName` statement from design.md "New statement". `Action` is only `codebuild:BatchGetProjects`, there is no `Condition`, and `Resource` is the single `Fn::Sub` string with `${!aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*`. Do not edit `CodeBuildManageWithTagMatch`. _(R1.1 to R1.6, R1.8, R2.1, R2.2)_
- [x] 2.3 Run the module tests in the new file. All section 1 tests pass. _(R5.2 to R5.7)_

### 3. Account template

- [x] 3.1 `templates/v2/account/account-wide-infrastructure.yml`: make the nine changes in design.md "Account Template Design" and no others:
  - `# Version: v2.1.0/<implementation date>` (version unchanged)
  - `OrgPrefix` description example `'ACME-ManagedPolicyForPipeline-CodeBuildCrud'`
  - `Export.Name` of `CodeBuildCrudPolicyArn`, `CognitoCrudPolicyArn`, `SecretsReadDeploymentPolicyArn`, `SecretsReadApplicationPolicyArn`, and `SecretsReadPrefixPolicyArn` to `${OrgPrefix}-ManagedPolicyForPipeline-<Policy>-Arn`
  - `Value` of `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` to `${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud` and `${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud`
  _(R3.1 to R3.5, R3.7, R4.1, R4.2)_
- [x] 3.2 Confirm with `grep -n "ProjectPipeline-" templates/v2/account/account-wide-infrastructure.yml` that no match remains, and with `git diff --stat templates/` that only the module and the account template changed. _(R3.5, R3.7)_

### 4. Existing test updates

- [x] 4.1 `tests/test_secrets_read_managed_policy_unit.py`: replace the comment above `EXISTING_OUTPUTS`; change the `CodeBuildCrudPolicyArn` and `CognitoCrudPolicyArn` entries to the `-ManagedPolicyForPipeline-` export names (the two `*PolicyName` entries stay `None`); change the expected export in `TestTemplateOutputs.test_arn_output`; rename `test_existing_export_names_unchanged` to `test_existing_export_names` with the docstring from the design. _(R5.8, design D5)_

### 5. Validation

- [x] 5.1 Run the new test file: every test passes. _(R5.1 to R5.7, R5.9)_
- [x] 5.2 Run the full suite in `.venv` (`pytest tests/`), including `tests/test_cfn_templates.py` (cfn-lint), `tests/test_cloudwatch_logs_arn_form_unit.py`, and `tests/test_secrets_read_managed_policy_unit.py`. Confirm it passes and completes in under 30 seconds. Record the result and duration in `task-notes.md`. _(R5.10)_
- [x] 5.3 Review `git diff templates/ tests/` and confirm: the module diff adds only the header lines, one banner, and one statement; the account template diff is the nine lines; no other template or module changed. _(R2.4, R3.5)_

### 6. Documentation and changelog (final required task)

- [x] 6.1 `docs/templates/v2/account/account-wide-infrastructure-README.md`, items 1 to 9 in design.md "Documentation Design":
  - header date
  - `OrgPrefix` description
  - `CloudFormationCodeBuildPolicy`: Key Configuration, the read-by-name paragraph, and the `Important` blockquote on the tag, naming, and overlap
  - `CloudFormationCognitoPolicy`: Key Configuration
  - `CodeBuildCrudPolicyArn` and `CognitoCrudPolicyArn`: export names, example ARNs, and the `RolePath` note
  - `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName`: example values and the `Export` row
  - the three `SecretsRead*PolicyArn` export names
  - replace the `*PolicyName` note (design D7)
  - the `list-exports` example
  Read the whole file first and keep every other blockquote. _(R6.1 to R6.7, R6.9, R6.11)_
- [x] 6.2 In the same file, add `## Migration from v0.0.47 names` directly after the Outputs section, with the table and the `Important` blockquote from design.md item 10. _(R6.9, design D4)_
- [x] 6.3 `docs/templates/v2/account/README.md`: add the CodeBuild and Cognito policy table and export sentence under `### Centralized Pipeline Policies`, and change the Secrets export pattern to `${OrgPrefix}-ManagedPolicyForPipeline-SecretsRead<Level>-Arn`. _(R6.5, R6.8)_
- [x] 6.4 Run `grep -n "ProjectPipeline-" docs/templates/v2/account/*.md` and confirm the only matches are in the migration section and the replaced note. Confirm the anchor `#migration-from-v0047-names` resolves and that all prose is one line per paragraph. _(R6.10, R6.11)_
- [x] 6.5 `CHANGELOG.md`, under `## v0.0.48 (unreleased)`, using the text in design.md "Changelog Design":
  - append the entry to `### Fixed` (addresses #14 and #15, mentions #18, symptom only, no validation phase named)
  - add `### Breaking Changes` between `### Fixed` and `### Update-Time Notes`, with the Migration Guide link
  - append the entry to `### Update-Time Notes`
  Do not modify existing changelog text. _(R7.1 to R7.6, design D6)_

### 7. Release verification (maintainer, after publish)

- [x] 7.1 Before updating the account-wide stack in the test account, run the `list-imports` loop for the five old export names. Each reports no importer. Record the output in `task-notes.md`. _(R8.5, design step 1)_
- [~] 7.2 Optional: with the old policy in place, reproduce the failure with a test stack that adds `<deployment id>-Test`, and record whether change set creation or execution fails. Delete the change set and any partly created stack. _(R8.3, design step 2)_
- [~] 7.3 Update the account-wide stack through a change set. Confirm `Modify` on `CloudFormationCodeBuildPolicy` with `Replacement: False` and output changes only, then execute. _(R8.1, design step 3)_
- [~] 7.4 Read the deployed policy version and confirm the `CodeBuildReadOwnDeploymentByName` `Resource` is `arn:aws:codebuild:<region>:<account>:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*`. _(R8.1, design step 4)_
- [~] 7.5 Confirm `list-exports` shows the five `ManagedPolicyForPipeline-` names and no `ProjectPipeline-` policy exports, and that each `*PolicyName` output value is found by `aws iam get-policy` under `RolePath`. _(R8.5, design step 5)_
- [~] 7.6 Create and execute a change set that adds `<deployment id>-Test` with the tagged pipeline CloudFormation service role. Confirm it succeeds with no `AccessDenied` for `codebuild:BatchGetProjects`. _(R8.2, design step 6)_
- [~] 7.7 Run the `simulate-principal-policy` checks: `allowed` for the role's own project name, `implicitDeny` for another deployment's name and for an untagged role. If the simulator result is inconclusive, repeat 7.6 with another deployment's project name and expect `AccessDenied`. _(R8.4, design step 7)_
- [~] 7.8 Delete the test stack and any remaining change sets. Record all results in `task-notes.md`. The release does not proceed until 7.1 and 7.4 to 7.7 pass. _(R8.6, R8.7, design step 8)_
