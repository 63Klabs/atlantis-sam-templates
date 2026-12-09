# pipeline-mgmt-role missing events:ListTargetsByRule, so Early Validation skips existence checks on EventBridge rules

> **Status**: Locked, 2026-12-09
> **Issue**: [ISSUE.md](ISSUE.md) (GitHub #13). The `logs:DescribeLogGroups` part was moved to spec [0-0-48-cloudwatch-logs-iam-action-changes-from-aws](../0-0-48-cloudwatch-logs-iam-action-changes-from-aws/) (GitHub #12) and is already implemented on `test`.
> **Reviewed against**: `test` at `0aff18c` on 2026-12-09

## 1. Summary

The prefix Pipeline Management service role (`<PREFIX>-CloudFormation-Service-Role-Pipeline-Management`) can create, update, and delete EventBridge rules named `${Prefix}-*`, but it cannot read their targets or tags. CloudFormation Early Validation reads a rule's targets to check whether the rule already exists. Without `events:ListTargetsByRule`, the check is reported as `SKIPPED` for the four rules a pipeline stack creates (`SourceEvent` or `PromotionSourceEvent`, and the three notification rules). A real name conflict then fails during stack creation and rolls back instead of failing at change set creation.

The issue's diagnosis is correct. The fix adds `events:ListTargetsByRule` and `events:ListTagsForResource` to the existing `ManageEventRulesByResourcePrefix` statement, on the same `rule/${Prefix}-*` resource, in both `templates/v2/modules/management-roles/pipeline-mgmt-role.yml` and `storage-mgmt-role.yml` (Decision 1). The storage role has the identical statement and the same gap. Both actions are List-level reads on rules the roles can already change and delete. No parameter, resource, output, or export changes. Admins apply it by syncing the modules to S3 and updating the prefix-based stack (or the deprecated service-role stacks). Pipeline stacks are not touched. The three consuming templates take another PATCH bump in this release (Decision 2). The issue's second suggested fix (`LogGroupsListAll` on `log-group:*`) is not applied. The sibling spec already added `LogGroupsDescribeAll` on `"*"` instead (`pipeline-mgmt-role.yml:172-181`).

## 2. Assessment of the issue

| # | Claim | Verdict | Evidence |
|---|-------|---------|----------|
| C1 | `ManageEventRulesByResourcePrefix` lacks `events:ListTargetsByRule`. | **Confirmed** | `templates/v2/modules/management-roles/pipeline-mgmt-role.yml:65-76` lists exactly the seven actions quoted in the issue. No other statement in the file grants an `events:` action. |
| C2 | Early Validation is denied `events:ListTargetsByRule` and reports `NAME_CONFLICT_VALIDATION` `SKIPPED` for `PipelineFailedRule`, `PipelineStartedRule`, `PipelineSucceededRule`, and `SourceEvent`. | **Confirmed by field evidence and code** | The error text in the issue names the role and the action. The four logical IDs match the rule modules consumed by `template-pipeline.yml:599, 883, 890, 897`. `AWS::Events::Rule` is not in the "Resource limitations" list of resource types that pre-deployment validation does not support ([Validate stack deployments](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/validate-stack-deployments.html)), so the check is expected to run. |
| C3 | The `AWS::Events::Rule` handler lists `events:ListTargetsByRule` for read and delete, and `events:ListTagsForResource` for read. | **Confirmed** | Resource schema `aws-events-rule.json` (as bundled with the cfn-lint VS Code extension 0.27.0): read = `iam:PassRole`, `DescribeRule`, `ListTargetsByRule`, `ListTagsForResource`; delete = `iam:PassRole`, `DescribeRule`, `DeleteRule`, `RemoveTargets`, `ListTargetsByRule`; tagging = `TagResource`, `UntagResource`, `ListTagsForResource`. |
| C4 | The existing seven actions are all used by the handler and need no change. | **Confirmed** | Create uses `DescribeRule`, `PutRule`, `PutTargets`, `TagResource`. Update adds `RemoveTargets` and `UntagResource`. Delete uses `DeleteRule`. All seven appear in at least one handler (same schema). |
| C5 | Both new actions can be scoped to `rule/${Prefix}-*`. | **Confirmed** | The Service Authorization Reference lists `ListTargetsByRule` and `ListTagsForResource` with the `rule-on-default-event-bus` resource type, ARN `arn:${Partition}:events:${Region}:${Account}:rule/${RuleName}` ([EventBridge actions and resources](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazoneventbridge.html)). All five rule modules use the default bus (no `EventBusName` in `templates/v2/modules/pipeline/*rule.yml`), and every rule name starts with `${Prefix}-${ProjectId}-${StageId}-`. |
| C6 | `ManageLogsByResourcePrefix` does not authorize `logs:DescribeLogGroups`. | **Confirmed, already fixed on `test`** | `pipeline-mgmt-role.yml:165-170`. The sibling spec added `LogGroupsDescribeAll` (`:172-181`) and verified at runtime that `CodeBuildLogGroup` is no longer `SKIPPED` (sibling `tasks.md` task 8.4, checked). Not on `main` yet. |
| C7 | Suggested fix 2: add `LogGroupsListAll` with `logs:DescribeLogGroups` on `log-group:*`. | **Superseded** | The issue comment of 2026-12-08 and sibling PLAN Decision 6 chose `Resource: "*"` instead. Do not add `LogGroupsListAll` to this module. |
| C8 | `storage-mgmt-role.yml` handles log listing with a separate list-only statement. | **Confirmed** | `storage-mgmt-role.yml` has `LogGroupsListAll` and now `LogGroupsDescribeAll`. Its `ManageEventRulesByResourcePrefix` (`storage-mgmt-role.yml:50-63`) has the same seven `events:` actions and the same gap, which the issue does not mention. Fixed here per Decision 1. |
| C9 | Impact is low: the conflict is still caught at resource creation, with a rollback. | **Partially confirmed** | True for Early Validation. The schema also lists `ListTargetsByRule` for the **delete** handler (C3), so deleting a stack's rules with these roles may also be denied. Not verified at runtime. Decision 3 sets how the changelog and docs describe it. |
| C10 | Reproduce with `template-service-role-pipeline.yml`. | **Partially confirmed** | That template still consumes the module (`template-service-role-pipeline.yml:201`), but it is deprecated. The current path is `templates/v2/account/prefix-based-infrastructure.yml:274`. Both get the fix through the same module. |

Code state: `ManageEventRulesByResourcePrefix` in `pipeline-mgmt-role.yml` has not changed since `3de34b3` (long-form conversion of the original `!Sub`). The statement was written with the write actions only, and no later commit revisited it. There is no earlier fix to regress.

## 3. Current state

- **The roles.** `pipeline-mgmt-role.yml` and `storage-mgmt-role.yml` are bodies of `AWS::IAM::Role` resources consumed with `AWS::Include`:
  - `pipeline-mgmt-role.yml`: `prefix-based-infrastructure.yml:274` (current, v2.0.3) and `template-service-role-pipeline.yml:201` (deprecated, v0.0.20).
  - `storage-mgmt-role.yml`: `prefix-based-infrastructure.yml` (current) and `template-service-role-storage.yml` (deprecated, v0.0.5).

  Admins pass these roles as the CloudFormation service role (`--role-arn`) when they create or update pipeline and storage stacks. The pipeline role's trust policy allows `cloudformation.amazonaws.com` and `codebuild.amazonaws.com` (`pipeline-mgmt-role.yml:43-56`).
- **Rules the pipeline role manages.** Each pipeline template creates these `AWS::Events::Rule` resources on the default bus:
  - `source-event-rule.yml`, `${Prefix}-${ProjectId}-${StageId}-SourceEvent` (`template-pipeline.yml`, `template-pipeline-build-only.yml`)
  - `promotion-source-event-rule.yml`, `${Prefix}-${ProjectId}-${StageId}-PromotionSourceEvent` (`template-pipeline-s3-source.yml`)
  - `pipeline-notification-{started,succeeded,failed}-rule.yml`, `${Prefix}-${ProjectId}-${StageId}-pipeline-{started,succeeded,failed}` (all four pipeline templates)

  The modules set no `Tags`, but stack tags propagate to rules (`cloudFormationSystemTags: true` and `taggable: true` in the schema), so `ListTagsForResource` has real content to read.
- **Application stacks are not affected.** `templates/v2/modules/pipeline/cloudformation-svc-role.yml:146-149` grants `events:*` on `rule/${Prefix}-${ProjectId}-${StageId}-*`, so rules in application stacks already have read access.
- **The storage role.** `storage-mgmt-role.yml:50-63` has an identical `ManageEventRulesByResourcePrefix`. No storage template in this repository creates an `AWS::Events::Rule` (`grep` over `templates/v2` finds rule resources only in `modules/pipeline/`). The grant exists for storage stacks that admins or developers write themselves.
- **Tests that pin the current state.**
  - `tests/test_cloudwatch_logs_arn_form_unit.py:843-851` defines `SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS` (the seven actions), and `test_pipeline_mgmt_role_no_new_events_actions` (`:893-910`) asserts that the statement equals it. The test exists for sibling requirement R2.5 ("SHALL NOT gain any `events:` action as part of this spec"). It will fail once this fix lands.
  - The consuming-template version pins are in `tests/test_cloudwatch_logs_arn_form_unit.py:1270-1278` (`CONSUMING_TEMPLATE_VERSIONS`: `v2.0.3`, `v0.0.20`, `v0.0.5`) and `tests/test_consuming_templates_artifacts_params_unit.py:49-51` (`EXPECTED_VERSIONS`, same three values).
  - `tests/test_storage_mgmt_role_s3_pattern_fix_unit.py:255-266` only asserts that the storage statement exists and has some `events:` actions. It passes either way.
  - Baseline: the five mgmt-role related test files pass (262 tests, 2.0 s).
- **Docs.**
  - `docs/templates/v2/service-role/template-service-role-pipeline-README.md:308-311` and `template-service-role-storage-README.md:310-313` list the seven actions.
  - `docs/templates/v2/account/prefix-based-infrastructure-README.md:337` and `:353` describe the two roles, including the existing Early Validation sentence for `LogGroupsDescribeAll`, without listing `events:` actions.
  - Version headers: `prefix-based-infrastructure-README.md:5` (`v2.0.3/2026-12-08`), `template-service-role-pipeline-README.md:5` (`v0.0.20`), `template-service-role-storage-README.md:5` (`v0.0.5`).
- **Policy size.** With worst-case parameter lengths, the pipeline management role's inline policy renders to 5,060 characters and the storage role's to 4,618, against the 10,240 limit (measured with `render_worst_case` from the sibling test). Two actions add about 60 characters to each.

## 4. Review

### 4.1 Security

- **Scope.** Both actions are List-level reads, limited to `rule/${Prefix}-*` in the stack's account and region. Each role can already `PutTargets`, `RemoveTargets`, `PutRule`, and `DeleteRule` on the same ARNs, so reading targets and tags gives it nothing it could not already learn or change. `ListTargetsByRule` returns target ARNs, `RoleArn`, and input transformers. These are configuration, not secrets, and they already sit in the pipeline templates.
- **No wildcards.** `events:List*`, `events:Describe*`, and `events:*` are rejected (AGENTS.md section 3.3). `events:ListRules` (the list handler) has no resource type and is not needed for stack operations, so it is not added.
- **Storage role (Decision 1).** Adding the reads to the storage role matches its existing write grant on the same ARNs. No new resource scope.
- **Existing prefix overlap (unchanged).** `Prefix` allows hyphens (`^[a-z][a-z0-9-]{0,6}[a-z0-9]$`, `prefix-based-infrastructure.yml:104`), so `rule/acme-*` also matches the rules of a prefix such as `acme-x`. This applies to every `${Prefix}-*` statement in both roles today. The change neither widens nor fixes it. Note only.
- **Fail behavior.** Missing permission today makes Early Validation skip the check, which is fail-open for conflict detection, though not for security. The fix makes it fail closed (conflicts block the change set).
- **Disclosure.** This is a missing read permission, not an exploitable weakness. The issue and spec are public and nothing needs holding back.

### 4.2 Software engineering

- **Fit.** Append two actions to an existing statement in each module. No new statement, Sid, parameter, or condition. Keep the existing seven in their current order and append the two new ones, so each module diff is two action lines plus a comment.
- **Comment.** Add a short comment above each statement saying the two read actions are used by the `AWS::Events::Rule` read and delete handlers and by CloudFormation Early Validation (GitHub #13). This matches the comment style of `LogGroupsDescribeAll` (`pipeline-mgmt-role.yml:172-176`). Each module keeps its own indentation style.
- **Tests.**
  - New file `tests/test_mgmt_role_events_rule_read_unit.py` (fast unit tests only, per `.kiro/steering/testing-guidelines.md`), parametrized over both modules. It asserts that `ManageEventRulesByResourcePrefix` exists exactly once, that its `Action` equals the nine-action list exactly and in order, that `Effect` is `Allow`, that `Resource` is unchanged (`Fn::Sub` `arn:aws:events:${AWS::Region}:${AWS::AccountId}:rule/${Prefix}-*`), that it has no `Condition`, that no other statement in the module grants an `events:` action or `*`, and that the comment mentioning #13 sits directly above the Sid in the raw file.
  - Remove `test_pipeline_mgmt_role_no_new_events_actions` and `SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS` from `tests/test_cloudwatch_logs_arn_form_unit.py`. Sibling R2.5 was scoped to the sibling spec ("as part of this spec"), and the new file takes over the guard with the new values. Leaving a second, contradicting snapshot in another spec's file would split ownership of one statement across two tests.
  - Update the version pins to `v2.0.4`, `v0.0.21`, `v0.0.6` in `CONSUMING_TEMPLATE_VERSIONS` and `EXPECTED_VERSIONS` (Decision 2). The new test file also asserts the three version prefixes.
  - `test_inline_policy_size` in the sibling file already covers both roles and must still pass.
- **Compatibility.** Additive. Nothing that works today stops working.

### 4.3 Cloud engineering

- **Where it lands.** The change affects the two IAM roles only. Updating the prefix-based stack (or the deprecated service-role stacks) modifies each role's inline policy in place (no replacement). The new permissions apply to every stack operation that uses the roles from then on. No pipeline or storage stack update is needed.
- **Rollout order.** Sync the updated modules to the module bucket first. A redeploy from an unsynced bucket succeeds but keeps the old statements. The sibling spec's Update-Time Notes already explain this for the same stacks, so this entry is short.
- **Versions (Decision 2).** The new headers (`v2.0.4`, `v0.0.21`, `v0.0.6`) let admins tell a stack deployed with the sibling's module content (`v2.0.3`, `v0.0.20`, `v0.0.5`, already published to the test bucket) from one deployed with this fix.
- **Behavior change after rollout.** Early Validation can now detect existing rules. A stack whose rule names already exist fails at change set creation with `NAME_CONFLICT_VALIDATION` `FAILED`, instead of at resource creation. This is the intended behavior and matches the sibling change for log groups.
- **Stages.** One role per prefix serves all stages, so test and prod pipelines under one prefix get the change together. Admins can roll it out prefix by prefix.
- **Cost, quotas, observability.** None. Rollback means removing the two actions. Checks go back to `SKIPPED` and no state is lost.
- **Runtime verification** (maintainer, after the modules and templates are published to a test bucket, following the sibling spec's section 8 pattern; Decision 4):
  1. Update the test prefix-based stack. Confirm the change set shows only in-place `Modify` on the pipeline and storage management roles, with `Replacement: False`, and nothing else.
  2. Run `aws iam simulate-principal-policy` against each role for `events:ListTargetsByRule` and `events:ListTagsForResource` on `arn:aws:events:<region>:<account>:rule/<prefix>-x` (expect `allowed`) and on `rule/zzz-x` (expect `implicitDeny`).
  3. Create a `CREATE` change set for a pipeline stack with the pipeline management role. Confirm that the four `AWS::Events::Rule` checks no longer report `SKIPPED` for `events:ListTargetsByRule` or `events:ListTagsForResource`, then delete the change set.

## 5. Gaps and observations

- **Delete path not mentioned in the issue.** The delete handler needs `ListTargetsByRule` (C3, C9). This was not observed at runtime. Per Decision 3, the changelog and docs say the action is used by the read and delete handlers, and do not claim that deletes failed.
- **Order of calls in the read handler is unknown.** If the handler calls `ListTagsForResource` only after `ListTargetsByRule` succeeds, a check against an existing rule would fail on tags next. Adding both actions avoids a second round trip. Runtime step 3 confirms it.
- **AWS doc inconsistency (note only).** The validation page lists `AWS::Logs::LogGroup` as unsupported, but the field evidence in #13 and sibling task 8.4 show the check running for `CodeBuildLogGroup`. No action. The sibling spec already shipped its log group fix.
- **Docs to update.**
  - `template-service-role-pipeline-README.md:308-311` and `template-service-role-storage-README.md:310-313`: add the two actions to the action list and a short note that they let CloudFormation read existing rules (Early Validation, read and delete handlers).
  - `prefix-based-infrastructure-README.md:337` and `:353`: add one sentence each, next to the existing Early Validation sentence.
  - The `**Version:**` header lines of the three READMEs (`v2.0.4/<date>`, `v0.0.21`, `v0.0.6`).
  - Preserve existing blockquotes per the documentation steering. No end-user advisory is needed, because application templates are not affected.
- **Changelog.** The sibling's existing entry lists `prefix-based-infrastructure.yml v2.0.3`, `template-service-role-pipeline.yml v0.0.20`, and `template-service-role-storage.yml v0.0.5`. That text is not edited (changelog steering, core principle 1). The new entry lists the new versions.

## 6. Proposed approach

1. **`templates/v2/modules/management-roles/pipeline-mgmt-role.yml`.** Append `events:ListTargetsByRule` and `events:ListTagsForResource`, in that order, after the existing seven actions of `ManageEventRulesByResourcePrefix` (`:65-76`). Add a comment directly above the statement stating that the two read actions are used by the `AWS::Events::Rule` read and delete handlers and by CloudFormation Early Validation to check whether a rule exists (GitHub #13). Leave `Sid`, `Effect`, `Resource`, and the other actions unchanged. Leave `ManageLogsByResourcePrefix` and `LogGroupsDescribeAll` unchanged, and add no `LogGroupsListAll`.
2. **`templates/v2/modules/management-roles/storage-mgmt-role.yml`.** The same change to its `ManageEventRulesByResourcePrefix` (`:50-63`), with the same comment, in that module's indentation style.
3. **Consuming template version headers.** Change only the `# Version:` line, to the new version and the implementation date:
   - `templates/v2/account/prefix-based-infrastructure.yml`: `v2.0.3` to `v2.0.4`
   - `templates/v2/service-role/template-service-role-pipeline.yml`: `v0.0.20` to `v0.0.21`
   - `templates/v2/service-role/template-service-role-storage.yml`: `v0.0.5` to `v0.0.6`
4. **Tests.**
   - Add `tests/test_mgmt_role_events_rule_read_unit.py` with the assertions in 4.2, parametrized over both modules, plus the three version-prefix assertions.
   - Remove `test_pipeline_mgmt_role_no_new_events_actions` and `SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS` from `tests/test_cloudwatch_logs_arn_form_unit.py`.
   - Update the three version pins in `CONSUMING_TEMPLATE_VERSIONS` (`tests/test_cloudwatch_logs_arn_form_unit.py`) and `EXPECTED_VERSIONS` (`tests/test_consuming_templates_artifacts_params_unit.py`).
   - Run the full suite in `.venv` (`pytest tests/`), including cfn-lint, and confirm it passes with no new warnings and that each new test runs in under 1 second.
5. **Documentation.** Update the three READMEs as listed in Section 5 (action lists, role descriptions, version headers), preserving blockquotes.
6. **Changelog.** Under `## v0.0.48 (unreleased)`:
   - A `### Fixed` entry: **Pipeline and Storage Management Roles: EventBridge rule read access**, with `[Spec: 0-0-48-pipeline-mgmt-role-missing-events](.kiro/specs/0-0-48-pipeline-mgmt-role-missing-events/)` and `addresses [#13]` (the `events:` part; the `logs:DescribeLogGroups` part is covered by the #12 entry). One sentence: the roles lacked `events:ListTargetsByRule` and `events:ListTagsForResource`, so CloudFormation Early Validation skipped the name conflict check for `AWS::Events::Rule`; the actions are also used by the rule read and delete handlers (Decision 3 wording). Sub-items: `Modules: pipeline-mgmt-role.yml, storage-mgmt-role.yml`, `Account: prefix-based-infrastructure.yml v2.0.4`, `Service Role: template-service-role-pipeline.yml v0.0.21, template-service-role-storage.yml v0.0.6`, and the documentation changes.
   - An `### Update-Time Notes` item: sync the modules, then redeploy the prefix-based stack (or the deprecated service-role stacks). Pipeline stacks need no update. After the update, Early Validation reports real rule name conflicts at change set creation.
   - Do not edit the existing entries.
7. **Runtime verification** by the maintainer, after publishing to a test bucket, as listed in 4.3. It is the final task of the spec and does not block the code change.

**Alternatives considered:**
- **A separate read-only statement** (for example `ReadEventRulesByResourcePrefix`). Rejected. It would have the same resource and no condition, so it adds a Sid without adding isolation.
- **Add only `ListTargetsByRule`**, the action named in the error. Rejected. The read handler and the tagging contract both need `ListTagsForResource` (C3), and leaving it out risks a second `SKIPPED` cause.
- **`LogGroupsListAll` on `log-group:*`**, as the issue suggests. Rejected per the issue comment and sibling Decision 6.
- **Pipeline role only** (the issue's stated scope). Rejected by Decision 1.
- **Reuse the sibling's template versions.** Rejected by Decision 2.

## 7. Related improvements

| Item | Class (Include / Spin off / Note) | Rationale | Effort | Risk |
|------|-----------------------------------|-----------|--------|------|
| Same two actions in `storage-mgmt-role.yml` | Include (Decision 1) | Identical statement and gap. Same prefix-based stack rollout. | S | Low |
| Remove the sibling's events snapshot test | Include | It contradicts this fix by design. The new test file takes over the guard. | S | Low |
| Check CloudTrail for denied deletes (C9) | Note (Decision 3) | Only affects changelog wording, which avoids the claim. Optional for the maintainer. | S | Low |
| `${Prefix}-*` matching hyphenated longer prefixes | Note | Applies to every prefix-scoped statement. Not changed here. | — | — |
| AWS docs list `AWS::Logs::LogGroup` as unsupported for validation | Note | Contradicted by field evidence. No action. | — | — |

No spin-off issues.

## 8. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Admins redeploy from an unsynced module bucket and keep the old statements. | Update-Time Note. Runtime step 2 detects it. |
| Stacks with leftover rules from a failed earlier deploy now fail at change set creation. | Intended Early Validation behavior. Mentioned in the Update-Time Note. The error names the conflicting rule. |
| The sibling test is removed while the sibling spec is still open. | All sibling tasks are checked (`tasks.md` 0.1 to 8.5). The removal only drops a guard whose requirement (R2.5) was scoped to that spec. The new test pins the statement exactly. |
| Version pins and README headers are changed again in the same release. | All pins are listed in Section 3 (two test files, three README headers). The full suite catches any missed test pin. |
| The release notes list two versions of the same templates (v2.0.3 in the #12 entry, v2.0.4 here). | Expected under the changelog rule against editing entries. Precedent: v0.0.40. The latest version in the release is the one to deploy. |

## 9. Locked decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 (Q1 → A) | Apply the same two actions to `ManageEventRulesByResourcePrefix` in `storage-mgmt-role.yml`. `template-service-role-storage.yml` gets a version bump and its README an update. The new test covers both modules. | Identical statement and gap, same resource, same prefix-based stack update. The existing write grant shows that rule management is intended for that role. |
| 2 (Q2 → A) | Bump the consuming templates again: `prefix-based-infrastructure.yml` v2.0.4, `template-service-role-pipeline.yml` v0.0.21, `template-service-role-storage.yml` v0.0.6. Update the test pins and README headers. | `.kiro/steering/template-version-control.md` requires a PATCH bump when PATCH > 0. The sibling's versions are already published to a test bucket with different module content. v0.0.40 is a precedent for two bumps in one release. |
| 3 (no question) | Describe the delete handler's need for `ListTargetsByRule` as a documented requirement, not as an observed failure, unless the maintainer confirms denied deletes in CloudTrail before release. | Not verified at runtime (C9). The fix is the same either way, and the changelog should state only what is known. |
| 4 (no question) | Runtime verification (4.3, steps 1 to 3) is the maintainer's final task after publishing to a test bucket, as in the sibling spec. | Needs a live account and a published module bucket. Read-only probes plus one change set that is deleted afterwards. |

## 10. Open questions and recommendations

No open questions.
