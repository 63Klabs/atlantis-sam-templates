# Task Notes

Implementation notes for [tasks.md](tasks.md).

## Task 1.6 notes

Command: `.venv/bin/python -m pytest tests/test_cloudwatch_logs_arn_form_unit.py -v --tb=short`, run against the unmodified modules.

Result: 5 failed, 150 passed in 1.36 s. The five failures are the expected findings, and no test needed fixing.

Rule A (`test_rule_a_all_templates`) failed for exactly the three modules, each reporting `logs:*` on the log stream ARN (`...log-group:/aws/codebuild/<Prefix>-<ProjectId>-<StageId>-<Suffix>:*`) with no statement on the log group ARN:

- `modules/pipeline/codebuild-service-role.yml` (`AllowCodeBuildToManageItsLogs`, suffix `-Build`)
- `modules/pipeline/postdeploy-service-role.yml` (`AllowPostDeployToManageItsLogs`, suffix `-PostDeploy`)
- `modules/pipeline/promote-service-role.yml` (`AllowPromoteToManageItsLogs`, suffix `-Promote`)

Rule B (`test_rule_b_all_templates`) failed for exactly two modules, each listing `logs:DescribeLogGroups` in `LogGroupsLimitedCRUDThisDeploymentOnly` and `LogGroupsListAll` with no statement granting it on `Resource: "*"`:

- `modules/management-roles/storage-mgmt-role.yml`
- `modules/pipeline/cloudformation-svc-role.yml`

All other tests passed:

- Rule A for every other file.
- Rule B for every other file, including the allowlisted `modules/pipeline-policies/codebuild-crud.yml`.
- `test_rule_b_allowlist_not_stale`.
- The helper tests.
- The task 1.4 cases `test_rule_a_rejects_old_pattern`, `test_rule_a_accepts_fixed_pattern`, `test_rule_b_rejects_old_pattern`, and `test_rule_b_accepts_fixed_pattern`.
- The task 1.5 tests: `test_existing_statements_unchanged` (all 8 parameter sets), `test_pipeline_mgmt_role_no_new_events_actions`, and `test_unchanged_modules_have_no_new_logs_statements`.

Failing test ids (expected until tasks 2 and 3 are done):

- `test_rule_a_all_templates[modules/pipeline/codebuild-service-role.yml]`
- `test_rule_a_all_templates[modules/pipeline/postdeploy-service-role.yml]`
- `test_rule_a_all_templates[modules/pipeline/promote-service-role.yml]`
- `test_rule_b_all_templates[modules/management-roles/storage-mgmt-role.yml]`
- `test_rule_b_all_templates[modules/pipeline/cloudformation-svc-role.yml]`

No templates or other tests were modified by this task.

## Task 4.2 notes

Command: `.venv/bin/python -m pytest tests/test_pipeline_cfn_svc_role_secrets_unit.py -k TestInlinePolicySize -v`.

Result: 2 passed (`test_rendered_policy_under_inline_limit`, `test_render_replaces_all_sub_values`) in 0.10 s.

Worst-case rendered size of `CloudFormationRolePolicy` in `templates/v2/modules/pipeline/cloudformation-svc-role.yml`: **9,569 characters** (limit 10,240; 671 characters of headroom). This matches the expected figure of about 9,570.

The size came from a throwaway snippet run from stdin, not committed. It imported `render`, `MODULE_PATH`, and `INLINE_POLICY_LIMIT` from the existing test module and used the same computation as the test (`json.dumps` with compact separators, whitespace stripped, then `len`).

No templates or tests were modified by this task.
