# Design Document

**Spec:** v0.0.48 Pipeline and Storage Management Roles: EventBridge Rule Read Access

## Overview

This design implements [requirements.md](requirements.md) and the locked [PLAN.md](PLAN.md) (Decisions 1 to 4). It adds two actions and one comment to one statement in each of two modules, changes one header line in each of three templates, adds one test file, edits two existing test files, and updates three READMEs and the changelog.

| File | Change |
|------|--------|
| `templates/v2/modules/management-roles/pipeline-mgmt-role.yml` | Comment above `ManageEventRulesByResourcePrefix`; two actions appended |
| `templates/v2/modules/management-roles/storage-mgmt-role.yml` | The same |
| `templates/v2/account/prefix-based-infrastructure.yml` | `# Version:` v2.0.3 to v2.0.4 |
| `templates/v2/service-role/template-service-role-pipeline.yml` | `# Version:` v0.0.20 to v0.0.21 |
| `templates/v2/service-role/template-service-role-storage.yml` | `# Version:` v0.0.5 to v0.0.6 |
| `tests/test_mgmt_role_events_rule_read_unit.py` | New |
| `tests/test_cloudwatch_logs_arn_form_unit.py` | Remove the events snapshot and its test; update three version pins and one comment |
| `tests/test_consuming_templates_artifacts_params_unit.py` | Update three version pins |
| `docs/templates/v2/service-role/template-service-role-pipeline-README.md` | Header; EventBridge Rules permission entry |
| `docs/templates/v2/service-role/template-service-role-storage-README.md` | Header; EventBridge Rules permission entry |
| `docs/templates/v2/account/prefix-based-infrastructure-README.md` | Header; two role descriptions |
| `CHANGELOG.md` | One `### Fixed` entry and one `### Update-Time Notes` item under v0.0.48 |

No parameter, condition, resource, output, or export is added, removed, or renamed. Both roles are updated in place.

### Decisions that resolve the open items in requirements.md

| # | Open item | Decision | Evidence |
|---|-----------|----------|----------|
| D1 | Test helpers: reuse the sibling's private helpers or write local ones | Write small local helpers in the new file (`_statements`, `_flatten`, `_comment_above`). Do not import from `tests/test_cloudwatch_logs_arn_form_unit.py`. | The sibling helpers are private (`_module_statements`, `_comment_block_above`) and owned by another spec. The local versions are about 30 lines. Importing from a test module also couples the two files' test collection. |
| D2 | `Fn::If` statements when checking that no other statement grants `events:` (4.3) | Flatten each `Fn::If` list item into its two branch values, and skip `{"Ref": "AWS::NoValue"}`. | `pipeline-mgmt-role.yml:206-227` (`PassGitHubConnectionForPipelines`) is the only `Fn::If` statement in either module (checked by loading both modules). |
| D3 | Wording that meets 1.3 and 1.4 | The comment says what the actions are used for, and does not say anything failed. The test checks for four required phrases and for the absence of `fail` and `denied`. | Decision 3 in PLAN.md. |
| D4 | README `**Last Updated:**` lines in the two service-role READMEs | Update them to the date of the change, together with `**Version:**`. | Both READMEs carry the line directly under `**Version:**` (`:5-6`). Leaving it stale would contradict the new version. |
| D5 | Reading Early Validation results (7.3) | Use `aws cloudformation describe-events --change-set-name <arn>`, as the AWS docs show for change sets. | [Validate stack deployments, "Validate using a change set (AWS CLI)"](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/validate-stack-deployments.html). |
| D6 | Comment line in the sibling test that cites R2.5 (`tests/test_cloudwatch_logs_arn_form_unit.py:740`) | Remove `R2.5` from that comment, since the only test for it is removed. | The other requirement IDs in that comment still apply. |

## Module Design (Requirements 1 and 2)

Both modules have the same statement at the top of their only inline policy, with the same indentation (six spaces before `- Sid`, eight before the action items):

- `pipeline-mgmt-role.yml`: blank line at `:64`, `- Sid: ManageEventRulesByResourcePrefix` at `:65`, last action `events:UntagResource` at `:74`.
- `storage-mgmt-role.yml`: blank line at `:51`, Sid at `:52`, last action at `:61`.

### Result (identical in both modules)

```yaml
      Statement:

      # events:ListTargetsByRule and events:ListTagsForResource are read-only (List) actions
      # on rules this role already manages. The AWS::Events::Rule resource handler uses them
      # to read a rule, and uses ListTargetsByRule to delete a rule. CloudFormation Early
      # Validation uses ListTargetsByRule to check whether a rule already exists (GitHub #13).
      - Sid: ManageEventRulesByResourcePrefix
        Effect: Allow
        Action:
        - events:PutTargets
        - events:RemoveTargets
        - events:PutRule
        - events:DeleteRule
        - events:DescribeRule
        - events:TagResource
        - events:UntagResource
        - events:ListTargetsByRule
        - events:ListTagsForResource
        Resource:
        - Fn::Sub: "arn:aws:events:${AWS::Region}:${AWS::AccountId}:rule/${Prefix}-*"
```

- The four comment lines sit between the existing blank line and the Sid line, so the comment is directly above the Sid (1.3, 4.4).
- Each module diff is six added lines: four comment lines and two action lines. No line is removed or modified (2.1, 2.3).
- The comment states uses, not failures (1.4).
- No `Condition` is added. `events:ListTargetsByRule` and `events:ListTagsForResource` support `aws:ResourceTag` and `events:creatorAccount` condition keys, but the existing write actions on the same resource have no condition, so a condition here would add no isolation.

### Update behavior

Changing an inline policy of an `AWS::IAM::Role` is an in-place update (no replacement), so 2.5 holds. The prefix-based stack updates both roles in one change set. Each deprecated service-role stack updates its one role.

### Size

The pipeline role renders to 5,060 characters and the storage role to 4,618 with worst-case parameter values (PLAN.md Section 3). Two JSON action strings add about 60 characters to each, well under 10,240. The comment is not part of the rendered policy. The existing `test_inline_policy_size` in `tests/test_cloudwatch_logs_arn_form_unit.py` covers both roles (2.6).

## Version Design (Requirement 3)

Change only the `# Version:` line of each consuming template, using the implementation date as `YYYY-MM-DD`:

| Template | Line | From | To |
|----------|------|------|----|
| `templates/v2/account/prefix-based-infrastructure.yml` | `:7` | `# Version: v2.0.3/2026-12-08` | `# Version: v2.0.4/<date>` |
| `templates/v2/service-role/template-service-role-pipeline.yml` | `:8` | `# Version: v0.0.20/2026-12-08` | `# Version: v0.0.21/<date>` |
| `templates/v2/service-role/template-service-role-storage.yml` | `:8` | `# Version: v0.0.5/2026-12-08` | `# Version: v0.0.6/<date>` |

None of the three templates mentions `events` outside the module include (checked with `grep -i event`), so no header comment needs updating (3.2).

Version pins (3.3):

- `tests/test_cloudwatch_logs_arn_form_unit.py`, `CONSUMING_TEMPLATE_VERSIONS` (`:1270-1278`): change the three `prefix-based-infrastructure`, `template-service-role-pipeline`, and `template-service-role-storage` entries to `v2.0.4`, `v0.0.21`, and `v0.0.6`. Leave the four pipeline template entries unchanged.
- `tests/test_consuming_templates_artifacts_params_unit.py`, `EXPECTED_VERSIONS` (`:48-52`): change the three values the same way.

## Test Design (Requirement 4)

### New file `tests/test_mgmt_role_events_rule_read_unit.py`

Unit tests only, no network, no property-based tests (4.7). Same file layout as the other `tests/test_*_unit.py` files: module docstring that names this spec and the requirements it validates, `sys.path` setup, and `from tests.cfn_test_utils import load_template`.

**Constants**

```python
REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates" / "v2"

MODULES = [
    pytest.param("modules/management-roles/pipeline-mgmt-role.yml", id="pipeline-mgmt-role"),
    pytest.param("modules/management-roles/storage-mgmt-role.yml", id="storage-mgmt-role"),
]

EVENTS_SID = "ManageEventRulesByResourcePrefix"

EXPECTED_EVENTS_ACTIONS = [
    "events:PutTargets",
    "events:RemoveTargets",
    "events:PutRule",
    "events:DeleteRule",
    "events:DescribeRule",
    "events:TagResource",
    "events:UntagResource",
    "events:ListTargetsByRule",
    "events:ListTagsForResource",
]

EXPECTED_RULE_RESOURCE = [
    {"Fn::Sub": "arn:aws:events:${AWS::Region}:${AWS::AccountId}:rule/${Prefix}-*"}
]

REQUIRED_COMMENT_PHRASES = [
    "events:ListTargetsByRule",
    "events:ListTagsForResource",
    "Early Validation",
    "#13",
]
FORBIDDEN_COMMENT_WORDS = ["fail", "denied"]  # Requirement 1.4: describe uses, not failures

CONSUMING_TEMPLATE_VERSIONS = [
    pytest.param("account/prefix-based-infrastructure.yml", "v2.0.4", id="prefix-based-infrastructure"),
    pytest.param("service-role/template-service-role-pipeline.yml", "v0.0.21", id="template-service-role-pipeline"),
    pytest.param("service-role/template-service-role-storage.yml", "v0.0.6", id="template-service-role-storage"),
]
```

**Helpers (D1, D2)**

- `_statements(relative_path)`: load the module with `load_template` and return the `Statement` list of every entry in `Properties.Policies`, flattened with `_flatten`.
- `_flatten(items)`: for each list item, if it is a dict with the single key `Fn::If`, yield its second and third elements (skipping `{"Ref": "AWS::NoValue"}`). Otherwise yield the item.
- `_actions(statement)`: return `Action` as a list (a string becomes a one-item list).
- `_comment_above(relative_path, sid)`: read the raw file, find the single line matching `^\s*-\s*Sid:\s*"?<sid>"?\s*$` (assert exactly one), collect the contiguous `#` lines that end on the line directly above it, and return them joined with single spaces. Return an empty string when the line above is not a comment.

**Tests**

| Test | Parametrized over | Asserts | Requirement |
|------|-------------------|---------|-------------|
| `test_events_statement_exact` | `MODULES` | Exactly one statement with `Sid == EVENTS_SID`. `Effect == "Allow"`, `Action == EXPECTED_EVENTS_ACTIONS` (list equality, so order counts), `Resource == EXPECTED_RULE_RESOURCE`, and no `Condition`, `NotAction`, or `NotResource` key. | 1.1, 1.2, 4.2 |
| `test_no_other_events_grant` | `MODULES` | No statement other than the Events statement has an action that starts with `events:` (case-insensitive) or equals `*`. | 2.2, 4.3 |
| `test_events_statement_comment` | `MODULES` | `_comment_above(path, EVENTS_SID)` is not empty, contains every phrase in `REQUIRED_COMMENT_PHRASES`, and contains none of `FORBIDDEN_COMMENT_WORDS` (case-insensitive). | 1.3, 1.4, 4.4 |
| `test_consuming_template_versions` | `CONSUMING_TEMPLATE_VERSIONS` | Exactly one line starting `# Version:` and it matches `^# Version: <version>/`. The date is not pinned. | 3.1, 4.5 |

Each test parses one or two small YAML files and runs in well under 1 second.

Requirement 2.1 (every other statement unchanged) is covered by review of `git diff templates/` in the tasks, by the existing tests that pin other statements of these modules (`tests/test_cloudwatch_logs_arn_form_unit.py` snapshots, `tests/test_mgmt_role_allow_transform_operations_unit.py`, `tests/test_iam_tagrole_permissions_boundary_fix_unit.py`, `tests/test_mgmt_role_artifacts_bucket_fallback_unit.py`, `tests/test_storage_mgmt_role_s3_pattern_fix_unit.py`), and by the module diff being additions only. A full snapshot of every statement in both modules is not added. It would duplicate those tests and break on every later, unrelated change.

### Changes to `tests/test_cloudwatch_logs_arn_form_unit.py` (4.6)

1. Remove the comment and constant at `:843-851` (`# The current actions of ManageEventRulesByResourcePrefix ...` and `SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS`).
2. Remove the function `test_pipeline_mgmt_role_no_new_events_actions` (`:893-910`) and one of the blank-line groups around it, so the file keeps its existing two-blank-line spacing between functions.
3. In the section comment at `:740`, remove `R2.5` from the list of requirement IDs (D6).
4. Update the three version pins (Version Design).

Nothing else in the file changes. Confirm with `git diff tests/test_cloudwatch_logs_arn_form_unit.py` that only these hunks appear.

### Full suite (4.8)

Run `pytest tests/` in `.venv`. The suite includes the cfn-lint template validation in `tests/test_cfn_templates.py`. It must pass with no new warnings, and total run time should stay close to the current figure.

## Documentation Design (Requirement 5)

Read each file in full before editing, and keep every blockquote and custom section (5.4).

### `docs/templates/v2/service-role/template-service-role-pipeline-README.md`

- `:5-6`: `**Version:** v0.0.21` and `**Last Updated:** <date>` (5.3, D4). Keep the two trailing spaces that end each line.
- `:308-311`, the EventBridge Rules entry, becomes:

```markdown
1. **EventBridge Rules** (`ManageEventRulesByResourcePrefix`)
   - Full management of EventBridge rules matching `${Prefix}-*`
   - Actions: PutTargets, RemoveTargets, PutRule, DeleteRule, DescribeRule, TagResource, UntagResource, ListTargetsByRule, ListTagsForResource
   - Scoped to: `arn:aws:events:${Region}:${Account}:rule/${Prefix}-*`
   - `ListTargetsByRule` and `ListTagsForResource` are read-only. CloudFormation Early Validation uses `ListTargetsByRule` to check whether a rule already exists, and the `AWS::Events::Rule` resource handler uses both to read rules and `ListTargetsByRule` to delete them
```

### `docs/templates/v2/service-role/template-service-role-storage-README.md`

- `:5-6`: `**Version:** v0.0.6` and `**Last Updated:** <date>`.
- `:310-314`: the same change as above. Keep the existing `- Use case: S3 event notifications to Lambda` line as the last item.

### `docs/templates/v2/account/prefix-based-infrastructure-README.md`

- `:5`: `**Version:** v2.0.4/<date>`.
- `:337` (`PrefixBasedCloudFormationPipelineMgmtServiceRole`) and `:353` (`PrefixBasedCloudFormationStorageMgmtServiceRole`): append one sentence to each paragraph:

  > `ManageEventRulesByResourcePrefix` includes the read-only `events:ListTargetsByRule` and `events:ListTagsForResource` actions, so CloudFormation Early Validation can check for existing EventBridge rules.

  (Shown as a quote here only to set it apart. In the README it is plain paragraph text, not a blockquote.)

No doc says that rule deletes failed (5.5).

## Changelog Design (Requirement 6)

Under `## v0.0.48 (unreleased)`. Existing entries are not edited (6.3).

### `### Fixed`

Append after the last `### Fixed` entry (the **CodeBuild CRUD Policy: Read Projects by Name** entry and its sub-items), before `### Breaking Changes`:

```markdown
- **Management Roles: EventBridge Rule Read Access** [Spec: 0-0-48-pipeline-mgmt-role-missing-events](.kiro/specs/0-0-48-pipeline-mgmt-role-missing-events/) addresses the `events:` part of [#13](https://github.com/63Klabs/atlantis-sam-templates/issues/13) - The pipeline and storage management roles could manage EventBridge rules named `<Prefix>-*` but lacked `events:ListTargetsByRule` and `events:ListTagsForResource`, so CloudFormation Early Validation reported the name conflict check for `AWS::Events::Rule` as `SKIPPED`, and a real conflict surfaced only during stack creation. Both read actions are now granted on the same `rule/${Prefix}-*` resource. The `AWS::Events::Rule` resource handler also uses them to read rules, and uses `events:ListTargetsByRule` to delete them. The `logs:DescribeLogGroups` part of #13 is covered by the CloudWatch Logs entry above.
  - Modules: pipeline-mgmt-role.yml, storage-mgmt-role.yml - Added `events:ListTargetsByRule` and `events:ListTagsForResource` to `ManageEventRulesByResourcePrefix`
  - Account: prefix-based-infrastructure.yml v2.0.4 - Version bump for the management role changes
  - Service Role: template-service-role-pipeline.yml v0.0.21, template-service-role-storage.yml v0.0.6 - Version bumps for the management role changes
  - Documentation: prefix-based-infrastructure-README.md, template-service-role-pipeline-README.md, template-service-role-storage-README.md - Listed the two read actions and the new versions
```

If the maintainer confirms denied rule deletes in CloudTrail before release (7.5), add one sentence saying so. Otherwise the entry stays as written (6.4).

### `### Update-Time Notes`

Append as the last item of the section, before `## v0.0.47`:

```markdown
- **EventBridge rule read access for management roles** [Spec: 0-0-48-pipeline-mgmt-role-missing-events](.kiro/specs/0-0-48-pipeline-mgmt-role-missing-events/)
  - If you host the templates and modules in your own S3 bucket, sync `templates/v2/modules/management-roles/pipeline-mgmt-role.yml` and `storage-mgmt-role.yml` first. An update from an unsynced bucket succeeds but keeps the old statements
  - Then redeploy each prefix-based stack (`prefix-based-infrastructure.yml`), or the deprecated `template-service-role-pipeline.yml` and `template-service-role-storage.yml` stacks. Pipeline and storage stacks need no update
  - After the update, CloudFormation Early Validation checks EventBridge rules and reports real rule name conflicts at change set creation
```

## Release Verification Design (Requirement 7)

Run by the maintainer in a test account of their choice, after the modules and templates are published to a test bucket (7.4). Placeholders: `<region>`, `<account>`, `<prefix>` (lowercase), `<PREFIX>` (the `PrefixUpper` value), `<stack>` (the prefix-based stack name), `<bucket>` and `<namespace>` (the module location).

1. **Update the prefix-based stack (7.1).** Create a change set from the published template, keeping all parameter values:

   ```bash
   aws cloudformation create-change-set \
     --stack-name <stack> \
     --change-set-name events-read-access \
     --template-url https://<bucket>.s3.<region>.amazonaws.com/<namespace>/templates/v2/account/prefix-based-infrastructure.yml \
     --parameters $(aws cloudformation describe-stacks --stack-name <stack> \
         --query 'Stacks[0].Parameters[].ParameterKey' --output text \
         | tr '\t' '\n' | sed 's/.*/ParameterKey=&,UsePreviousValue=true/') \
     --capabilities CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND

   aws cloudformation describe-change-set \
     --stack-name <stack> --change-set-name events-read-access \
     --query 'Changes[].ResourceChange.[LogicalResourceId,Action,Replacement]' --output table
   ```

   Expect only `PrefixBasedCloudFormationPipelineMgmtServiceRole` and `PrefixBasedCloudFormationStorageMgmtServiceRole`, each `Modify` with `False`. Then execute the change set.

2. **Simulate (7.2).** For each role name, `<PREFIX>-CloudFormation-Service-Role-Pipeline-Management` and `<PREFIX>-CloudFormation-Service-Role-Storage-Management`:

   ```bash
   ROLE_ARN=$(aws iam get-role --role-name <role name> --query Role.Arn --output text)
   aws iam simulate-principal-policy \
     --policy-source-arn "$ROLE_ARN" \
     --action-names events:ListTargetsByRule events:ListTagsForResource \
     --resource-arns arn:aws:events:<region>:<account>:rule/<prefix>-x arn:aws:events:<region>:<account>:rule/zzz-x \
     --query 'EvaluationResults[].[EvalActionName,EvalResourceName,EvalDecision]' --output table
   ```

   Expect `allowed` for `rule/<prefix>-x` and `implicitDeny` for `rule/zzz-x`, for both actions. A result of `implicitDeny` for `rule/<prefix>-x` means the stack was updated from an unsynced module bucket.

3. **Early Validation (7.3).** Create a `CREATE` change set for a new pipeline stack (for example `template-pipeline.yml` with a test `ProjectId`), passing `--role-arn` with the pipeline management role ARN. Then read the validation results for the rules:

   ```bash
   aws cloudformation describe-events \
     --change-set-name <change set ARN> \
     --query "OperationEvents[?ResourceType=='AWS::Events::Rule'].[LogicalResourceId,ValidationName,ValidationStatus,ValidationStatusReason]" \
     --output table
   ```

   No row may show `SKIPPED` with a reason that names `events:ListTargetsByRule` or `events:ListTagsForResource`.

4. **Clean up (7.4).** Delete the change set. A `CREATE` change set leaves an empty stack in `REVIEW_IN_PROGRESS`. Delete it as well, after confirming it has no resources:

   ```bash
   aws cloudformation delete-change-set --change-set-name <change set ARN>
   aws cloudformation describe-stacks --stack-name <pipeline stack> --query 'Stacks[0].StackStatus'   # REVIEW_IN_PROGRESS
   aws cloudformation delete-stack --stack-name <pipeline stack>
   ```

5. **Optional CloudTrail check (7.5).** In CloudTrail Event history, filter on event name `ListTargetsByRule` and look for `errorCode` `AccessDenied` with either management role in `userIdentity`. Only confirmed denials of deletes may be mentioned in the changelog.

## Error Handling and Failure Modes

| Situation | Effect | Handling |
|-----------|--------|----------|
| Prefix-based stack updated from an unsynced module bucket | Update succeeds with the old statements. Early Validation still skips rule checks. | Update-Time Note. Verification step 2 detects it. |
| A pipeline stack's rule names already exist (for example after a failed delete) | After the update, the change set fails with `NAME_CONFLICT_VALIDATION` `FAILED` instead of rolling back during stack creation. | Intended behavior. Update-Time Note. Remove or rename the existing rule. |
| The management roles have a permissions boundary (`PermissionsBoundaryArn`) that does not allow the read actions | The boundary still denies them, and rule checks stay `SKIPPED`. | Out of scope, since the boundary is the admin's own policy. Verification step 2 shows `implicitDeny` for `rule/<prefix>-x` in this case, because `simulate-principal-policy` evaluates the role's permissions boundary. |
| Sibling test file edited by both specs | Merge conflicts in `tests/test_cloudwatch_logs_arn_form_unit.py`. | The sibling spec's tasks are all checked, so no further edits are expected there. |

## Security Considerations

- Both actions are List-level reads on `rule/${Prefix}-*`, where the roles already hold write and delete access. No new resource scope, no wildcard action, no `events:ListRules`.
- `ListTargetsByRule` returns target ARNs, target role ARNs, and input transformers. These are configuration values that are already in the pipeline templates, not secrets.
- The prefix overlap of `${Prefix}-*` with longer hyphenated prefixes is unchanged (PLAN.md 4.1, note only).
- The change makes Early Validation fail closed on rule name conflicts.

## Rollout and Rollback

- **Rollout:** publish the modules and templates, sync self-hosted buckets, then update each prefix-based stack (or deprecated service-role stack). Prefixes can be rolled out one at a time. Pipeline and storage stacks are not touched.
- **Rollback:** redeploy the previous template and module version. The two actions are removed in place, and rule checks go back to `SKIPPED`. No state is lost.

## Task Ordering (input to tasks.md)

1. Tests first: create `tests/test_mgmt_role_events_rule_read_unit.py` and run it against the unmodified modules. Expect `test_events_statement_exact`, `test_events_statement_comment`, and `test_consuming_template_versions` to fail for both modules or all three templates, and `test_no_other_events_grant` to pass.
2. Modules: edit `pipeline-mgmt-role.yml` and `storage-mgmt-role.yml`.
3. Versions: the three template header lines.
4. Existing tests: remove the events snapshot and test, update the `:740` comment, and update the version pins in both files.
5. Run the new file, then the full suite in `.venv`, including cfn-lint. Review `git diff templates/ tests/` against Requirements 2.1, 2.3, 3.2, and 4.6.
6. Documentation and changelog (final required implementation task).
7. Release verification by the maintainer.
