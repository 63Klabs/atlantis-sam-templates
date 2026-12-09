# Task Notes

## Task 1.6: Run new tests against unchanged code

Command (repo `.venv`, run from the repository root, templates unmodified):

```bash
.venv/bin/python -m pytest tests/test_codebuild_crud_batchgetprojects_unit.py -v --tb=no
```

Environment: Python 3.12.3, pytest 9.0.3.

Result: **18 failed, 13 passed in 0.36s**. This matches the expected outcome. No test changes were needed and no templates were modified.

### Verbose summary

```text
PASSED  test_preserved_statements_unchanged[CodeBuildCreateWithTagMatch]
PASSED  test_preserved_statements_unchanged[CodeBuildManageWithTagMatch]
PASSED  test_preserved_statements_unchanged[CodeBuildTagOperations]
PASSED  test_preserved_statements_unchanged[DenyCodeBuildTagTampering]
PASSED  test_preserved_statements_unchanged[LogGroupCRUDForCodeBuild]
PASSED  test_manage_statement_keeps_batchgetprojects
PASSED  test_policy_properties_unchanged
FAILED  test_new_statement_exists_once
FAILED  test_new_statement_effect_action_no_condition
FAILED  test_new_statement_resource_exact
FAILED  test_new_statement_resource_renders
FAILED  test_new_statement_position
FAILED  test_only_one_statement_added
PASSED  test_no_unconditioned_wide_batchgetprojects
FAILED  test_new_statement_has_no_logs_text
FAILED  test_header_states_tag_dependency
FAILED  test_new_statement_comment_warns_against_wildcard
PASSED  test_module_is_resource_body_only
PASSED  test_module_has_no_shorthand_tags
PASSED  test_policy_resource_ids_exist
FAILED  test_template_has_no_projectpipeline_text
FAILED  test_policy_export_names[CodeBuildCrud]
FAILED  test_policy_export_names[CognitoCrud]
FAILED  test_policy_export_names[SecretsReadDeployment]
FAILED  test_policy_export_names[SecretsReadApplication]
FAILED  test_policy_export_names[SecretsReadPrefix]
FAILED  test_name_outputs_equal_module_policy_names[CodeBuildCrudPolicyName]
FAILED  test_name_outputs_equal_module_policy_names[CognitoCrudPolicyName]
FAILED  test_orgprefix_description_names_real_policy
PASSED  test_module_policy_names_unchanged[codebuild-crud.yml]
PASSED  test_module_policy_names_unchanged[cognito-crud.yml]
======================== 18 failed, 13 passed in 0.36s =========================
```

(All test names are in `tests/test_codebuild_crud_batchgetprojects_unit.py`.)

### Failure reasons (all expected)

- New-statement tests (`test_new_statement_*`, `test_only_one_statement_added`): no statement with Sid `CodeBuildReadOwnDeploymentByName` exists yet.
- `test_header_states_tag_dependency`: the module header does not mention `atlantis:ApplicationDeploymentId`.
- `test_template_has_no_projectpipeline_text`, `test_policy_export_names[*]`, `test_name_outputs_equal_module_policy_names[*]`, `test_orgprefix_description_names_real_policy`: the account template still uses the `ProjectPipeline-` names.

### Notes

- `test_policy_resource_ids_exist` (account template: the logical IDs referenced by the policy outputs exist) is not listed in the design table. It passes on the current code and is kept.
- `test_no_unconditioned_wide_batchgetprojects` passes on the current code, as expected.

## Task 2.3: Run module tests after the module change (2.1, 2.2)

Command (repo `.venv`, run from the repository root):

```bash
source .venv/bin/activate && python -m pytest tests/test_codebuild_crud_batchgetprojects_unit.py -v --tb=short
```

Result for the whole file: **9 failed, 22 passed in 0.39s**. No templates or tests were modified in this task.

### Module tests: all pass (22 of 22)

- `test_preserved_statements_unchanged[...]` (5 statements)
- `test_manage_statement_keeps_batchgetprojects`, `test_policy_properties_unchanged`
- `test_new_statement_exists_once`, `test_new_statement_effect_action_no_condition`, `test_new_statement_resource_exact`, `test_new_statement_resource_renders`, `test_new_statement_position`, `test_only_one_statement_added`
- `test_no_unconditioned_wide_batchgetprojects`, `test_new_statement_has_no_logs_text`
- `test_header_states_tag_dependency`, `test_new_statement_comment_warns_against_wildcard`
- `test_module_is_resource_body_only`, `test_module_has_no_shorthand_tags`
- `test_policy_resource_ids_exist`, `test_module_policy_names_unchanged[codebuild-crud.yml]`, `test_module_policy_names_unchanged[cognito-crud.yml]`

Compared with Task 1.6, the 9 module tests that failed before (new statement tests and the header test) now pass.

### Account template tests: 9 still fail (expected, fixed by task 3.1)

The account template `account-wide-infrastructure.yml` has not been changed yet. Each failure shows the old `ProjectPipeline-` name where `ManagedPolicyForPipeline-` is expected:

- `test_template_has_no_projectpipeline_text`
- `test_policy_export_names[CodeBuildCrud | CognitoCrud | SecretsReadDeployment | SecretsReadApplication | SecretsReadPrefix]`
- `test_name_outputs_equal_module_policy_names[CodeBuildCrudPolicyName | CognitoCrudPolicyName]`
- `test_orgprefix_description_names_real_policy`

### Conclusion

All module tests pass. Task 2.3 is satisfied. The 9 account template failures are not module failures and are expected until task 3.1 runs; task 5.1 reruns the whole file.

## Task 5.2: Run the full suite (R5.10)

Command (repo `.venv`, run from the repository root):

```bash
source .venv/bin/activate && pytest tests/ -q -p no:cacheprovider
```

Environment: Python 3.12.3, pytest 9.0.3, 24 CPUs.

Result: **1301 passed, 0 failed in 46.9s** (two runs: 46.92s and 45.94s; wall clock about 47s).

### Pass/fail: R5.10 first clause is met

All tests pass, including the three files named in the task:

| File | Result | Time (run alone) |
|------|--------|------------------|
| `tests/test_cfn_templates.py` | 2 passed | 0.09s |
| `tests/test_cloudwatch_logs_arn_form_unit.py` | 173 passed | 1.34s |
| `tests/test_secrets_read_managed_policy_unit.py` | 97 passed | 0.15s |
| `tests/test_codebuild_crud_batchgetprojects_unit.py` (this spec) | 31 passed | 0.35s |

`test_cfn_templates.py` only checks template discovery and validator initialization (2 tests). It does not lint every template. As an extra check, `cfn-lint templates/v2/account/account-wide-infrastructure.yml` reports no findings. `cfn-lint` on `modules/pipeline-policies/codebuild-crud.yml` reports E1001 because modules are resource-body fragments with no `Resources` key. That is the same for every module and is expected.

### Duration: R5.10 "under 30 seconds" is NOT met (about 47s)

Cause: `tests/test_network_template_property.py` alone takes **27.8s** (28 tests; six tests at about 3.4s each plus about 0.7s each for many others, all Hypothesis-based). Everything else in the suite takes roughly 19s combined.

This is not caused by this spec:
- `tests/test_network_template_property.py` is not modified in the working tree. Its last commit is `abbcb07` (0-0-44-cloudfront-log-prefix-identity).
- It tests `template-network-route53-cloudfront-s3-apigw.yml`. This spec changes only `templates/v2/modules/pipeline-policies/codebuild-crud.yml`, `templates/v2/account/account-wide-infrastructure.yml`, and test files.
- This spec's own tests add about 0.35s.

No fix was made, because the slow file is outside this spec's files. Options for the user: reduce Hypothesis `max_examples`/disable the per-test deadline cost in `test_network_template_property.py` (the testing guidelines ask for 10-20 iterations); run it with `pytest -n auto` if `pytest-xdist` is added; or relax the 30s wording in R5.10. No changes made to tests, templates, or git state.

### Task 5.2 rerun (confirmation)

Same command with `time pytest tests/ -q`: **1301 passed in 47.70s** (wall clock 48.0s). The result and the conclusion above are unchanged: all tests pass, and the under-30-seconds clause of R5.10 is not met because of `tests/test_network_template_property.py` (about 28s), which is outside this spec. No files other than this note were changed.

### Task 5.2 follow-up: reduce Hypothesis `max_examples` (user-approved)

Change made (only file edited besides this note): `tests/test_network_template_property.py`. Six `@settings(max_examples=100)` decorators were lowered to `max_examples=20`. The `deadline=None` on `test_path_validation_rejects_invalid_formats` was kept. Test logic and assertions are unchanged. The tests changed are `test_default_static_origin_path`, `test_default_api_origin_path`, `test_custom_static_origin_path_passthrough`, `test_custom_api_origin_path_passthrough`, `test_path_validation_rejects_invalid_formats`, and `test_backward_compatibility`. All other tests in the file were already at `max_examples=20`. No other file in `tests/` uses Hypothesis.

Command: `source .venv/bin/activate && time pytest tests/ -q -p no:cacheprovider --durations=10`

Result: **1301 passed, 0 failed in 31.66s** (wall clock 32.09s). This is down from about 47s, but **R5.10 "under 30 seconds" is still NOT met** (about 1.7s over).

Where the time goes now (summed per file from `--durations=0`):

| File | Time |
|------|------|
| `tests/test_network_template_property.py` | 11.9s (28 tests, about 0.7s each; run alone 11.6s) |
| `tests/test_network_template_unit.py` | 9.7s (many small tests; per-test setup of about 0.05s) |
| `tests/test_pipeline_notifications_unit.py` | 3.7s (setup about 0.07s per test) |
| `tests/test_cloudwatch_logs_arn_form_unit.py` | 1.2s |
| all other files | under 1s each |

Slowest individual tests (`--durations=10`) are all in `test_network_template_property.py` at 0.70-0.74s each. Every Hypothesis test now takes about 0.7s even with 20 examples, so the cost is probably per-test or per-example fixed work (likely loading the network template YAML; not profiled), not the example count alone. Lowering `max_examples` below 20 would save little and the guideline floor is 10. The next slowest tests outside that file are `tests/test_cloudwatch_logs_arn_form_unit.py::test_all_template_files_load_and_iterate` (0.33s) and many 0.05-0.07s setup calls in `test_pipeline_notifications_unit.py` and `test_network_template_unit.py`. These are not Hypothesis settings and were not changed.

Options to get under 30s (not done, need a decision): cache the parsed network template in a module-scoped fixture or `functools.lru_cache` in `test_network_template_property.py` and `test_network_template_unit.py` (the per-test cost looks like template parsing, but this was not profiled); set the Hypothesis tests to `max_examples=10`; add `pytest-xdist` and run `-n auto`; or relax the R5.10 wording.

## Task 5.3: Review `git diff templates/ tests/` (R2.4, R3.5)

Commands (repository root): `git status --short`, `git diff --stat`, `git diff templates/ tests/`, `git diff --numstat templates/ tests/`, `git diff --check templates/ tests/`.

Result: **the diff matches the design. No unexpected diffs. No fixes were needed and no files other than this note were changed.**

### Files changed under `templates/`: exactly two

| File | Numstat (added/removed) | Verdict |
|------|-------------------------|---------|
| `templates/v2/modules/pipeline-policies/codebuild-crud.yml` | 27 / 0 | As designed (below) |
| `templates/v2/account/account-wide-infrastructure.yml` | 9 / 9 | As designed (below) |

No other template or module changed (`git status` for `templates/` lists only these two). `git diff --check` reports no whitespace problems.

### Module diff (`codebuild-crud.yml`): additions only, nothing removed or modified (R2.4)

- Header: 5 added comment lines (one `#` separator plus a 4-line note on the `atlantis:ApplicationDeploymentId` tag dependency and the `<Prefix>-<ProjectId>-<StageId>-*` project-name dependency).
- One banner: the "CodeBuild Project - Read by name" comment block, placed before the existing "Update, Delete, Read" banner.
- One statement: `CodeBuildReadOwnDeploymentByName`, `Effect: Allow`, `Action: codebuild:BatchGetProjects`, no `Condition`, `Resource` is `arn:aws:codebuild:${AWS::Region}:${AWS::AccountId}:project/${!aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*` in long-form `Fn::Sub` with the `${!...}` escape.
- Every existing statement, including `BatchGetProjects` in `CodeBuildManageWithTagMatch`, is untouched (0 lines removed).

### Account template diff: the nine lines in design.md "Account Template Design" (R3.5)

Nine lines removed and nine added, one-for-one with the design table:

1. Header `# Version: v2.1.0/2026-11-12` to `v2.1.0/2026-12-08`.
2. `OrgPrefix` description example `ACME-ProjectPipeline-CodeBuildCrud` to `ACME-ManagedPolicyForPipeline-CodeBuildCrud`.
3. `CodeBuildCrudPolicyArn` export name.
4. `CodeBuildCrudPolicyName` value.
5. `CognitoCrudPolicyArn` export name.
6. `CognitoCrudPolicyName` value.
7. `SecretsReadDeploymentPolicyArn` export name.
8. `SecretsReadApplicationPolicyArn` export name.
9. `SecretsReadPrefixPolicyArn` export name.

Version stays `v2.1.0` (date only). No parameter, resource, condition, or other output changed.

### Test diffs (all expected)

- `tests/test_codebuild_crud_batchgetprojects_unit.py`: new file (untracked).
- `tests/test_network_template_property.py`: 6 lines, `max_examples` 100 to 20 (the user-approved R5.10 change). `deadline=None` kept.
- `tests/test_secrets_read_managed_policy_unit.py`: 9 added / 5 removed. Only the existing-content constants and export-name assertion changed from `-ProjectPipeline-` to `-ManagedPolicyForPipeline-`, a comment explaining the rename, and the test `test_existing_export_names_unchanged` renamed to `test_existing_export_names` with a docstring. Required because the export names were deliberately renamed (R3.1). No assertion was weakened.

### Observation outside `templates/` and `tests/` (not part of this spec)

`git status` also shows `.kiro/specs/0-0-48-cloudwatch-logs-iam-action-changes-from-aws/tasks.md` modified (tasks 8.1 to 8.5 changed from `[~]` to `[x]`) and an untracked `.kiro/specs/0-0-48-pipeline-mgmt-role-missing-events/`. Neither belongs to this spec and neither was touched here. Keep them out of the commit for this spec if they are unrelated.

## Task 6.4: Documentation verification (R6.10, R6.11)
- `grep -n "ProjectPipeline-" docs/templates/v2/account/*.md` returns matches only in `account-wide-infrastructure-README.md`: line 723 (the `Note:` that replaces the old `*PolicyName` note, as required by 6.9), lines 938 to 944 (the old-name column of the migration table), and line 949 (the `list-imports` example in the migration blockquote). `README.md` and the other account docs have no matches (R6.10 met).
- Anchor: the heading `## Migration from v0.0.47 names` (line 932) exists exactly once. GitHub slug rules (lowercase, drop periods, spaces to hyphens) give `#migration-from-v0047-names`, which matches the link at line 723. The earlier `### Migration` heading (line 79) has a different slug, so there is no collision.
- Prose wrapping: every added or changed prose paragraph in both docs (`git diff -U0`) is a single line. The only non-table, non-list, non-quote added lines without sentence-ending punctuation are the `**Version:**` header field and two `**Key Configuration:**` labels, which are not paragraphs. Table rows, list items, and the code fence stay as written (R6.11 met).
- Existing blockquotes: all preserved except the `*PolicyName` note replaced under 6.6.
- Defects found: none. No edits made to either doc.

## Task 7.1: Old exports have no importers before the update (R8.5)

Release verification step 1 (design.md "Release Verification Design"). Read-only: only `aws cloudformation list-exports` and `aws cloudformation list-imports` were run, all with `--profile release`. No stack, change set, or resource was created, updated, or deleted.

### Environment

| Item | Value |
|------|-------|
| AWS profile | `release` (only profile used) |
| Account ID | `458901159113` (`aws sts get-caller-identity --profile release`; role `AWSReservedSSO_PowerUserAccess_2b266af9239c214d/chad-dev`) |
| Region | `us-east-2` (`aws configure get region --profile release`) |
| OrgPrefix | `RELEASE63K` (resolved from `list-exports`) |
| Account-wide stack | `RELEASE63K-Atlantis-Account-Wide-Infra` (exporting stack of all five exports) |

### Old exports exist (`list-exports`)

Command: `aws cloudformation list-exports --profile release --region us-east-2 --query "Exports[?contains(Name, 'ProjectPipeline-') || contains(Name, 'ManagedPolicyForPipeline-')].[Name,ExportingStackId]" --output text`

All five old `-ProjectPipeline-` exports exist, all exported by `RELEASE63K-Atlantis-Account-Wide-Infra`. No `-ManagedPolicyForPipeline-` exports exist yet, as expected before the update.

```text
RELEASE63K-ProjectPipeline-CodeBuildCrud-Arn
RELEASE63K-ProjectPipeline-CognitoCrud-Arn
RELEASE63K-ProjectPipeline-SecretsReadApplication-Arn
RELEASE63K-ProjectPipeline-SecretsReadDeployment-Arn
RELEASE63K-ProjectPipeline-SecretsReadPrefix-Arn
```

### `list-imports` loop

Command (run with `--profile release --region us-east-2` added):

```bash
for p in CodeBuildCrud CognitoCrud SecretsReadDeployment SecretsReadApplication SecretsReadPrefix; do
  echo "== RELEASE63K-ProjectPipeline-$p-Arn"
  aws cloudformation list-imports --profile release --region us-east-2 --export-name "RELEASE63K-ProjectPipeline-$p-Arn" 2>&1
done
```

| Export | Result | Importer |
|--------|--------|----------|
| `RELEASE63K-ProjectPipeline-CodeBuildCrud-Arn` | ValidationError: "is not imported by any stack" | None |
| `RELEASE63K-ProjectPipeline-CognitoCrud-Arn` | ValidationError: "is not imported by any stack" | None |
| `RELEASE63K-ProjectPipeline-SecretsReadDeployment-Arn` | ValidationError: "is not imported by any stack" | None |
| `RELEASE63K-ProjectPipeline-SecretsReadApplication-Arn` | ValidationError: "is not imported by any stack" | None |
| `RELEASE63K-ProjectPipeline-SecretsReadPrefix-Arn` | ValidationError: "is not imported by any stack" | None |

Raw output (each export printed the same message with its own name; exit code 254 from the CLI):

```text
aws: [ERROR]: An error occurred (ValidationError) when calling the ListImports operation: Export 'RELEASE63K-ProjectPipeline-<Policy>-Arn' is not imported by any stack.
```

### Result

**Pass.** All five old exports exist and none is imported by any stack, so renaming them in the account-wide stack update will not be blocked by an importer. The procedure may continue to the next step. The scope of this check is account `458901159113` in `us-east-2` only; other accounts and regions need their own check.

## Task 7.2: Reproduction with the old policy in place (R8.3, R8.6)

Release verification step 2 (design.md "Release Verification Design"). Every AWS CLI call used `--profile release` and `AWS_REGION=us-east-2` (account `458901159113`). No IAM role, policy, or boundary was modified, and no stack other than the two named test stacks was touched. The account-wide stack was not updated; the old policy was in place for the whole task (see Part B).

### Inputs

| Item | Value |
|------|-------|
| CloudFormation role | `acme-Worker-tst-app-start-03-test-CloudFormationSvcRole`, ARN `arn:aws:iam::458901159113:role/sam-apps/acme-Worker-tst-app-start-03-test-CloudFormationSvcRole` (Path `/sam-apps/`, no permissions boundary) |
| `DEPLOY_ID` | `acme-tst-app-start-03-test`. Matches the role's `atlantis:ApplicationDeploymentId` tag (`aws iam list-role-tags`) |
| CodeBuild role | `acme-Worker-tst-app-start-03-test-CodeBuildServiceRole`. The user supplied it as a name; `aws iam get-role` resolves it to `arn:aws:iam::458901159113:role/sam-apps/acme-Worker-tst-app-start-03-test-CodeBuildServiceRole` (Path `/sam-apps/`) |
| Template | `/tmp/batchget-test.yml` (existed; one `AWS::CodeBuild::Project` `${DeployId}-Test`, `NO_SOURCE`, `aws/codebuild/amazonlinux-x86_64-standard:5.0`, tag `atlantis:ApplicationDeploymentId`) |

### Part A: Clean up the earlier test stack `acme-tst-app-start-03-test-batchget-test`

State found: `ROLLBACK_FAILED`, reason `The following resource(s) failed to delete: [TestProject].` `RoleARN` was the CloudFormation role above. No change set remained (`list-change-sets` returned an empty list, since the `repro` change set had been executed).

FAILED events from `describe-stack-events` (oldest first):

1. `TestProject` `CREATE_FAILED` at 19:02:31Z: `User: arn:aws:sts::458901159113:assumed-role/acme-Worker-tst-app-start-03-test-CloudFormationSvcRole/AWSCloudFormation is not authorized to perform: iam:PassRole on resource: arn:aws:iam::458901159113:role/acme-Worker-tst-app-start-03-test-CodeBuildServiceRole because no identity-based policy allows the iam:PassRole action (Service: CodeBuild, Status Code: 400, ...HandlerErrorCode: InvalidRequest)`. The role ARN in this message has no `/sam-apps/` path.
2. `TestProject` `DELETE_FAILED` at 19:02:33Z (during rollback): `User: arn:aws:sts::458901159113:assumed-role/acme-Worker-tst-app-start-03-test-CloudFormationSvcRole/AWSCloudFormation is not authorized to perform: codebuild:BatchGetProjects on resource: arn:aws:codebuild:us-east-2:458901159113:project/acme-tst-app-start-03-test-Test because no identity-based policy allows the codebuild:BatchGetProjects action (Service: CodeBuild, Status Code: 400, ...HandlerErrorCode: InvalidRequest)`.
3. Stack `ROLLBACK_FAILED` at 19:02:34Z.

Clean-up commands and results:

- `aws cloudformation delete-stack --stack-name <stack>` ended in `DELETE_FAILED` (`failed to delete: [TestProject]`), as expected.
- `aws cloudformation delete-stack --stack-name <stack> --retain-resources TestProject` completed. `describe-stacks` then reports the stack does not exist, and `list-stacks` shows `acme-tst-app-start-03-test-batchget-test  DELETE_COMPLETE`.
- `aws codebuild batch-get-projects --names acme-tst-app-start-03-test-Test` returned `projects: []` and `projectsNotFound: ["acme-tst-app-start-03-test-Test"]`. The project never existed, so `retain-resources` retained nothing and no `delete-project` call was needed.

### Part B: Why `iam:PassRole` was denied (read-only)

| Check | Result |
|-------|--------|
| `get-role` on the CloudFormation role | Path `/sam-apps/`, `PermissionsBoundary: null`. No boundary, so no boundary document to read |
| `list-role-policies` | One inline policy, `CloudFormationRolePolicy` |
| `list-attached-role-policies` | One managed policy, `arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` |
| `CloudFormationRolePolicy` statement `IAMCRUDWorkerThisDeploymentOnly` | `iam:*` on `arn:aws:iam::458901159113:role/sam-apps/acme-Worker-tst-app-start-03-test-*`, `.../role/sam-apps/acme-tst-app-start-03-test-*`, and the matching `policy/sam-apps/` ARNs |
| `iam:PassRole` simulation (`simulate-principal-policy`), resource without path `role/acme-Worker-tst-app-start-03-test-CodeBuildServiceRole` | `implicitDeny` |
| `iam:PassRole` simulation, resource with path `role/sam-apps/acme-Worker-tst-app-start-03-test-CodeBuildServiceRole` | `allowed` |
| Deployed policy `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` default version `v1` | Statements: `CodeBuildCreateWithTagMatch`, `CodeBuildManageWithTagMatch` (`UpdateProject`, `DeleteProject`, `BatchGetProjects` with the tag-match condition, `Resource: *`), `CodeBuildTagOperations`, `LogGroupCRUDForCodeBuild`, `DenyCodeBuildTagTampering`. No `CodeBuildReadOwnDeploymentByName`, so the old policy is in place |

**Root cause of the PassRole denial:** the earlier test passed the CodeBuild role ARN without its `/sam-apps/` path (`arn:aws:iam::458901159113:role/acme-Worker-...-CodeBuildServiceRole`). The real role lives under `/sam-apps/`, and the `iam:*` grant only covers ARNs that contain that path. It was a test input error, not a missing permission, an older template, or a boundary. With the real ARN, PassRole is allowed, so no IAM change was needed.

### Part C: Reproduction on `acme-tst-app-start-03-test-batchget-test2`

Commands (key arguments): `create-change-set --stack-name acme-tst-app-start-03-test-batchget-test2 --change-set-name repro --change-set-type CREATE --template-body file:///tmp/batchget-test.yml --role-arn <CloudFormation role ARN> --parameters DeployId=acme-tst-app-start-03-test CodeBuildRoleArn=<CodeBuild role ARN with /sam-apps/ path>`, then `execute-change-set`.

| Step | Result |
|------|--------|
| Change set creation (`CREATE`, `--role-arn` the tagged CloudFormation role) | `CREATE_COMPLETE`, `StatusReason: null`, one change: `Add TestProject` |
| Change set execution | Stack `CREATE_COMPLETE`. `TestProject` went `CREATE_IN_PROGRESS`, `Resource creation Initiated`, `CREATE_COMPLETE` (19:40:45Z to 19:40:46Z). No FAILED event |
| `codebuild:BatchGetProjects` AccessDenied | **Did not occur** at change set creation or at execution (create) |

Clean-up of Part C: `delete-stack` completed (`DELETE_COMPLETE`, no `DELETE_FAILED` events, because the project carries the `atlantis:ApplicationDeploymentId` tag, so the tag-match `DeleteProject` and `BatchGetProjects` grants applied). The change set was removed with the stack. `batch-get-projects --names acme-tst-app-start-03-test-Test` returns it in `projectsNotFound`. `list-stacks` shows no remaining stack with `batchget` in its name other than `DELETE_COMPLETE` ones.

### Conclusion for R8.3

- **Create of a new project does not reproduce the denial.** With the old policy (v1) and a correctly pathed CodeBuild role ARN, change set creation and the create-time execution both succeeded. The `CreateProject` handler did not call `codebuild:BatchGetProjects` on the not-yet-existing project.
- **The denial was observed on the rollback delete.** In the first stack, after the create failed (PassRole, caused by the missing path), CloudFormation's delete of the never-created `TestProject` failed with `AccessDenied` for `codebuild:BatchGetProjects` on `project/acme-tst-app-start-03-test-Test`, because a project that does not exist has no tags and the old policy allows that action only under the tag condition. This is the failure mode the fix targets, seen on a delete after a failed create, not on a successful create. It is evidence from the first test stack, not a reproduction of the issue's exact scenario.
- This task does not establish whether a create-and-update or a pre-existing-resource scenario in issue #14 fails at change set creation or at execution; the design leaves that open (R7.1 stays neutral on it). Release verification step 6 (R8.2) still needs to run after the update to show the fixed policy lets a new project be added.
- Nothing from this task is left in the account: both test stacks are `DELETE_COMPLETE`, no test project exists, and no IAM resource was changed (R8.6).

## Task 7.4: Deployed policy statement is correct (R8.1)

Release verification step 4 (design.md "Release Verification Design"). Read-only: only `describe-stacks`, `list-change-sets`, `describe-stack-events`, `list-exports`, `iam get-policy`, and `iam get-policy-version` were run, all with `--profile release` and `AWS_REGION=us-east-2` (account `458901159113`). Nothing in the account was changed.

### Account-wide stack state after the update (task 7.3, run by the maintainer)
| Item | Value |
|------|-------|
| Stack | `RELEASE63K-Atlantis-Account-Wide-Infra` |
| `StackStatus` | `UPDATE_COMPLETE` |
| `LastUpdatedTime` | `2026-12-09T19:45:18.720Z` (previous update `2026-12-08T22:05:34Z`) |
| `list-change-sets` | Empty (the executed change set is no longer listed) |

Events for the last update (`describe-stack-events`): `UPDATE_IN_PROGRESS` 19:45:18Z, `CloudFormationCodeBuildPolicy` `UPDATE_IN_PROGRESS` 19:45:30Z, `UPDATE_COMPLETE` 19:45:47Z, stack `UPDATE_COMPLETE` 19:45:50Z. `CloudFormationCodeBuildPolicy` was the only resource updated.

### Deployed policy
| Item | Value |
|------|-------|
| Export `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud-Arn` | `arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` |
| Default version | `v2` (`IsDefaultVersion: true`), created `2026-12-09T19:45:31Z`. Task 7.2 saw `v1` as the default before the update |
| Document encoding | Returned as a parsed JSON object by the CLI; no URL decoding was needed (the check script decodes a string document if one is returned) |
| Statement Sids in order | `CodeBuildCreateWithTagMatch`, `CodeBuildReadOwnDeploymentByName`, `CodeBuildManageWithTagMatch`, `CodeBuildTagOperations`, `LogGroupCRUDForCodeBuild`, `DenyCodeBuildTagTampering` |

`CodeBuildReadOwnDeploymentByName` as deployed:

```json
{
  "Sid": "CodeBuildReadOwnDeploymentByName",
  "Effect": "Allow",
  "Action": ["codebuild:BatchGetProjects"],
  "Resource": ["arn:aws:codebuild:us-east-2:458901159113:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*"]
}
```

`CodeBuildManageWithTagMatch` as deployed (unchanged): `Effect: Allow`, `Action`: `codebuild:UpdateProject`, `codebuild:DeleteProject`, `codebuild:BatchGetProjects`, `Resource: *`, `Condition`: `StringEquals` `aws:ResourceTag/atlantis:ApplicationDeploymentId` = `${aws:PrincipalTag/atlantis:ApplicationDeploymentId}`.

### Checks
| Check | Result |
|-------|--------|
| `CodeBuildReadOwnDeploymentByName` appears exactly once | Pass (1) |
| `Effect` is `Allow` | Pass |
| `Action` is only `codebuild:BatchGetProjects` | Pass |
| No `Condition` | Pass |
| `Resource` equals `arn:aws:codebuild:us-east-2:458901159113:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*` (exact string match, one element) | Pass |
| No literal `${!` anywhere in the statement, policy variable present | Pass |
| `CodeBuildManageWithTagMatch` still contains `codebuild:BatchGetProjects` (with its tag-match `Condition`) | Pass |

### Verdict: PASS (R8.1)
The deployed default version `v2` of `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` contains the by-name statement with the unescaped `${aws:PrincipalTag/atlantis:ApplicationDeploymentId}` policy variable, and the tag-matched statement is unchanged.

## Task 7.5: Export and policy names after the update (R8.5)

Release verification step 5 (design.md "Release Verification Design"). Read-only: only `cloudformation list-exports`, `cloudformation describe-stacks`, and `iam get-policy` were run, all with `--profile release` and `AWS_REGION=us-east-2` (account `458901159113`). Nothing in the account was changed.

### Part 1: `list-exports`
`RolePath` stack parameter: `/sam-apps/`. All five exports come from stack `RELEASE63K-Atlantis-Account-Wide-Infra`.

| Export name | Value | Is a policy ARN |
|-------------|-------|-----------------|
| `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud-Arn` | `arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` | Yes |
| `RELEASE63K-ManagedPolicyForPipeline-CognitoCrud-Arn` | `arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-CognitoCrud` | Yes |
| `RELEASE63K-ManagedPolicyForPipeline-SecretsReadDeployment-Arn` | `arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-SecretsReadDeployment` | Yes |
| `RELEASE63K-ManagedPolicyForPipeline-SecretsReadApplication-Arn` | `arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-SecretsReadApplication` | Yes |
| `RELEASE63K-ManagedPolicyForPipeline-SecretsReadPrefix-Arn` | `arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-SecretsReadPrefix` | Yes |

Exports whose name contains `ProjectPipeline` (any prefix, whole region): 0. So there are no old-name exports for these five policies and no other `ProjectPipeline-` exports to report.

### Part 2: `*PolicyName` outputs
| Output | Value | Equals expected | Export |
|--------|-------|-----------------|--------|
| `CodeBuildCrudPolicyName` | `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` | Yes | None |
| `CognitoCrudPolicyName` | `RELEASE63K-ManagedPolicyForPipeline-CognitoCrud` | Yes | None |

The three `SecretsRead*PolicyName` outputs also have no `ExportName`.

`aws iam get-policy --policy-arn arn:aws:iam::458901159113:policy/sam-apps/<value>`:

| Policy | Found | Path | DefaultVersionId | AttachmentCount |
|--------|-------|------|------------------|-----------------|
| `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` | Yes | `/sam-apps/` | `v2` | 1 |
| `RELEASE63K-ManagedPolicyForPipeline-CognitoCrud` | Yes | `/sam-apps/` | `v1` | 0 |

### Verdict: PASS (R8.5)
The five `ManagedPolicyForPipeline-*-Arn` exports exist with policy ARN values, no `ProjectPipeline` export exists, the two `*PolicyName` outputs equal the real policy names and have no export, and `iam get-policy` finds both under `/sam-apps/`.

## Task 7.6: Add `<deployment id>-Test` with the tagged CloudFormation role after the update (R8.2)

Release verification step 6 (design.md "Release Verification Design"). Every AWS CLI call used `--profile release` and `AWS_REGION=us-east-2` (account `458901159113`). Only the stack `acme-tst-app-start-03-test-batchget-test3` and its change set `add-test` were created. No IAM resource or other stack was modified.

### Precondition: new policy is attached

| Check | Result |
|-------|--------|
| `list-attached-role-policies` for `acme-Worker-tst-app-start-03-test-CloudFormationSvcRole` | One policy: `arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` |
| `iam get-policy` on that ARN | `DefaultVersionId: v2` (contains `CodeBuildReadOwnDeploymentByName`, see Task 7.4), `AttachmentCount: 1` |
| Stack `...-batchget-test3` before the task | Did not exist (`ValidationError`) |

### Inputs

| Item | Value |
|------|-------|
| CloudFormation role | `arn:aws:iam::458901159113:role/sam-apps/acme-Worker-tst-app-start-03-test-CloudFormationSvcRole` |
| CodeBuild role passed | `arn:aws:iam::458901159113:role/sam-apps/acme-Worker-tst-app-start-03-test-CodeBuildServiceRole` |
| `DEPLOY_ID` | `acme-tst-app-start-03-test` |
| Template | `/tmp/batchget-test.yml` (same file as Task 7.2) |

### Change set (`CREATE`, `--role-arn` the CloudFormation role)

`Status: CREATE_COMPLETE`, `StatusReason: null`, `ExecutionStatus: AVAILABLE`, one change: `Add TestProject`.

### Execution and stack events

`execute-change-set`, then `wait stack-create-complete` (exit 0). Stack `CREATE_COMPLETE`, `RoleARN` is the CloudFormation role above, `StackStatusReason: None`.

```text
19:56:02Z  stack        REVIEW_IN_PROGRESS  User Initiated
19:56:40Z  stack        CREATE_IN_PROGRESS  User Initiated
19:56:42Z  TestProject  CREATE_IN_PROGRESS
19:56:43Z  TestProject  CREATE_IN_PROGRESS  Resource creation Initiated
19:56:43Z  TestProject  CREATE_COMPLETE
19:56:44Z  stack        CREATE_COMPLETE
```

No FAILED event and no `AccessDenied` for `codebuild:BatchGetProjects` or any other action.

### Project exists

`aws codebuild batch-get-projects --names acme-tst-app-start-03-test-Test` returns the project (`projectsNotFound: []`). Its `serviceRole` is the CodeBuild role with the `/sam-apps/` path, and it carries the tag `atlantis:ApplicationDeploymentId=acme-tst-app-start-03-test` (plus the three `aws:cloudformation:*` tags).

### Verdict: PASS (R8.2)

The change set and its execution succeeded with the updated policy (v2) attached, with no `AccessDenied` for `codebuild:BatchGetProjects`, and the project `acme-tst-app-start-03-test-Test` exists.

### Caveat on what this proves

Task 7.2 showed the same create also succeeded with the old policy (v1) when the PassRole path was correct. So this pass confirms the fix causes no regression and the create path works, but it does not by itself show the new statement was needed for create. The new statement's effect is shown by task 7.7 (`simulate-principal-policy`: `allowed` for the role's own project name before the project is tagged).

### State left for tasks 7.7 and 7.8

Stack `acme-tst-app-start-03-test-batchget-test3` is kept in `CREATE_COMPLETE` with project `acme-tst-app-start-03-test-Test`. Task 7.8 deletes it.

## Task 7.7: No wider access, simulator checks (R8.4)

Release verification step 7 (design.md "Release Verification Design"). Read-only: only `iam get-role`, `iam get-policy-version`, `iam simulate-principal-policy`, and `iam simulate-custom-policy` were run, all with `--profile release` and `AWS_REGION=us-east-2` (account `458901159113`). No IAM resource was created, tagged, or modified. No stack or change set was created, so the task's fallback (test stack `...-batchget-test4`) was not needed and not run.

### Inputs

| Item | Value |
|------|-------|
| Role ARN (`get-role`) | `arn:aws:iam::458901159113:role/sam-apps/acme-Worker-tst-app-start-03-test-CloudFormationSvcRole` |
| Own project ARN | `arn:aws:codebuild:us-east-2:458901159113:project/acme-tst-app-start-03-test-Test` |
| Other deployment ARN | `arn:aws:codebuild:us-east-2:458901159113:project/acme-other-deployment-Test` |
| Wildcard ARN | `arn:aws:codebuild:us-east-2:458901159113:project/*` |
| Context entry (explicit) | `aws:PrincipalTag/atlantis:ApplicationDeploymentId` = `acme-tst-app-start-03-test` (string) |
| Policy | `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` default version `v2` |

Command shape: `aws iam simulate-principal-policy --policy-source-arn <role ARN> --action-names codebuild:BatchGetProjects --resource-arns <ARN> [--context-entries "ContextKeyName=aws:PrincipalTag/atlantis:ApplicationDeploymentId,ContextKeyValues=acme-tst-app-start-03-test,ContextKeyType=string"]`

### Part A: `simulate-principal-policy` on the tagged role

| Resource | Context entry | EvalDecision | MatchedStatements |
|----------|---------------|--------------|-------------------|
| own project | none | `implicitDeny` | none. `MissingContextValues` includes `aws:PrincipalTag/atlantis:ApplicationDeploymentId` |
| own project | explicit tag | **`allowed`** | `SourcePolicyId` `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud`, `SourcePolicyType` `IAM Policy`, Line 1 Column 280 to 499 |
| other deployment | none | `implicitDeny` | none. Principal tag missing from context |
| other deployment | explicit tag | **`implicitDeny`** | none |
| `project/*` | none | `implicitDeny` | none |
| `project/*` | explicit tag | **`implicitDeny`** | none |

Observation: the simulator does not fill in the role's own tags. Without the context entry the principal tag variable has no value, so even the role's own project is `implicitDeny` (fail closed). The explicit context entry is therefore required to evaluate the by-name statement. The `CodeBuildManageWithTagMatch` statement could not match in any run: the simulator was given no `aws:ResourceTag/atlantis:ApplicationDeploymentId` value (listed under `MissingContextValues`), which matches a project that is not tagged yet.

### Which statement matched

Positions are character offsets in the stored one-line policy document. Re-encoding the v2 document as compact JSON with the stored key order (`json.dumps(doc, separators=(',', ':'))`, 1820 characters) and slicing characters 280 to 499 gives exactly:

```text
,{"Action":["codebuild:BatchGetProjects"],"Resource":["arn:aws:codebuild:us-east-2:458901159113:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*"],"Effect":"Allow","Sid":"CodeBuildReadOwnDeploymentByName"},
```

So the match is the new `CodeBuildReadOwnDeploymentByName` statement, not `CodeBuildManageWithTagMatch`. The `simulate-custom-policy` run in Part B gives the same positions against the same document, which supports this reading. The CLI does not return a statement `Sid`; the identification rests on these offsets.

### Part B: `simulate-custom-policy` with the v2 document (no role)

The document was read with `aws iam get-policy-version --policy-arn arn:aws:iam::458901159113:policy/sam-apps/RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud --version-id v2` and passed once, compacted, as `--policy-input-list`. This simulates a role with the policy attached and no `atlantis:ApplicationDeploymentId` tag (no role was created or tagged).

| Resource | Context entry | EvalDecision | MatchedStatements |
|----------|---------------|--------------|-------------------|
| own project | **none (untagged role)** | **`implicitDeny`** | none |
| other deployment | **none (untagged role)** | **`implicitDeny`** | none |
| own project | explicit tag | `allowed` | `PolicyInputList.1`, Line 1 Column 280 to 499 (same offsets as Part A) |
| other deployment | explicit tag | `implicitDeny` | none |
| `project/*` | explicit tag | `implicitDeny` | none |

### Verdict: PASS (R8.4)

- Own project name: `allowed`, matched by `CodeBuildReadOwnDeploymentByName` (offsets 280 to 499), when the tag value is supplied.
- Another deployment's name and `project/*`: `implicitDeny` with the tag supplied. The new statement does not grant `project/*`.
- No tag on the principal: `implicitDeny` for both names, so the grant fails closed.

Limits of this evidence:
- The simulator does not read the role's tags itself, so the "own name is allowed" result depends on the explicit context entry. It models the tag value that IAM supplies to a real request from this role (the role carries that tag, see Task 7.2). A real request, not the simulator, would be needed to prove the live enforcement of the variable in `Resource`. The task 7.6 create did not call `BatchGetProjects` on a missing project (see Task 7.2 and the Task 7.6 caveat), so it does not supply that proof.
- The simulator results were consistent between `simulate-principal-policy` and `simulate-custom-policy` and showed no contradiction, so they are not inconclusive. For that reason the fallback test stack `acme-tst-app-start-03-test-batchget-test4` was not created.

### State left for task 7.8

Stack `acme-tst-app-start-03-test-batchget-test3` is still `CREATE_COMPLETE` with project `acme-tst-app-start-03-test-Test`. Task 7.8 deletes it. The scratch file `/tmp/cbcrud-v2.json` (a copy of the policy document) was left in `/tmp`.

## Task 7.8: Clean up test resources and summarize (R8.6, R8.7)

Release verification step 8 (design.md "Release Verification Design"). Every AWS CLI call used `--profile release` and `AWS_REGION=us-east-2` (account `458901159113`). Only stacks named `acme-tst-app-start-03-test-batchget-test*` were deleted. No other stack, no IAM resource, and not the account-wide stack was touched.

### Stacks found

| Stack | Status before this task | Change sets |
|-------|-------------------------|-------------|
| `acme-tst-app-start-03-test-batchget-test` | `DELETE_COMPLETE` (cleaned up in Task 7.2) | n/a |
| `acme-tst-app-start-03-test-batchget-test2` | `DELETE_COMPLETE` (cleaned up in Task 7.2) | n/a |
| `acme-tst-app-start-03-test-batchget-test3` | `CREATE_COMPLETE`, `RoleARN` the tagged CloudFormation role | None left (`list-change-sets` empty, so no `delete-change-set` was needed) |
| `acme-tst-app-start-03-test-batchget-test4` | Does not exist (`ValidationError`) | n/a |

### Deleting `...-batchget-test3`

**First `delete-stack` failed (`DELETE_FAILED`). The second attempt succeeded. No `--retain-resources` was used (the project really existed, so retaining it would have left a resource behind).**

First attempt (events, UTC):

```text
19:59:28  stack        DELETE_IN_PROGRESS  User Initiated
19:59:30  TestProject  DELETE_IN_PROGRESS
19:59:31  TestProject  DELETE_FAILED  User: arn:aws:sts::458901159113:assumed-role/acme-Worker-tst-app-start-03-test-CloudFormationSvcRole/AWSCloudFormation is not authorized to perform: codebuild:DeleteProject on resource: arn:aws:codebuild:us-east-2:458901159113:project/acme-tst-app-start-03-test-Test because no identity-based policy allows the codebuild:DeleteProject action (HandlerErrorCode: InvalidRequest)
19:59:31  stack        DELETE_FAILED  The following resource(s) failed to delete: [TestProject].
```

Second `delete-stack` (same role, no change to IAM or the stack in between):

```text
20:00:49  stack        DELETE_IN_PROGRESS  User Initiated
20:00:51  TestProject  DELETE_IN_PROGRESS
20:00:52  TestProject  DELETE_COMPLETE
20:00:52  stack        DELETE_COMPLETE
```

**`AccessDenied` occurred: `codebuild:DeleteProject` on the first attempt only.** There was no `AccessDenied` for `codebuild:BatchGetProjects` at delete time (CloudTrail below).

Investigation (read-only):
- The project carried `atlantis:ApplicationDeploymentId=acme-tst-app-start-03-test`, and so does the role. The role's only attached policy was `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` at default version `v2`.
- `simulate-principal-policy` for `codebuild:DeleteProject` and `codebuild:BatchGetProjects` on the project ARN, with both `aws:ResourceTag/...` and `aws:PrincipalTag/atlantis:ApplicationDeploymentId` context entries, returned `allowed` for both. `DeleteProject` is granted only by `CodeBuildManageWithTagMatch`, which this spec did not change (Task 5.3: 0 lines removed from it).
- Cause not established. The retry succeeded 1m21s after the denial with nothing changed, so the denial was transient. A delay in CodeBuild recognizing the new project's tag is a plausible explanation, but it was not tested. The Task 7.2 test2 delete (old policy, tagged project, deleted 42 seconds after creation) succeeded on the first attempt, so the transient denial does not show a difference between policy `v1` and `v2`. This is one observation each; it does not prove either way. It does not affect any R8 gate, because R8.1 to R8.5 do not cover `DeleteProject`. Recorded for the maintainer in case it recurs.

CloudTrail lookup (read-only, `cloudtrail lookup-events`) for the CloudFormation role's `BatchGetProjects` calls on `project/acme-tst-app-start-03-test-Test`, which is additional live evidence:

| Time (UTC) | Policy | Context | `errorCode` |
|------------|--------|---------|-------------|
| 19:38:13, 19:40:09, 19:40:46 (x2) | `v1` (old) | test2 change set creation and create, project did not exist yet | `AccessDenied` (all four) |
| 19:41:27, 19:41:28 | `v1` (old) | test2 delete, project tagged | none |
| 19:56:05 | `v2` (new) | test3 change set creation, project did not exist yet | **none** |
| 19:56:43 (x2) | `v2` (new) | test3 create | **none** |
| 19:59:31 | `v2` (new) | test3 delete, first attempt | none (`DeleteProject` was the denied call) |

(Earlier denials at 18:59:45 and 19:02:33 belong to the Task 7.2 first stack.) So the CloudFormation role's `BatchGetProjects` call on a project that does not exist yet was denied under `v1` and allowed under `v2`, which is the behavior the fix targets. Under `v1` the denials did not fail the change set or the create (Task 7.2), so they are visible only in CloudTrail. This reads from CloudTrail after the fact; it is not a separate controlled test. The `DeleteProject` call of the second attempt (20:00:51) is not in the lookup output yet (CloudTrail lag); the stack event shows it succeeded.

### Verification

| Check | Result |
|-------|--------|
| `list-stacks` filtered on `batchget`, status not `DELETE_COMPLETE` | None. `...-test`, `...-test2`, `...-test3` all `DELETE_COMPLETE` |
| `batch-get-projects --names acme-tst-app-start-03-test-Test` | `projects: []`, `projectsNotFound: ["acme-tst-app-start-03-test-Test"]` |
| Scratch files `/tmp/batchget-test.yml`, `/tmp/cbcrud-v2.json` | Deleted (local only; `ls` reports both missing) |

R8.6 is met: no test stack, change set, or test project remains, and no IAM resource was changed at any point in task 7.

## Release verification summary (R8.1 to R8.7)

Account `458901159113`, region `us-east-2`, profile `release`. Account-wide stack `RELEASE63K-Atlantis-Account-Wide-Infra`, policy `RELEASE63K-ManagedPolicyForPipeline-CodeBuildCrud` at default version `v2`.

| Requirement | Task | Result | Evidence |
|-------------|------|--------|----------|
| Pre-update (R8.5, old exports have no importers) | 7.1 | **PASS** (required by R8.7) | All five `-ProjectPipeline-` exports exist; none is imported by any stack |
| R8.3 (reproduce with the old policy) | 7.2 | **Did not reproduce the create-time denial** (not an R8.7 gate) | Change set creation and create both succeeded under `v1`. The only observed `AccessDenied` was on the rollback delete of the first test stack. CloudTrail (above) shows `BatchGetProjects` was denied under `v1` during create but did not fail the operation |
| R8.1 (deployed statement correct) | 7.4 | **PASS** (required by R8.7) | `v2` has `CodeBuildReadOwnDeploymentByName` once, `Allow`, only `codebuild:BatchGetProjects`, no `Condition`, `Resource` is `project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*` with no `${!`; `CodeBuildManageWithTagMatch` unchanged |
| R8.2 (add a project with the tagged role) | 7.6 | **PASS** (required by R8.7) | Change set and create succeeded under `v2` with no `AccessDenied`; project existed |
| R8.4 (no wider access) | 7.7 | **PASS** (required by R8.7) | Simulator: own name `allowed` (matched the new statement), other deployment name and `project/*` `implicitDeny`, untagged principal `implicitDeny` |
| R8.5 (export and policy names after the update) | 7.5 | **PASS** (required by R8.7) | Five `ManagedPolicyForPipeline-*-Arn` exports with policy ARN values; no `ProjectPipeline` export; both `*PolicyName` outputs equal the real names, not exported; `iam get-policy` finds both |
| R8.6 (clean up) | 7.8 | **PASS** | All `batchget-test*` stacks `DELETE_COMPLETE`; test project not found; scratch files removed; no IAM change |

### Gates required by R8.7

7.1, 7.4, 7.5, 7.6, and 7.7 all passed. (R8.5 is covered by both 7.1 before the update and 7.5 after it.) Tasks 7.2 and 7.8 are not gates in the list above. Result: **the release verification gates passed.**

### Caveats

- **7.2 did not reproduce the create-time denial.** With the old policy and a correct CodeBuild role ARN (with the `/sam-apps/` path), creating a new project succeeded. The denial seen in the first test stack was on the rollback delete after a create failed for a different reason (a CodeBuild role ARN without its path, a test input error). CloudTrail shows `BatchGetProjects` calls were denied under `v1` while the operation still succeeded, so the issue's exact failing scenario (#14) was not reproduced here.
- **7.6 passed but would also have passed under the old policy** (7.2 showed the same create succeeding under `v1`). It shows no regression and that the create path works; the evidence that the new statement changes the outcome is the simulator in 7.7 and the CloudTrail `BatchGetProjects` results (denied under `v1`, allowed under `v2`).
- **7.7 relies on the policy simulator.** The simulator needs an explicit `aws:PrincipalTag/atlantis:ApplicationDeploymentId` context entry because it does not read the role's tags. There was **no live `AccessDenied` test of a different deployment's project name**; that denial rests on the simulator only.
- **A transient `AccessDenied` for `codebuild:DeleteProject`** occurred on the first delete of test3 and cleared on a retry (above). Cause not established; it affects no R8 gate.
