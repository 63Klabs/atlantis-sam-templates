# Implementation Plan

Tasks — v0.0.48 Pipeline and Storage Management Roles: EventBridge Rule Read Access

## Overview

Implementation task list for [design.md](design.md), derived from [requirements.md](requirements.md) and the locked [PLAN.md](PLAN.md). Two modules gain two actions and a four-line comment on one existing statement. Three templates change only their `# Version:` line. One test file is added and two existing test files are edited. Three READMEs and the changelog are updated. Read the Notes below before starting.

## Notes

- Use long-form intrinsic functions in the modules. Match each module's existing YAML style (six spaces before `- Sid:`, eight before action items, unquoted Sid), as shown in design.md "Module Design".
- Do not change any existing statement, action, Sid, resource, role property, parameter, condition, or output beyond what a task states (R2.1 to R2.3, R3.2).
- Do not add `LogGroupsListAll` or change any `logs:` statement (Out of Scope).
- No comment, doc, or changelog text may say that rule deletes failed (R1.4, R5.5, R6.4).
- Unit tests only. Add no property-based tests (`.kiro/steering/testing-guidelines.md`).
- Run tests with the repository `.venv` (`.kiro/steering/python-virtual-environment.md`).
- Line numbers in design.md refer to commit `0aff18c`. Match on text, not line number.
- Use the implementation date (`YYYY-MM-DD`) wherever a task says `<date>`, and use the same date in every file.

## Tasks

### 1. Tests (write first)

- [x] 1.1 Create `tests/test_mgmt_role_events_rule_read_unit.py` with the module docstring (this spec, Requirements 1 to 4), the `sys.path` setup, `from tests.cfn_test_utils import load_template`, and the constants from design.md "Test Design" (`TEMPLATES_DIR`, `MODULES`, `EVENTS_SID`, `EXPECTED_EVENTS_ACTIONS`, `EXPECTED_RULE_RESOURCE`, `REQUIRED_COMMENT_PHRASES`, `FORBIDDEN_COMMENT_WORDS`, `CONSUMING_TEMPLATE_VERSIONS`). _(R4.1)_
- [x] 1.2 Add the local helpers `_statements`, `_flatten` (expands `Fn::If` branches and skips `{"Ref": "AWS::NoValue"}`), `_actions`, and `_comment_above`. Do not import helpers from `tests/test_cloudwatch_logs_arn_form_unit.py`. _(R4.1, design D1, D2)_
- [x] 1.3 Add `test_events_statement_exact` and `test_no_other_events_grant`, parametrized over `MODULES`, with the assertions in the design table. _(R1.1, R1.2, R2.2, R4.2, R4.3)_
- [x] 1.4 Add `test_events_statement_comment` (parametrized over `MODULES`) and `test_consuming_template_versions` (parametrized over `CONSUMING_TEMPLATE_VERSIONS`). _(R1.3, R1.4, R3.1, R4.4, R4.5)_
- [x] 1.5 Run the new file against the unchanged code and confirm the expected results: `test_events_statement_exact`, `test_events_statement_comment`, and `test_consuming_template_versions` fail for every parameter, and `test_no_other_events_grant` passes for both modules. Record the result in `task-notes.md`. _(design "Task Ordering" step 1)_

### 2. Management role modules

- [x] 2.1 `templates/v2/modules/management-roles/pipeline-mgmt-role.yml`: between the blank line after `Statement:` and `- Sid: ManageEventRulesByResourcePrefix`, add the four comment lines from design.md "Module Design". After `- events:UntagResource`, add `- events:ListTargetsByRule` and then `- events:ListTagsForResource`. Change nothing else. _(R1.1 to R1.4, R2.1, R2.3, R2.4)_
- [x] 2.2 `templates/v2/modules/management-roles/storage-mgmt-role.yml`: the same change to its `ManageEventRulesByResourcePrefix`, with the same comment text. _(R1.1 to R1.4, R2.1, R2.3, R2.4)_
- [x] 2.3 Confirm with `git diff --stat templates/v2/modules/` that each module shows exactly 6 insertions and 0 deletions, and that no other module changed. _(R2.1, R2.3)_

### 3. Consuming template versions

- [x] 3.1 Change only the `# Version:` line, using `<date>`:
  - `templates/v2/account/prefix-based-infrastructure.yml`: `v2.0.3` to `v2.0.4`
  - `templates/v2/service-role/template-service-role-pipeline.yml`: `v0.0.20` to `v0.0.21`
  - `templates/v2/service-role/template-service-role-storage.yml`: `v0.0.5` to `v0.0.6`
  _(R3.1, R3.2)_
- [x] 3.2 Run the new test file. Every test passes. _(R4.2 to R4.5)_

### 4. Existing test updates

- [x] 4.1 `tests/test_cloudwatch_logs_arn_form_unit.py`:
  - remove the `# The current actions of ManageEventRulesByResourcePrefix ...` comment and the `SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS` constant
  - remove `test_pipeline_mgmt_role_no_new_events_actions`, keeping the file's two-blank-line spacing between functions
  - remove `R2.5` from the section comment `# Existing statements stay unchanged (task 1.5, R2.5, R3.1, R3.3, R6.5).`
  - in `CONSUMING_TEMPLATE_VERSIONS`, change the `prefix-based-infrastructure`, `template-service-role-pipeline`, and `template-service-role-storage` entries to `v2.0.4`, `v0.0.21`, and `v0.0.6`, and leave the four pipeline template entries unchanged
  _(R3.3, R4.6, design D6)_
- [x] 4.2 `tests/test_consuming_templates_artifacts_params_unit.py`: in `EXPECTED_VERSIONS`, change the three values to `v2.0.4`, `v0.0.21`, and `v0.0.6`. _(R3.3)_
- [x] 4.3 Confirm with `git diff tests/test_cloudwatch_logs_arn_form_unit.py tests/test_consuming_templates_artifacts_params_unit.py` that only the hunks in 4.1 and 4.2 appear, and that no other test was removed or weakened. _(R4.6)_

### 5. Validation

- [x] 5.1 Run the full suite in `.venv` (`pytest tests/`), including `tests/test_cfn_templates.py` (cfn-lint), `tests/test_cloudwatch_logs_arn_form_unit.py` (including `test_inline_policy_size` for both management roles), and the other management role tests. Confirm the suite passes with no new cfn-lint warnings, each new test runs in under 1 second, and the total run time stays close to the previous run. Record the counts and time in `task-notes.md`. _(R2.6, R4.7, R4.8)_
- [x] 5.2 Review `git diff templates/ tests/` and confirm:
  - each module diff adds only the four comment lines and two action lines
  - each consuming template diff changes only the `# Version:` line
  - no other file under `templates/` changed
  _(R2.1, R2.3, R2.5, R3.2)_

### 6. Documentation and changelog (final required task)

- [x] 6.1 Update documentation for the modified templates, following design.md "Documentation Design". Read each file in full first and keep every blockquote and custom section:
  - `docs/templates/v2/service-role/template-service-role-pipeline-README.md`: `**Version:** v0.0.21` and `**Last Updated:** <date>`, and the EventBridge Rules permission entry with the nine actions and the read-only note
  - `docs/templates/v2/service-role/template-service-role-storage-README.md`: `**Version:** v0.0.6` and `**Last Updated:** <date>`, and the same EventBridge Rules entry change, keeping the `Use case` line last
  - `docs/templates/v2/account/prefix-based-infrastructure-README.md`: `**Version:** v2.0.4/<date>`, and the one-sentence addition to the `PrefixBasedCloudFormationPipelineMgmtServiceRole` and `PrefixBasedCloudFormationStorageMgmtServiceRole` descriptions, as plain paragraph text
  - verify that the documented actions match the modules and that no category README needs a change (no template was added or removed)
  _(R5.1 to R5.5, design D4)_
- [x] 6.2 `CHANGELOG.md`, under `## v0.0.48 (unreleased)`, using the text in design.md "Changelog Design":
  - append the **Management Roles: EventBridge Rule Read Access** entry as the last item of `### Fixed`, before `### Breaking Changes`
  - append the **EventBridge rule read access for management roles** item as the last item of `### Update-Time Notes`, before `## v0.0.47`
  Do not modify existing changelog text. _(R6.1 to R6.4)_
- [x] 6.3 Confirm with `git diff CHANGELOG.md docs/` that the changelog diff has additions only, and that every relative link added in 6.1 and 6.2 resolves. _(R5.4, R6.3)_

### 7. Release verification (maintainer, after publish)

- [x] 7.1 After publishing the modules and templates to a test bucket, create a change set for the test account's prefix-based stack. Confirm only `PrefixBasedCloudFormationPipelineMgmtServiceRole` and `PrefixBasedCloudFormationStorageMgmtServiceRole` appear, each `Modify` with `Replacement: False`, then execute it. _(R2.5, R7.1, design step 1)_
- [x] 7.2 Run `simulate-principal-policy` for both roles and both read actions. Expect `allowed` on `rule/<prefix>-x` and `implicitDeny` on `rule/zzz-x`. _(R7.2, design step 2)_
- [x] 7.3 Create a `CREATE` change set for a test pipeline stack with `--role-arn` set to the pipeline management role, and read the results with `describe-events --change-set-name`. Confirm no `AWS::Events::Rule` row is `SKIPPED` because of `events:ListTargetsByRule` or `events:ListTagsForResource`. _(R7.3, design step 3)_
- [x] 7.4 Delete the change set from 7.3 and the empty `REVIEW_IN_PROGRESS` stack it left behind, after confirming the stack has no resources. _(R7.4, design step 4)_
- [x] 7.5 Optional: search CloudTrail for `ListTargetsByRule` with `errorCode` `AccessDenied` from either management role. If denied deletes are confirmed, add one sentence to the changelog entry from 6.2. _(R6.4, R7.5, design step 5)_
- [x] 7.6 Record all results in `task-notes.md`. The release does not proceed until 7.1 to 7.4 pass. _(R7.1 to R7.4)_

## Task Dependency Graph

Tasks in the same wave can run in parallel. Tasks that edit the same file are in separate waves.

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["1.4"] },
    { "id": 4, "tasks": ["1.5"] },
    { "id": 5, "tasks": ["2.1", "2.2"] },
    { "id": 6, "tasks": ["2.3", "3.1"] },
    { "id": 7, "tasks": ["3.2", "4.1", "4.2"] },
    { "id": 8, "tasks": ["4.3"] },
    { "id": 9, "tasks": ["5.1", "5.2"] },
    { "id": 10, "tasks": ["6.1", "6.2"] },
    { "id": 11, "tasks": ["6.3"] },
    { "id": 12, "tasks": ["7.1"] },
    { "id": 13, "tasks": ["7.2", "7.3"] },
    { "id": 14, "tasks": ["7.4", "7.5"] },
    { "id": 15, "tasks": ["7.6"] }
  ]
}
```
