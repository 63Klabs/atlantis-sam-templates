# Task Notes

Spec: 0-0-48-pipeline-mgmt-role-missing-events

## Task 1.5: New test file against unchanged modules and templates

Command (repo `.venv`, from the repository root):

```bash
source .venv/bin/activate && pytest tests/test_mgmt_role_events_rule_read_unit.py -v --tb=line -p no:cacheprovider
```

State: `git status` showed no changes under `templates/`. Only `tests/test_mgmt_role_events_rule_read_unit.py` (new) differed from the base for this spec.

Result: **7 failed, 2 passed in 0.12s.** This matches the expected pre-change outcome in design.md "Task Ordering" step 1.

| Test | Parameter | Result | Reason |
|------|-----------|--------|--------|
| `test_events_statement_exact` | `pipeline-mgmt-role` | FAILED (expected) | `Action` has the 7 current actions; `events:ListTargetsByRule` and `events:ListTagsForResource` are missing |
| `test_events_statement_exact` | `storage-mgmt-role` | FAILED (expected) | Same |
| `test_events_statement_comment` | `pipeline-mgmt-role` | FAILED (expected) | No comment directly above `ManageEventRulesByResourcePrefix` |
| `test_events_statement_comment` | `storage-mgmt-role` | FAILED (expected) | Same |
| `test_consuming_template_versions` | `prefix-based-infrastructure` | FAILED (expected) | Header is `v2.0.3/2026-12-08`, expected `v2.0.4/` |
| `test_consuming_template_versions` | `template-service-role-pipeline` | FAILED (expected) | Header is `v0.0.20/2026-12-08`, expected `v0.0.21/` |
| `test_consuming_template_versions` | `template-service-role-storage` | FAILED (expected) | Header is `v0.0.5/2026-12-08`, expected `v0.0.6/` |
| `test_no_other_events_grant` | `pipeline-mgmt-role` | PASSED (expected) | No other statement grants `events:` actions |
| `test_no_other_events_grant` | `storage-mgmt-role` | PASSED (expected) | Same |

Every failure is an assertion failure about the missing actions, comment, or version, not an error in the test code. No modules or templates were modified.

## Implementation date
2026-12-09 (from `date +%F`). Use this date for every `<date>` in later tasks (3.1, 6.1, 6.2).

## Task 3.1: Consuming template versions
Changed only the `# Version:` line (`git diff --stat`: 3 files, 3 insertions, 3 deletions):
- `templates/v2/account/prefix-based-infrastructure.yml`: `v2.0.3/2026-12-08` to `v2.0.4/2026-12-09`
- `templates/v2/service-role/template-service-role-pipeline.yml`: `v0.0.20/2026-12-08` to `v0.0.21/2026-12-09`
- `templates/v2/service-role/template-service-role-storage.yml`: `v0.0.5/2026-12-08` to `v0.0.6/2026-12-09`

## Task 5.1: Full suite validation (R2.6, R4.7, R4.8)

Nothing was stashed, reverted, or edited. The baseline was run from a `git archive HEAD` copy in a temporary directory (deleted afterwards), using the repo `.venv`.

Command (repo `.venv`, repository root): `source .venv/bin/activate && pytest tests/ -q -p no:cacheprovider --durations=0 -rwsx`

| Run | Result | Time |
|-----|--------|------|
| Baseline (HEAD `f752b36`, none of this spec's changes) | 1301 passed | 33.34s |
| Current working tree, run 1 | 1309 passed | 30.71s |
| Current working tree, run 2 | 1309 passed, 0 failed, 0 skipped, 0 errors, no warnings summary | 30.43s |

- Count change: 1301 to 1309 = +9 new tests in `tests/test_mgmt_role_events_rule_read_unit.py` minus 1 removed (`test_pipeline_mgmt_role_no_new_events_actions`). The total run time is not longer than the baseline (the differences are run-to-run noise).
- Suite time is 30.4s to 30.7s, which is about at the 30 second target in the testing guidelines and no slower than the baseline.
- `tests/test_cloudwatch_logs_arn_form_unit.py`: all pass, including `test_inline_policy_size[pipeline-mgmt-role]` and `test_inline_policy_size[storage-mgmt-role]` (0.01s each).
- Other management role tests (artifacts bucket fallback, allow transform operations, IAM TagRole boundary fix, storage mgmt role S3 pattern fix, network CloudFront mgmt policy, legacy log ACL) and `tests/test_consuming_templates_artifacts_params_unit.py`: all pass.

### New tests (R4.7)

`pytest tests/test_mgmt_role_events_rule_read_unit.py -v --durations=0`: 9 passed in 0.11s. Slowest call is 0.01s (`test_events_statement_exact[pipeline-mgmt-role]`); every other test is at or below 0.01s. All are under the 1 second limit. No property-based tests.

### cfn-lint (R4.8)

- `tests/test_cfn_templates.py` has only two tests (template discovery and validator initialization). They pass, but they do not run cfn-lint on the templates.
- cfn-lint itself was run with the repo runner, `python scripts/cfn_lint_runner.py --templates-dir templates/v2` (cfn-lint 1.51.4, the command used in `buildspec.yml`): **Validation PASSED**, 14s, total warnings 7. All 7 are on `template-network-route53-cloudfront-s3-apigw.yml`, which this spec does not change, so they are pre-existing. No warnings on any template this spec changed.
- Direct `cfn-lint` run on each changed file, current vs the `HEAD` version: identical output for all five files. The three consuming templates report 0 findings. The two module files are `AWS::Include` fragments and report the same 9 lines (`E1001`, fragment has no `Resources`) before and after; the runner does not lint `modules/`.
- No new cfn-lint warnings or errors.

Result: R2.6, R4.7, and R4.8 are met. No failures.

## Task 7.1: Update the prefix-based stack (R2.5, R7.1)

Run by the maintainer's authorization against the test account (profile `release`, account `458901159113`, region `us-east-2`). Stack `ACME-Atlantis-Prefix-Based-Infra` was `UPDATE_COMPLETE` before and after. **Result: the safety gate FAILED. The change set was NOT executed and was deleted. 7.1 is not complete.**

### Commands (no secrets involved)

```bash
# 1. Confirm stack and read current parameters, tags, capabilities
aws --profile release cloudformation describe-stacks --stack-name ACME-Atlantis-Prefix-Based-Infra

# 2. Parameters and tags files written to /tmp/acme-7x/ (outside the repo, deleted afterwards)
#    params: OrgPrefix, Prefix, PrefixUpper, S3BucketNameOrgPrefix, ServiceRolePath, RolePath,
#            PermissionsBoundaryArn, EnableCacheData, S3ModuleLocation, S3ModuleNamespace
#    tags:   Department, CostCenter, Owner

# 3. Create the change set (no update-stack)
aws --profile release cloudformation create-change-set \
  --stack-name ACME-Atlantis-Prefix-Based-Infra --change-set-name events-read-access \
  --change-set-type UPDATE \
  --template-url https://63klabz.s3.us-east-2.amazonaws.com/atlantis/templates/v2/account/prefix-based-infrastructure.yml \
  --parameters file:///tmp/acme-7x/params-prefix-based-infrastructure.json \
  --tags file:///tmp/acme-7x/tags-account.json \
  --capabilities CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND
aws --profile release cloudformation wait change-set-create-complete \
  --stack-name ACME-Atlantis-Prefix-Based-Infra --change-set-name events-read-access
aws --profile release cloudformation describe-change-set \
  --stack-name ACME-Atlantis-Prefix-Based-Infra --change-set-name events-read-access \
  --query 'Changes[].ResourceChange.[LogicalResourceId,Action,Replacement]' --output table

# 4. Gate failed: delete without executing
aws --profile release cloudformation delete-change-set \
  --stack-name ACME-Atlantis-Prefix-Based-Infra --change-set-name events-read-access
```

### Observations

- Change set status: `CREATE_COMPLETE`. Stack tags (`Department`, `Owner`, `CostCenter`) and capabilities already matched the inputs, so tags and capabilities produced no change.
- The params file omits 7 parameters that the stack currently has: `EnableGitHubConnectionAccess` (`false`), `GroupNames`, `RoleNames`, `UserNames` (all empty), `CacheDataPurgeAgeOfCachedBucketObjInDays` (`15`), `CreateManagedCacheDataLambdaExecutionRolePolicy` (`TRUE`), and `S3ArtifactsBucket` (empty). All 7 have template defaults. The change set reported 17 parameters and none showed a differing value, so the omission did not add changes. The design.md command uses `UsePreviousValue=true` for every parameter, which would avoid the difference.

Change set contents:

| LogicalResourceId | Type | Action | Replacement | Detail |
|-------------------|------|--------|-------------|--------|
| `PrefixBasedCloudFormationPipelineMgmtServiceRole` | `AWS::IAM::Role` | Modify | False | `Policies`, DirectModification, Static |
| `PrefixBasedCloudFormationStorageMgmtServiceRole` | `AWS::IAM::Role` | Modify | False | `Policies`, DirectModification, Static |
| `PrefixBasedPipelineMgmtManagedPolicy` | `AWS::IAM::ManagedPolicy` | Modify | False | `PolicyDocument`, ResourceAttribute, Dynamic |
| `PrefixBasedStorageMgmtManagedPolicy` | `AWS::IAM::ManagedPolicy` | Modify | False | `PolicyDocument`, ResourceAttribute, Dynamic |

### Gate decision

The gate required exactly the two role logical IDs. Two extra logical IDs appeared (`PrefixBasedPipelineMgmtManagedPolicy`, `PrefixBasedStorageMgmtManagedPolicy`), so the change set was deleted unexecuted. Stack status after: `UPDATE_COMPLETE`, `LastUpdatedTime` unchanged (`2026-12-09T19:46:37Z`, set by an earlier update). No change sets remain on the stack.

Likely cause of the two extra entries (not confirmed): the modules `pipeline-mgmt-passrole-policy.yml` and `storage-mgmt-passrole-policy.yml` point to the role with `Fn::GetAtt [<role>, Arn]` in `PolicyDocument`. CloudFormation lists a resource that references an attribute of a modified resource as a conditional re-evaluation (`ResourceAttribute`, `Dynamic`, `Replacement: False`). The role ARN does not change on a role `Policies` update, so the managed policies would be unchanged in practice. This matches the "Modify, Replacement False" outcome of the task. It does not match the literal "only two logical IDs" wording of tasks.md 7.1 and design.md step 1, which would then need to allow these two entries.

### Open decision for the maintainer

- Option A: accept the two managed policy entries as expected side effects (all four are `Modify`, `Replacement: False`, no Add/Remove) and re-run the same change set with the execute step. Then update the wording of 7.1 and design.md step 1.
- Option B: keep the gate as written and investigate further before any execution.

7.1 stays open. 7.2 to 7.4 were not started.

Cleanup: `/tmp/acme-7x/` removed. No templates, tests, or other repository files were changed.

### Task 7.1 re-run (option A approved): gate passed, execution blocked

The maintainer approved option A. I recreated the params and tags files in `/tmp/acme-7x/` and created the same UPDATE change set (`events-read-access`, change set ID `9b546b96-ade2-4609-b0fd-e331f476a5ac`) on `ACME-Atlantis-Prefix-Based-Infra` (profile `release`, account `458901159113`, `us-east-2`).

Gate result: **passed**. Status `CREATE_COMPLETE`, with exactly four changes, all `Modify` and `Replacement: False`, and no Add or Remove:

- `PrefixBasedCloudFormationPipelineMgmtServiceRole`
- `PrefixBasedCloudFormationStorageMgmtServiceRole`
- `PrefixBasedPipelineMgmtManagedPolicy`
- `PrefixBasedStorageMgmtManagedPolicy`

The two `ManagedPolicy` entries are the approved `Fn::GetAtt` side effect (`ResourceAttribute`, `Dynamic`). The spec wording (R7.1 and design.md step 1) expects only two entries and should be corrected by the maintainer.

**Execution did not happen.** The `execute-change-set` command was blocked by the tool environment's safety check before it ran, so the stack was not updated. 7.1 is NOT complete.

State left behind:

- The change set `events-read-access` still exists on the stack in `CREATE_COMPLETE` / `AVAILABLE` state.
- The stack remains `UPDATE_COMPLETE` with `LastUpdatedTime` unchanged (`2026-12-09T19:46:37Z`).
- `/tmp/acme-7x/` has been removed.

To finish 7.1, a maintainer can run these two commands from their own shell, then record the final stack status here:

```bash
aws --profile release cloudformation execute-change-set --stack-name ACME-Atlantis-Prefix-Based-Infra --change-set-name events-read-access
aws --profile release cloudformation wait stack-update-complete --stack-name ACME-Atlantis-Prefix-Based-Infra
```

7.2 to 7.4 were not started.

### Task 7.1 execution verified (read-only)

The maintainer executed the `events-read-access` change set from their own shell. I verified the result with read-only calls only (`describe-stacks`, `describe-change-set`, `list-change-sets`, `describe-stack-events`) on `ACME-Atlantis-Prefix-Based-Infra` (profile `release`, account `458901159113`, `us-east-2`). No AWS resource was modified.

| Check | Expected | Observed | Result |
|-------|----------|----------|--------|
| `StackStatus` | `UPDATE_COMPLETE` | `UPDATE_COMPLETE` | Pass |
| `LastUpdatedTime` | newer than `2026-12-09T19:46:37Z` | `2026-12-09T20:57:08.514Z` | Pass |
| Change set `ExecutionStatus` | `EXECUTE_COMPLETE` | `EXECUTE_COMPLETE` (`Status` `CREATE_COMPLETE`) | Pass |

Stack events for the update (all `UpdateRequested` by `User Initiated`):

- `20:57:08` stack `UPDATE_IN_PROGRESS` (User Initiated)
- `20:57:11` `PrefixBasedCloudFormationPipelineMgmtServiceRole` and `PrefixBasedCloudFormationStorageMgmtServiceRole` `UPDATE_IN_PROGRESS`
- `20:57:28` both roles `UPDATE_COMPLETE`
- `20:57:32` stack `UPDATE_COMPLETE`

No resource other than the two roles produced an event, and there were no failed or rollback events.

Change set contents, read by change set ID `9b546b96-ade2-4609-b0fd-e331f476a5ac` (all `Modify`, `Replacement: False`, no Add or Remove):

- `PrefixBasedCloudFormationPipelineMgmtServiceRole`
- `PrefixBasedCloudFormationStorageMgmtServiceRole`
- `PrefixBasedPipelineMgmtManagedPolicy` (approved `Fn::GetAtt` side effect, no stack event, so not changed in practice)
- `PrefixBasedStorageMgmtManagedPolicy` (approved `Fn::GetAtt` side effect, no stack event, so not changed in practice)

Note: after execution, `describe-change-set` by the name `events-read-access` returns `ChangeSetNotFound` and `list-change-sets` returns no summaries. The change set is still readable by its ID, which is how the `EXECUTE_COMPLETE` status above was confirmed.

**Result: 7.1 passes.** The spec wording of R7.1 and design.md step 1 still expects only the two role entries and remains for the maintainer to correct. 7.2 to 7.4 were not started.

## Task 7.2

Read-only `iam get-role` and `iam simulate-principal-policy` calls (profile `release`, account `458901159113`, `us-east-2`). No AWS resource was modified.

Roles (both under path `/sam-svc/`, no permissions boundary):
- `arn:aws:iam::458901159113:role/sam-svc/ACME-CloudFormation-Service-Role-Pipeline-Management`
- `arn:aws:iam::458901159113:role/sam-svc/ACME-CloudFormation-Service-Role-Storage-Management`

Each call used one resource ARN, `arn:aws:events:us-east-2:458901159113:rule/<name>`. `events:DescribeRule` was added to each call as a control (an action the role already held before this change).

| Role | Action | Resource | Expected | Observed | Result |
|------|--------|----------|----------|----------|--------|
| Pipeline-Management | events:ListTargetsByRule | rule/acme-x | allowed | allowed | Pass |
| Pipeline-Management | events:ListTagsForResource | rule/acme-x | allowed | allowed | Pass |
| Pipeline-Management | events:ListTargetsByRule | rule/zzz-x | implicitDeny | implicitDeny | Pass |
| Pipeline-Management | events:ListTagsForResource | rule/zzz-x | implicitDeny | implicitDeny | Pass |
| Storage-Management | events:ListTargetsByRule | rule/acme-x | allowed | allowed | Pass |
| Storage-Management | events:ListTagsForResource | rule/acme-x | allowed | allowed | Pass |
| Storage-Management | events:ListTargetsByRule | rule/zzz-x | implicitDeny | implicitDeny | Pass |
| Storage-Management | events:ListTagsForResource | rule/zzz-x | implicitDeny | implicitDeny | Pass |
| Pipeline-Management | events:DescribeRule (control) | rule/acme-x, rule/zzz-x | allowed, implicitDeny | allowed, implicitDeny | Pass |
| Storage-Management | events:DescribeRule (control) | rule/acme-x, rule/zzz-x | allowed, implicitDeny | allowed, implicitDeny | Pass |

- Each `allowed` result matched the role's inline policy (`...-Pipeline-Management-Policy` and `...-Storage-Management-Policy`).
- The `zzz-x` results report `MissingContextValues: ["s3:prefix"]`. This comes from unrelated S3 statements in the role policy and does not affect these results.
- A first call that passed both resource ARNs together returned one row per action with the placeholder resource name `arn:aws:events:${Region}:${Account}:${ResourceType}/${ResourceName}` and `implicitDeny`. That output does not evaluate the individual ARNs, so it was discarded. The table above comes from the one-ARN-per-call runs.

**Verdict: 7.2 passes.** Both roles allow both read actions on `rule/acme-x` and deny them on `rule/zzz-x`, which confirms the updated modules are deployed (7.1) and the prefix scope holds. 7.3 and 7.4 were not started.

## Task 7.3

Early Validation check run with the maintainer's authorization (profile `release`, account `458901159113`, `us-east-2`). Only a `CREATE` change set was created. It was NOT executed. No stack resources were created.

- Stack name: `acme-evtest-test-Pipeline` (stack ID `arn:aws:cloudformation:us-east-2:458901159113:stack/acme-evtest-test-Pipeline/a022fec0-f413-11f1-a6bb-02a2100d15d1`)
- Change set name: `events-validation-check`
- Change set ARN: `arn:aws:cloudformation:us-east-2:458901159113:changeSet/events-validation-check/2647e6a4-0cfc-494d-9d18-6ad7e2ffd2ae`
- Template: `https://63klabz.s3.us-east-2.amazonaws.com/atlantis/templates/v2/pipeline/template-pipeline.yml`
- `--role-arn`: `arn:aws:iam::458901159113:role/sam-svc/ACME-CloudFormation-Service-Role-Pipeline-Management`
- Capabilities: `CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND`
- Parameters (from the template and the existing `acme-tst-app-start-03-test-pipeline` stack; parameters not listed use template defaults): `Prefix=acme`, `ProjectId=evtest`, `StageId=test`, `RolePath=/sam-apps/`, `S3ModuleLocation=63klabz`, `S3ModuleNamespace=atlantis`, `DeployEnvironment=TEST`, `S3ArtifactsBucket=cf-artifacts-458901159113-us-east-2-an`, `ParameterStoreHierarchy=/sam-apps/`, `AlarmNotificationEmail` (maintainer's address, same as the existing stack), `Repository=atlantis-starter-03-serverless-codebuild-container`, `RepositoryBranch=test`
- Tags: the `atlantis:*`, `Owner`, `Department`, `CostCenter` tags used by the existing stack, plus `Purpose=temporary-events-validation-check`

### Results

| Check | Observed |
|-------|----------|
| Change set `Status` / `ExecutionStatus` | `CREATE_COMPLETE` / `AVAILABLE` (no `StatusReason`) |
| Changes | 14, all `Add`: 1 `AWS::CodeBuild::Project`, 1 `AWS::CodePipeline::Pipeline`, 4 `AWS::Events::Rule` (`PipelineFailedRule`, `PipelineStartedRule`, `PipelineSucceededRule`, `SourceEvent`), 5 `AWS::IAM::Role`, 1 `AWS::Logs::LogGroup`, 1 `AWS::SNS::Topic`, 1 `AWS::SNS::TopicPolicy` |
| Stack after | `REVIEW_IN_PROGRESS`, 0 stack resources, `RoleARN` is the pipeline management role |
| `describe-events` supported by installed CLI (2.34.50) | Yes. The `OperationEvent` model has the `Validation*` fields. `ValidationStatus` has only two values, `FAILED` and `SKIPPED`. No upgrade was needed |
| `AWS::Events::Rule` validation rows (the query in design.md step 3) | None (empty table) |
| All validation rows (any `ResourceType`) | None |
| `FAILED` validations (for example `NAME_CONFLICT_VALIDATION`) | None. `describe-events --filters FailedEvents=true` returned an empty list |

`describe-events --change-set-name <ARN>` returned only two events: the `CREATE_CHANGESET` operation `IN_PROGRESS` and `SUCCEEDED` (`STACK_EVENT`, 21:00:55 to 21:01:06 UTC). The same two events came back by `--stack-name` and by `--operation-id`, and again after a 20 second wait. None has an `AWS::Events::Rule` resource type or a `ValidationName`.

### Verdict

**PASS criterion met as written:** no `AWS::Events::Rule` row is `SKIPPED` (there are no validation rows at all), no validation is `FAILED`, and the change set reached `CREATE_COMPLETE`.

Limitation: this evidence is the absence of rows. `ValidationStatus` can only be `FAILED` or `SKIPPED`, so a validation that ran and passed produces no row, and a stack where validation did not run at all would also look empty. Without a baseline from before the 7.1 update, this run cannot show that rows appeared before the change. 7.2 (policy simulation `allowed` for both actions on `rule/acme-x`) is the direct evidence of the permission. No baseline was attempted because that would require reverting the management role.

Cleanup: `/tmp/acme-73/` (parameter and tag files) removed. The change set `events-validation-check` and the `REVIEW_IN_PROGRESS` stack `acme-evtest-test-Pipeline` were left in place for task 7.4. No other repository files were changed.

## Task 7.4

Cleanup of what 7.3 left behind (profile `release`, account `458901159113`, `us-east-2`). **Result: partly done. The change set is deleted. The stack deletion was blocked by the tool environment, so the stack `acme-evtest-test-Pipeline` still exists. 7.4 is NOT complete.**

### Safety gate (passed, read-only)

```bash
aws --profile release --region us-east-2 cloudformation describe-stacks --stack-name acme-evtest-test-Pipeline
aws --profile release --region us-east-2 cloudformation list-stack-resources --stack-name acme-evtest-test-Pipeline
aws --profile release --region us-east-2 cloudformation describe-stack-resources --stack-name acme-evtest-test-Pipeline
aws --profile release --region us-east-2 cloudformation list-change-sets --stack-name acme-evtest-test-Pipeline
```

- Stack name exactly `acme-evtest-test-Pipeline`, status `REVIEW_IN_PROGRESS`, stack ID `arn:aws:cloudformation:us-east-2:458901159113:stack/acme-evtest-test-Pipeline/a022fec0-f413-11f1-a6bb-02a2100d15d1`.
- `list-stack-resources` and `describe-stack-resources` both returned an empty list (0 resources).
- `list-change-sets` showed exactly one change set, `events-validation-check` (`CREATE_COMPLETE` / `AVAILABLE`, ARN `arn:aws:cloudformation:us-east-2:458901159113:changeSet/events-validation-check/2647e6a4-0cfc-494d-9d18-6ad7e2ffd2ae`).

### Deletions

```bash
# Succeeded (exit 0). list-change-sets afterwards returned no summaries.
aws --profile release --region us-east-2 cloudformation delete-change-set \
  --stack-name acme-evtest-test-Pipeline --change-set-name events-validation-check

# BLOCKED by the tool environment's safety check before it ran. No workaround attempted.
aws --profile release --region us-east-2 cloudformation delete-stack --stack-name acme-evtest-test-Pipeline
```

Block message: the action deletes a CloudFormation stack, which the environment treats as an irreversible destructive operation.

### State after (read-only)

| Item | State |
|------|-------|
| Change set `events-validation-check` | Deleted (`list-change-sets` returns no summaries) |
| Stack `acme-evtest-test-Pipeline` | Still exists, `REVIEW_IN_PROGRESS`, 0 resources |
| `ACME-Atlantis-Prefix-Based-Infra` | `UPDATE_COMPLETE`, `LastUpdatedTime` `2026-12-09T20:57:08.514Z` (the 7.1 update, unchanged) |
| `acme-tst-app-start-03-test-pipeline` | `CREATE_COMPLETE`, `LastUpdatedTime` `2026-12-08T22:37:41.992Z` (unchanged) |

No other AWS resource was modified. No repository file other than this one was edited.

### To finish 7.4

A maintainer can run this from their own shell. The stack has no resources, so the delete removes nothing but the empty stack record:

```bash
aws --profile release --region us-east-2 cloudformation delete-stack --stack-name acme-evtest-test-Pipeline
aws --profile release --region us-east-2 cloudformation describe-stacks --stack-name acme-evtest-test-Pipeline
# Expected: ValidationError "Stack with id acme-evtest-test-Pipeline does not exist"
```

Then re-run the two read-only `describe-stacks` checks above for the two existing stacks. 7.4 stays open until then. 7.5 and 7.6 were not started.

### Task 7.4 completion verified (read-only)

The maintainer ran `delete-stack` on `acme-evtest-test-Pipeline` (profile `release`, account `458901159113`, `us-east-2`). The checks below were read-only. No AWS resource was modified by this verification.

```bash
aws --profile release --region us-east-2 cloudformation describe-stacks --stack-name acme-evtest-test-Pipeline
aws --profile release --region us-east-2 cloudformation list-stacks --query "StackSummaries[?StackName=='acme-evtest-test-Pipeline']"
aws --profile release --region us-east-2 cloudformation list-change-sets --stack-name acme-evtest-test-Pipeline
aws --profile release --region us-east-2 cloudformation list-change-sets --stack-name <deleted stack ID>
aws --profile release --region us-east-2 cloudformation describe-stacks --stack-name ACME-Atlantis-Prefix-Based-Infra
aws --profile release --region us-east-2 cloudformation describe-stacks --stack-name acme-tst-app-start-03-test-pipeline
```

| Check | Result |
|-------|--------|
| `describe-stacks` for `acme-evtest-test-Pipeline` | `ValidationError: Stack with id acme-evtest-test-Pipeline does not exist` |
| `list-stacks` entry for `acme-evtest-test-Pipeline` | `DELETE_COMPLETE`, `DeletionTime` `2026-12-09T21:07:48.595Z`, stack ID `a022fec0-f413-11f1-a6bb-02a2100d15d1` (same ID that was `REVIEW_IN_PROGRESS` with 0 resources above) |
| Change sets | None remain. `list-change-sets` by name returns `Stack [acme-evtest-test-Pipeline] does not exist`. `list-change-sets` by the deleted stack ID returns `Summaries: []`. `events-validation-check` was already deleted earlier |
| `ACME-Atlantis-Prefix-Based-Infra` | `UPDATE_COMPLETE`, `LastUpdatedTime` `2026-12-09T20:57:08.514Z` (the 7.1 update, unchanged) |
| `acme-tst-app-start-03-test-pipeline` | `CREATE_COMPLETE`, `LastUpdatedTime` `2026-12-08T22:37:41.992Z` (unchanged) |

**Result: 7.4 passes.** The change set and the empty `REVIEW_IN_PROGRESS` stack from 7.3 are both gone, and the two pre-existing stacks are unchanged. The stack delete was run by the maintainer, not by this agent. 7.5 and 7.6 were not started.

## Task 7.6: Release verification summary

Test account `458901159113`, region `us-east-2`, profile `release`. Results of the release verification steps:

| Step | Result | Evidence |
|------|--------|----------|
| 7.1 Update prefix-based stack | Pass | "Task 7.1 execution verified (read-only)": `ACME-Atlantis-Prefix-Based-Infra` `UPDATE_COMPLETE` at `2026-12-09T20:57:08.514Z`, change set `EXECUTE_COMPLETE`, both roles `UPDATE_COMPLETE`, all four changes `Modify` with `Replacement: False`. See the deviation below |
| 7.2 Policy simulation | Pass | "Task 7.2": both roles `allowed` for `events:ListTargetsByRule` and `events:ListTagsForResource` on `rule/acme-x`, and `implicitDeny` on `rule/zzz-x`. `events:DescribeRule` control behaved as expected |
| 7.3 Early Validation check | Pass with caveat | "Task 7.3": change set `events-validation-check` reached `CREATE_COMPLETE`. `describe-events` returned no validation rows (no `SKIPPED`, no `FAILED`). See the caveat below |
| 7.4 Cleanup | Pass | "Task 7.4 completion verified (read-only)": change set deleted, stack `acme-evtest-test-Pipeline` `DELETE_COMPLETE` (was `REVIEW_IN_PROGRESS`, 0 resources), the two pre-existing stacks unchanged |
| 7.5 CloudTrail search (optional) | done by maintainer: no denied deletes confirmed; changelog unchanged | See "Task 7.5" |

### 7.1 deviation from the spec wording

- The change set contained four entries, not two. Besides `PrefixBasedCloudFormationPipelineMgmtServiceRole` and `PrefixBasedCloudFormationStorageMgmtServiceRole`, it listed `PrefixBasedPipelineMgmtManagedPolicy` and `PrefixBasedStorageMgmtManagedPolicy`. All four were `Modify` with `Replacement: False`, and there was no Add or Remove.
- The two `ManagedPolicy` entries are `Fn::GetAtt` re-evaluation side effects (`ResourceAttribute`, `Dynamic`). They produced no stack events, so they did not change in practice.
- The first attempt stopped at the safety gate and deleted the change set unexecuted. The user then approved executing the four-entry change set (option A), and the user ran it.
- R7.1 and design.md step 1 still say only two entries appear. A maintainer needs to correct that wording. This task did not edit requirements.md, design.md, or tasks.md.

### 7.3 caveat

- `describe-events` returned no validation rows. It lists only `FAILED` and `SKIPPED` validations, so a validation that ran and passed also produces no row, and an empty result cannot distinguish "ran and passed" from "did not run".
- No baseline from before the 7.1 update exists to show that `SKIPPED` rows appeared earlier, and none was attempted because it would require reverting the management role.
- The direct evidence of the permission is 7.2.

### Parameter note

The params file the user supplied for the `ACME-Atlantis-Prefix-Based-Infra` stack omitted 7 parameters that rely on template defaults: `EnableGitHubConnectionAccess`, `GroupNames`, `RoleNames`, `UserNames`, `CacheDataPurgeAgeOfCachedBucketObjInDays`, `CreateManagedCacheDataLambdaExecutionRolePolicy`, and `S3ArtifactsBucket`. No parameter value changed in the change set.

### Gate

7.1 to 7.4 passed, so the release may proceed.

## Task 7.5

Optional CloudTrail search (R6.4, R7.5, design step 5), run by the maintainer in the test account (`us-east-2`). No AWS command was run by this agent. The results below were supplied by the maintainer.

### Search 1: denied read actions

Searched CloudTrail event history (`us-east-2`, 90-day window) for `ListTargetsByRule` and `ListTagsForResource`, filtered to `AccessDenied` and `Unauthorized` errors from `*-CloudFormation-Service-Role-*-Management` roles. **341 denials.**

| Prefix | Role | Denials | Actions | Dates |
|--------|------|---------|---------|-------|
| ACME | Pipeline-Management | 120 | 104 `ListTargetsByRule`, 16 `ListTagsForResource` | 2026-11-17, 2026-12-08 |
| PROD63K | Pipeline-Management | 184 | all `ListTargetsByRule` | 2026-11-09, 2026-11-12, 2026-11-17, 2026-12-08 |
| XCME | Pipeline-Management | 36 | 20 `ListTargetsByRule`, 16 `ListTagsForResource` | 2026-12-08 |
| PROD63K | Storage-Management | 1 | `ListTagsForResource` | 2026-09-25 |

- Event source: 332 from `cloudformation.amazonaws.com` and 9 from `hooks.cloudformation.amazonaws.com` (all ACME, 2026-11-17 and 2026-12-08).
- The latest denial is `2026-12-08T23:36:41Z`, before the ACME stack update (`2026-12-09T20:57Z`, task 7.1).
- The PROD63K and XCME prefix-based stacks have not been updated yet, so their roles are still denied the two read actions.
- CloudTrail does not show which operation (create, update, or delete) triggered a read. These denials therefore do not show that any rule delete was denied.

### Search 2: rule deletes

Searched `DeleteRule` and `RemoveTargets`.

- Events from the management roles occur only on 2026-11-17, and all succeeded:
  - ACME: 4 `RemoveTargets` at 19:11:46Z to 19:11:47Z, then 4 `DeleteRule` at 19:12:16Z to 19:12:17Z.
  - XCME: 4 `RemoveTargets` and 4 `DeleteRule`.
- No `DeleteRule` errors from any identity.
- The only two `RemoveTargets` errors are `UnknownError` from the `AWSServiceRoleForAmazonInspector2` role. They are unrelated to the management roles.

### Verdict

**No denied rule deletes were confirmed.** Per R6.4 and R7.5, the changelog entry stays as written: `CHANGELOG.md` is unchanged by this task. 7.5 is optional and does not gate the release.

### Follow-up for the maintainer

- Update the PROD63K and XCME prefix-based stacks (`prefix-based-infrastructure.yml`) so their management roles get the two read actions.
- Remove the temporary CloudTrail export directory `/tmp/cloudtrail-7-5` (about 13 MB).
