# Requirements Document

**Spec:** v0.0.48 Pipeline and Storage Management Roles: EventBridge Rule Read Access

## Introduction

The prefix Pipeline Management service role (`<PREFIX>-CloudFormation-Service-Role-Pipeline-Management`) and the prefix Storage Management service role grant write access to EventBridge rules named `${Prefix}-*`, but neither grants `events:ListTargetsByRule` or `events:ListTagsForResource`. CloudFormation Early Validation needs `events:ListTargetsByRule` to check whether a rule already exists. Without it, the name conflict check for every `AWS::Events::Rule` in a pipeline stack is reported as `SKIPPED`, and a real conflict fails during stack creation, with a rollback, instead of at change set creation. The `AWS::Events::Rule` resource handler also lists both actions for its read handler, and `events:ListTargetsByRule` for its delete handler.

This spec adds the two read actions to the existing `ManageEventRulesByResourcePrefix` statement in both management role modules, on the same `rule/${Prefix}-*` resource. It bumps the three consuming templates, adds a unit test, and updates the documentation and changelog. No parameter, resource, output, or export changes. Admins apply the change by syncing the modules and updating the prefix-based stack (or the deprecated service-role stacks). Pipeline and storage stacks need no update.

- **GitHub Issue**: [#13](https://github.com/63Klabs/atlantis-sam-templates/issues/13), the `events:` part. The `logs:DescribeLogGroups` part is covered by spec [0-0-48-cloudwatch-logs-iam-action-changes-from-aws](../0-0-48-cloudwatch-logs-iam-action-changes-from-aws/) (GitHub #12).
- **Type**: fix
- **Plan**: [PLAN.md](PLAN.md) (locked 2026-12-09, Decisions 1 to 4)

## Glossary

- **Management role modules**: `templates/v2/modules/management-roles/pipeline-mgmt-role.yml` and `templates/v2/modules/management-roles/storage-mgmt-role.yml`.
- **Events statement**: the statement with Sid `ManageEventRulesByResourcePrefix` in a management role module.
- **Existing actions**: the seven actions the Events statement grants today, in this order: `events:PutTargets`, `events:RemoveTargets`, `events:PutRule`, `events:DeleteRule`, `events:DescribeRule`, `events:TagResource`, `events:UntagResource`.
- **Read actions**: `events:ListTargetsByRule` and `events:ListTagsForResource`.
- **Rule resource**: `Fn::Sub: "arn:aws:events:${AWS::Region}:${AWS::AccountId}:rule/${Prefix}-*"`, the single Resource entry of the Events statement today.
- **Consuming templates**: the templates that include the management role modules through `AWS::Include`:
  - `templates/v2/account/prefix-based-infrastructure.yml` (v2.0.3, includes both modules)
  - `templates/v2/service-role/template-service-role-pipeline.yml` (v0.0.20, deprecated, includes `pipeline-mgmt-role.yml`)
  - `templates/v2/service-role/template-service-role-storage.yml` (v0.0.5, deprecated, includes `storage-mgmt-role.yml`)
- **Test suite**: the fast unit tests under `tests/`, run with the repository `.venv`.

## Verified Behavior

These facts were confirmed during planning (PLAN.md Sections 2 and 3) and drive the requirements:

1. The Events statement in both management role modules grants exactly the existing actions on the rule resource (`pipeline-mgmt-role.yml:65-76`, `storage-mgmt-role.yml:50-63`). No other statement in either module grants an `events:` action.
2. The `AWS::Events::Rule` resource schema lists, for read: `iam:PassRole`, `events:DescribeRule`, `events:ListTargetsByRule`, `events:ListTagsForResource`. For delete: `iam:PassRole`, `events:DescribeRule`, `events:DeleteRule`, `events:RemoveTargets`, `events:ListTargetsByRule`. For tagging: `events:TagResource`, `events:UntagResource`, `events:ListTagsForResource`.
3. The Service Authorization Reference lists both read actions as List-level actions with the `rule-on-default-event-bus` resource type, ARN `arn:${Partition}:events:${Region}:${Account}:rule/${RuleName}`. Both can be scoped to the rule resource.
4. Every `AWS::Events::Rule` in `templates/v2` is in a pipeline module, uses the default event bus, and is named `${Prefix}-${ProjectId}-${StageId}-<suffix>`.
5. GitHub #13 shows CloudFormation Early Validation denied `events:ListTargetsByRule` by the pipeline management role, with `NAME_CONFLICT_VALIDATION` `SKIPPED` for `PipelineFailedRule`, `PipelineStartedRule`, `PipelineSucceededRule`, and `SourceEvent`.
6. Denied rule deletes have not been observed at runtime (PLAN.md C9, Decision 3).
7. With worst-case parameter lengths, the inline policies render to 5,060 characters (pipeline management role) and 4,618 characters (storage management role). The IAM inline policy limit is 10,240.
8. `tests/test_cloudwatch_logs_arn_form_unit.py` contains `test_pipeline_mgmt_role_no_new_events_actions` and `SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS`, which pin the existing actions for the sibling spec's requirement R2.5. That requirement was scoped to the sibling spec.

## Out of Scope

- Any `logs:` statement, including `ManageLogsByResourcePrefix` and `LogGroupsDescribeAll`. No `LogGroupsListAll` statement is added to `pipeline-mgmt-role.yml`.
- `events:ListRules` or any wildcard `events:` action.
- The overlap of `${Prefix}-*` with longer hyphenated prefixes, which applies to every prefix-scoped statement.
- `templates/v2/modules/pipeline/cloudformation-svc-role.yml`, which already grants `events:*` on the deployment's own rules.
- Pipeline templates, pipeline modules, account-wide modules, and `templates/v2/account/account-wide-infrastructure.yml`.
- Editing existing `CHANGELOG.md` entries, including the #12 entry that lists the earlier template versions.

## Requirements

### 1. Read Actions in the Events Statement

**User Story:** As an account administrator who deploys pipeline and storage stacks with the prefix management roles, I want CloudFormation to be able to read the EventBridge rules those roles manage, so that Early Validation catches rule name conflicts at change set creation and the rule handlers have the permissions they list.

#### Acceptance Criteria

1.1 IN EACH management role module, THE Events statement SHALL have `Action` equal to the existing actions in their current order, followed by `events:ListTargetsByRule` and then `events:ListTagsForResource`, and no other action.

1.2 IN EACH management role module, THE Events statement SHALL keep Sid `ManageEventRulesByResourcePrefix`, Effect `Allow`, and the rule resource as its only Resource entry, and SHALL have no `Condition`.

1.3 IN EACH management role module, THE Events statement SHALL be preceded by a comment that states that the read actions are used by the `AWS::Events::Rule` read and delete handlers and by CloudFormation Early Validation to check whether a rule already exists, and that references GitHub #13.

1.4 THE comment in 1.3 SHALL NOT state that rule deletes have failed.

### 2. Existing Statements and Scope Preserved

**User Story:** As a security reviewer, I want the change to add only the two read actions, so that access does not widen or narrow anywhere else.

#### Acceptance Criteria

2.1 IN EACH management role module, every statement other than the Events statement SHALL remain unchanged in Sid, Effect, Action, Resource, and Condition, and no statement SHALL be added or removed.

2.2 IN EACH management role module, no statement other than the Events statement SHALL grant an `events:` action or the action `*`.

2.3 THE change SHALL NOT modify role properties other than the Events statement's `Action` list (name, path, description, trust policy, permissions boundary, policy name).

2.4 THE management role modules SHALL follow `.kiro/steering/template-module-standards.md`: no logical ID, no `Resources:` block, and long-form intrinsic functions only. Each module SHALL keep its existing indentation style.

2.5 THE change SHALL NOT replace any IAM role. Each stack update SHALL modify the role's inline policy in place.

2.6 THE rendered inline policy of each management role SHALL remain under 10,240 characters using worst-case parameter lengths, as checked by the existing `test_inline_policy_size` in `tests/test_cloudwatch_logs_arn_form_unit.py`.

### 3. Template Versions

**User Story:** As an administrator, I want the consuming templates to show a new version, so that I can tell a stack deployed with this fix from one deployed with the earlier v0.0.48 module content.

#### Acceptance Criteria

3.1 THE consuming templates SHALL have their `# Version:` header PATCH component incremented by one, with the header date set to the date of the change:

- `prefix-based-infrastructure.yml` v2.0.4
- `template-service-role-pipeline.yml` v0.0.21
- `template-service-role-storage.yml` v0.0.6

3.2 THE consuming templates SHALL contain no change other than the version header line.

3.3 THE version pins in `CONSUMING_TEMPLATE_VERSIONS` (`tests/test_cloudwatch_logs_arn_form_unit.py`) and `EXPECTED_VERSIONS` (`tests/test_consuming_templates_artifacts_params_unit.py`) SHALL be updated to the versions in 3.1. The pins for other templates SHALL NOT change.

### 4. Tests

**User Story:** As a maintainer, I want tests that pin the Events statement, so that a later edit cannot drop the read actions or widen the statement without notice.

#### Acceptance Criteria

4.1 THE test suite SHALL include `tests/test_mgmt_role_events_rule_read_unit.py`, which loads the management role modules with the existing `tests/cfn_test_utils.py` loader and is parametrized over both modules.

4.2 THE test SHALL assert, for each module, that exactly one statement has Sid `ManageEventRulesByResourcePrefix`, and that it meets 1.1 and 1.2 exactly (Action list and order, Effect, Resource, no Condition).

4.3 THE test SHALL assert, for each module, that 2.2 holds.

4.4 THE test SHALL assert, for each module, that the comment required by 1.3 appears in the raw file directly above the Events statement's Sid line and mentions `#13`.

4.5 THE test SHALL assert the three `# Version:` prefixes in 3.1.

4.6 `test_pipeline_mgmt_role_no_new_events_actions` and `SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS` SHALL be removed from `tests/test_cloudwatch_logs_arn_form_unit.py`. No other test in that file SHALL be removed or weakened.

4.7 THE new tests SHALL be unit tests with no network access, SHALL each complete in under 1 second, and SHALL NOT use property-based testing.

4.8 WHEN the full test suite runs, including the cfn-lint template validation test, THE suite SHALL pass with no new cfn-lint warnings.

### 5. Template Documentation

**User Story:** As a reader of the template documentation, I want the documented role permissions and versions to match the templates.

#### Acceptance Criteria

5.1 THE EventBridge Rules permission entries in `docs/templates/v2/service-role/template-service-role-pipeline-README.md` and `docs/templates/v2/service-role/template-service-role-storage-README.md` SHALL list the nine actions in 1.1 and SHALL state that the read actions let CloudFormation read existing rules (Early Validation and the rule read and delete handlers).

5.2 THE pipeline and storage management role descriptions in `docs/templates/v2/account/prefix-based-infrastructure-README.md` SHALL each state that `ManageEventRulesByResourcePrefix` includes the read actions so that CloudFormation Early Validation can check for existing rules.

5.3 THE `**Version:**` header lines of the three READMEs in 5.1 and 5.2 SHALL show the versions in 3.1. The `prefix-based-infrastructure-README.md` header SHALL keep its `vX.Y.Z/YYYY-MM-DD` form with the date of the change.

5.4 WHEN documentation files are edited, THE edits SHALL preserve all existing blockquotes and custom sections, as `.kiro/steering/documentation-end-user-cfn-templates.md` requires, and SHALL follow `.kiro/steering/markdown-format.md`.

5.5 THE documentation SHALL NOT state that rule deletes have failed.

### 6. Changelog

**User Story:** As a maintainer and as a user reading release notes, I want the change and the update steps recorded under the unreleased version.

#### Acceptance Criteria

6.1 THE `CHANGELOG.md` SHALL contain, under `## v0.0.48 (unreleased)`, a `### Fixed` entry that does all of the following:

- links to this spec and states that it addresses the `events:` part of [#13]
- states that the roles lacked the read actions, so CloudFormation Early Validation skipped the name conflict check for `AWS::Events::Rule`, and that the actions are also used by the rule read and delete handlers
- names the two changed modules and the three consuming templates with the versions in 3.1
- names the documentation changes

6.2 THE `CHANGELOG.md` SHALL contain, under `## v0.0.48 (unreleased)` `### Update-Time Notes`, an item that states:

- sync the modules first when self-hosting, then redeploy each prefix-based stack (or the deprecated pipeline and storage service-role stacks)
- pipeline and storage stacks need no update
- after the update, CloudFormation Early Validation reports real rule name conflicts at change set creation

6.3 THE entries SHALL follow `.kiro/steering/changelog.md`. Existing entries SHALL NOT be edited.

6.4 THE entries SHALL NOT state that rule deletes have failed, unless the maintainer confirms denied deletes in CloudTrail before release.

6.5 THE documentation and changelog updates SHALL be the final required implementation task in `tasks.md`, followed only by the release verification in Requirement 7.

### 7. Release Verification

**User Story:** As a maintainer, I want to confirm the change works in a deployed account, so that the release is known to be safe before administrators are told to redeploy.

#### Acceptance Criteria

7.1 AFTER the modules and templates are published to a test bucket, WHEN the test account's prefix-based stack is updated, THE change set SHALL show only in-place `Modify` actions on the pipeline and storage management roles (`Replacement: False`) and no other resource changes.

7.2 AFTER the update in 7.1, `aws iam simulate-principal-policy` SHALL return, for each management role and for each read action:

- `allowed` on `arn:aws:events:<region>:<account>:rule/<prefix>-x`
- `implicitDeny` on `arn:aws:events:<region>:<account>:rule/zzz-x`

7.3 AFTER the update in 7.1, a `CREATE` change set for a pipeline stack using the pipeline management role SHALL NOT report `NAME_CONFLICT_VALIDATION` as `SKIPPED` for any `AWS::Events::Rule` because of `events:ListTargetsByRule` or `events:ListTagsForResource`.

7.4 THE release verification SHALL be run only by the maintainer, who chooses the account. It SHALL make no change other than the stack update in 7.1 and a change set that is deleted after inspection, together with the empty `REVIEW_IN_PROGRESS` stack that a `CREATE` change set leaves behind, which is also deleted.

7.5 THE release verification MAY include a CloudTrail search for `ListTargetsByRule` events with `errorCode` `AccessDenied` from either management role. IF denied deletes are confirmed, THEN the changelog entry in 6.1 MAY say so.
