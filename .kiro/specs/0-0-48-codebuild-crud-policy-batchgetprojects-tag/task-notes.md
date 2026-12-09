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
