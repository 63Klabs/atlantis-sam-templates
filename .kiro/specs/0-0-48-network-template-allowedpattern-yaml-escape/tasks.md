# Implementation Plan

- [x] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - No bare `\/` escape in templates
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **Scoped approach**: Deterministic bug; write a fast unit test, not a property-based test (`.kiro/steering/testing-guidelines.md`)
  - Create `tests/test_template_yaml_escape_unit.py`
  - Read every `templates/v2/**/*.yml` file (including `modules/`) as UTF-8 text; for each line apply `isBugCondition` from design (regex `(?<!\\)(?:\\\\)*\\/`); collect `path:line` and assert the list is empty, printing all matches in the failure message
  - Add a detector self-check: `\/` matches, `\\/` does not, `\\\/` matches
  - Run `.venv/bin/python -m pytest tests/test_template_yaml_escape_unit.py -q` on UNFIXED code
  - **EXPECTED OUTCOME**: Scan test FAILS with exactly `template-network-route53-cloudfront-s3-apigw.yml:354` and `:376`; self-check passes
  - Document the counterexamples in this task when marking it complete
  - **Result (unfixed code)**: `test_no_bare_slash_escape` FAILED as expected; the 4 detector self-check cases and the `.yml`-files-exist guard passed (1 failed, 5 passed in 0.18s). Counterexamples, exactly the two expected lines and no others:
    - `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml:354: AllowedPattern: "^$|^\/$|^\/[a-zA-Z0-9\/_-]+[^\/]$"`
    - `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml:376: AllowedPattern: "^$|^\/$|^\/[a-zA-Z0-9\/_-]+[^\/]$"`
  - _Requirements: 1.1, 1.2, 2.1, 2.2_

- [x] 2. Write preservation tests (BEFORE implementing fix)
  - **Property 2: Preservation** - Decoded template and accepted paths unchanged
  - **IMPORTANT**: Follow observation-first methodology
  - Observe: on unfixed code, PyYAML decodes both `AllowedPattern` values to `^$|^/$|^/[a-zA-Z0-9/_-]+[^/]$`, and `re.fullmatch` accepts `""`, `/`, `/static`, `/v1/content`, `/app/public` and rejects `/static/`, `static`, `/{StageId}` (observed 2026-12-08)
  - In `tests/test_template_yaml_escape_unit.py`, add a parametrized unit test over both parameters (`StaticOriginPath`, `ApiOriginPath`) and the eight paths, loading the template with `load_template` from `tests/cfn_test_utils.py`
  - Confirm the existing decoded-pattern assertions at `tests/test_network_template_unit.py` lines 701-705 and 783-787 already expect `^$|^/$|^/[a-zA-Z0-9/_-]+[^/]$`; leave them unchanged
  - Run on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS
  - _Requirements: 3.1, 3.2, 3.3_

- [x] 3. Fix the `\/` escape in the network template

  - [x] 3.1 Replace the escape on lines 354 and 376
    - In `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml`, change `AllowedPattern: "^$|^\/$|^\/[a-zA-Z0-9\/_-]+[^\/]$"` to `AllowedPattern: "^$|^/$|^/[a-zA-Z0-9/_-]+[^/]$"` for `StaticOriginPath` (line 354) and `ApiOriginPath` (line 376)
    - Change no other line in the template
    - _Bug_Condition: isBugCondition(line) where line contains `/` preceded by an odd number of backslashes_
    - _Expected_Behavior: no line in templates/v2/**/*.yml satisfies isBugCondition (Property 1)_
    - _Preservation: decoded AllowedPattern and accepted/rejected paths unchanged (Property 2)_
    - _Requirements: 2.1, 3.1, 3.2, 3.3, 3.4, 3.5_

  - [x] 3.2 Bump the template version to v0.2.1
    - Change `# Version: v0.2.0/2026-11-09` to `# Version: v0.2.1/<implementation date>`
    - Rule: maintainer decision, per `.kiro/steering/template-version-control.md` Troubleshooting Scenario 3 (a PATCH = 0 template that is already deployed is incremented to v0.x.1); see the design's "Version decision: v0.2.1". Development mode ends for this template: later non-breaking changes increment PATCH, and breaking changes need a new versioned file
    - In `tests/test_network_template_unit.py`, find the version test by its `# Version: v0.2.0/` assertion (currently `test_template_version_is_v0_2_0`, around lines 2584-2590); rename it to `test_template_version_is_v0_2_1`, and update the docstring, the assertion, and the failure message to expect `# Version: v0.2.1/`
    - If another v0.0.48 spec edits this template, it reuses v0.2.1 and this date (steering Scenario 6)
    - _Requirements: 3.4_

  - [x] 3.3 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - No bare `\/` escape in templates
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - **EXPECTED OUTCOME**: Test PASSES
    - _Requirements: 2.1, 2.2_

  - [x] 3.4 Verify preservation tests still pass
    - **Property 2: Preservation** - Decoded template and accepted paths unchanged
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - One-off check: `load_template` of the fixed file equals `load_template` of `git show HEAD:templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml` (write HEAD to a temp file outside the repository); record the result here
    - **EXPECTED OUTCOME**: Tests PASS and the decoded templates are equal
    - **Result (fixed code, 2026-12-08)**: `TestOriginPathPatternPreservation` passed (16 passed in 0.13s; 2 parameters x 8 paths). One-off check: `load_template` of the fixed file equals `load_template` of the HEAD (v0.2.0) copy written to `/tmp` (`equal: True`, temp file deleted); both decode `StaticOriginPath` and `ApiOriginPath` `AllowedPattern` to `^$|^/$|^/[a-zA-Z0-9/_-]+[^/]$`, and the v0.2.1 header change does not appear in the decoded template because it is a YAML comment
    - _Requirements: 3.1, 3.2, 3.3, 3.4_

- [x] 4. Validate
  - `.venv/bin/cfn-lint templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml`: same 7 warnings as the baseline (W8001 x2, W1001 x3, W1028 x2), exit code 4, no new findings
  - `.venv/bin/python scripts/cfn_lint_runner.py --templates-dir templates/v2 --verbose`: no new findings
  - `.venv/bin/python -m pytest tests/ -q`: all green; the new file runs in under 1 second (the full suite was already 49.5 seconds on 2026-12-08, above the 30-second guideline; report the measured time)
  - The renamed and updated version test from task 3.2 (`# Version: v0.2.1/`) is the only expected change to existing tests; everything else is unchanged
  - **Result (2026-12-08)**: All checks passed with no new findings.
    - cfn-lint on the network template: exit code 4, the same 7 baseline warnings: W8001 `UseCustomStaticOriginPath` not used (627:3), W8001 `UseCustomApiOriginPath` not used (638:3), W1001 `CloudFrontCachePolicyStatic` (866:21), W1028 `['Fn::If', 2]` not reachable (1004:9, 1005:9), W1001 `CloudFrontDistribution` (1053:13), W1001 `ApiGatewayV2DomainName` (1193:13)
    - `scripts/cfn_lint_runner.py --templates-dir templates/v2 --verbose`: 16 of 16 templates valid, 0 errors, 7 warnings (all in the network template, the same 7 as above), exit code 0, 16.39s
    - `pytest tests/ -q`: 1097 passed in 49.55s (wall 49.95s), unchanged from the 49.5-second baseline and still above the 30-second guideline; `tests/test_template_yaml_escape_unit.py` alone: 22 passed in 0.15s
    - `git diff` of existing files: the template changes only line 8 (version header) and lines 354 and 376; `tests/test_network_template_unit.py` changes only the renamed `test_template_version_is_v0_2_1` (name, docstring, assertion, message), which passes
  - _Requirements: 2.1, 2.2, 3.4_

- [x] 5. Update documentation for the modified template
  - In `docs/templates/v2/network/template-network-route53-cloudfront-s3-apigw-README.md`, change the header `**Version:** v0.2.0/2026-11-09` to `**Version:** v0.2.1/<implementation date>`
  - Change the `Allowed Pattern` rows at lines 283 (`StaticOriginPath`) and 319 (`ApiOriginPath`) from `` `^$\|^\/$\|^\/[a-zA-Z0-9\/_-]+[^\/]$` `` to `` `^$\|^/$\|^/[a-zA-Z0-9/_-]+[^/]$` `` (keep the `\|` table escapes)
  - In `## Version History`, add a new `### v0.2.1 (<implementation date>)` entry directly above `### v0.2.0 (2026-11-09)`, with a `**Fixed**` item: the `StaticOriginPath` and `ApiOriginPath` patterns no longer use the YAML 1.2 `\/` escape, which CloudFormation's own YAML parser rejects; deployments through the Atlantis CLI and SAM CLI were not affected; the decoded pattern and accepted values are unchanged; a unit test now rejects the escape in all `templates/v2` files. Do not change the v0.2.0 entry, and do not add guidance for deploying through the console or the plain AWS CLI
  - In the category README `docs/templates/v2/network/README.md`, change `**Version:** v0.2.0 | **Last Updated:** 2026-11-09` (line 13, found 2026-12-08) to `**Version:** v0.2.1 | **Last Updated:** <implementation date>`. Re-check the file for other version references to this template at implementation time; the "As of v0.2.0 the template can optionally protect the API origin..." sentence stays as is, because it describes when that feature was added
  - Preserve all blockquotes
  - Follow `.kiro/steering/markdown-format.md` (one paragraph per line)
  - _Requirements: 2.1, 3.1_

- [x] 6. Update CHANGELOG.md
  - Under `## v0.0.48 (unreleased)` only, add a `### Fixed` section with one entry: `**Network: template-network-route53-cloudfront-s3-apigw.yml v0.2.1** [Spec: 0-0-48-network-template-allowedpattern-yaml-escape](.kiro/specs/0-0-48-network-template-allowedpattern-yaml-escape/)`, stating that the `StaticOriginPath` and `ApiOriginPath` `AllowedPattern` values no longer use the YAML 1.2 `\/` escape, which CloudFormation's own YAML parser rejects (`YAML not well-formed (line 354, column 27)`), and now use a plain `/`; that deployments through the Atlantis CLI and SAM CLI were not affected; that the decoded pattern and accepted values are unchanged; and that a unit test now rejects the escape in all `templates/v2` files
  - Do not tell users to deploy through the console or the plain AWS CLI
  - Do not change any existing CHANGELOG text
  - _Requirements: 2.1, 2.2_

- [x] 7. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.
