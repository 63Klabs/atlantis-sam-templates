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
