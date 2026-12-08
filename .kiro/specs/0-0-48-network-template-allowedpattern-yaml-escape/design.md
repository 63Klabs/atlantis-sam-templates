# Network Template AllowedPattern YAML Escape Bugfix Design

## Overview

Two `AllowedPattern` values in `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml` use the YAML 1.2 escape `\/` inside double-quoted scalars. CloudFormation's YAML parser rejects that escape, so the raw template cannot be submitted. The fix writes a plain `/` in both patterns, which decodes to the same string the re-serializing tools already produce. A new fast unit test scans every `templates/v2/**/*.yml` file for the escape so it cannot return. The supported deployment paths (Atlantis CLI and SAM CLI) re-serialize the YAML through PyYAML and are not affected, so the fix is cleanup and a regression guard that makes the published raw file valid YAML for CloudFormation.

## Glossary

- **Bug_Condition (C)**: A line in a `templates/v2/**/*.yml` file contains a `/` preceded by an odd number of backslashes (a bare `\/` escape).
- **Property (P)**: No line satisfies C, and the raw template is accepted by CloudFormation's YAML parser.
- **Preservation**: The decoded template (every `AllowedPattern` value, parameter, resource, condition, rule, and output) and the set of accepted and rejected origin paths are unchanged.
- **Decoded value**: The string a YAML parser produces from a scalar. PyYAML decodes `"^\/"` to `^/`.
- **Re-serializing tool**: `sam package`, `aws cloudformation package`, or any tool that loads the YAML and writes it back out before calling CloudFormation.

## Bug Details

### Bug Condition

YAML 1.1 defines the escapes `\0 \a \b \t \n \v \f \r \e \<space> \" \\ \N \_ \L \P \x \u \U`. YAML 1.2 added `\/`. PyYAML (used by cfn-lint, the repository tests, and the AWS CLI packager) accepts `\/` and decodes it to `/`. CloudFormation's parser follows YAML 1.1 and fails at the first `\/` (line 354, column 27, the character after `^$|^`).

**Formal Specification:**
```
FUNCTION isBugCondition(line)
  INPUT: line of type String, one raw line of a templates/v2/**/*.yml file
  OUTPUT: boolean

  RETURN line MATCHES regex (?<!\\)(?:\\\\)*\\/
         // a "/" preceded by an odd-length run of backslashes
END FUNCTION
```

The check is applied to every line, not only double-quoted scalars. In plain and single-quoted scalars `\/` is literal text and harmless, but no such line exists today and flagging it keeps the test simple.

### Examples

- Line 354, `StaticOriginPath`: `AllowedPattern: "^$|^\/$|^\/[a-zA-Z0-9\/_-]+[^\/]$"`. Expected: CloudFormation parses it. Actual: `YAML not well-formed (line 354, column 27)`.
- Line 376, `ApiOriginPath`: same text. Same failure once line 354 is fixed.
- `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml` `CloudFrontStaticFunctionViewerRequest` and similar: `"...:function\\/[a-zA-Z0-9-_]{1,64}$|^$"`. Not a bug: `\\` is a valid YAML 1.1 escape, so the line does not match C.
- Scan result: `grep -rnP '(?<!\\)\\/' templates --include=*.yml --include=*.yaml` (re-run 2026-12-08, including `templates/v2/modules/`) matches only lines 354 and 376 of the network template. No `.yaml` files exist under `templates/`.

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- PyYAML decodes both `AllowedPattern` values to `^$|^/$|^/[a-zA-Z0-9/_-]+[^/]$`, the same string it decodes from the current text. The existing assertions at `tests/test_network_template_unit.py` lines 701-705 (`StaticOriginPath`) and 783-787 (`ApiOriginPath`) already expect this decoded string and need no change.
- `""`, `/`, `/static`, `/v1/content`, `/app/public` are accepted; `/static/`, `static`, `/{StageId}` are rejected (checked with `re.fullmatch` against both the old and new decoded patterns on 2026-12-08: identical results).
- All other parameters, resources, conditions, the `Rules` section, and outputs decode identically.
- The template header version changes to `v0.2.1`. The version test at `tests/test_network_template_unit.py` (around lines 2584-2590, `test_template_version_is_v0_2_0`, currently asserting `# Version: v0.2.0/`) is renamed and updated to expect `# Version: v0.2.1/`.

**Scope:**
Only the two `AllowedPattern` lines and the header version and date change. Every other template and module is untouched, including the `\\/` patterns used elsewhere.

## Hypothesized Root Cause

1. **YAML version mismatch (confirmed)**: The patterns were written in v0.0.29 with the YAML 1.2 `\/` escape. Every local tool accepts it, and CloudFormation does not.
2. **No raw-text check in the test suite**: Tests load templates through PyYAML (`tests/cfn_test_utils.py` `load_template`), which hides the difference. cfn-lint also accepts the escape (baseline run on 2026-12-08: 7 warnings, no YAML error).
3. **Deployment path masks the defect**: Supported deployments go through the Atlantis CLI or the SAM CLI, which re-serialize the YAML and remove the escape before CloudFormation sees it.

## Correctness Properties

Property 1: Bug Condition - No bare `\/` escape in templates

_For any_ raw line of any `templates/v2/**/*.yml` file, the fixed repository SHALL contain no line where isBugCondition returns true, so the network template's raw YAML is accepted by CloudFormation's parser.

**Validates: Requirements 2.1, 2.2**

Property 2: Preservation - Decoded template and accepted paths unchanged

_For any_ origin path in the example set (`""`, `/`, `/static`, `/v1/content`, `/app/public`, `/static/`, `static`, `/{StageId}`), the fixed `StaticOriginPath` and `ApiOriginPath` patterns SHALL accept or reject it exactly as the original patterns do, and the decoded template SHALL equal the decoded v0.2.0 template.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5**

## Fix Implementation

### Decision: plain `/`

| Option | Text | Decoded value | Change set for re-serialized stacks |
|--------|------|---------------|-------------------------------------|
| Chosen | `"^$\|^/$\|^/[a-zA-Z0-9/_-]+[^/]$"` | `^$\|^/$\|^/[a-zA-Z0-9/_-]+[^/]$` (identical to today) | None |
| Alternative | `"^$\|^\\/$\|^\\/[a-zA-Z0-9\\/_-]+[^\\/]$"` | `^$\|^\/$\|^\/[a-zA-Z0-9\/_-]+[^\/]$` (different string) | `AllowedPattern` differs on the next update |

The plain `/` is chosen because `/` has no special meaning in the regex and needs no escape. The decoded string is byte-for-byte what PyYAML already produces, so existing stacks deployed through `sam package` or `aws cloudformation package` see no difference and the existing unit tests keep passing unchanged. The `\\/` alternative matches the style of other patterns in the repository and matches the same inputs, but it changes the decoded `AllowedPattern` string and would require updating two test assertions for no functional gain.

### Changes Required

**File**: `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml`

1. **Line 354 (`StaticOriginPath`)**: `AllowedPattern: "^$|^\/$|^\/[a-zA-Z0-9\/_-]+[^\/]$"` becomes `AllowedPattern: "^$|^/$|^/[a-zA-Z0-9/_-]+[^/]$"`.
2. **Line 376 (`ApiOriginPath`)**: same replacement.
3. **Header**: `# Version: v0.2.0/2026-11-09` becomes `# Version: v0.2.1/<implementation date>`.

### Version decision: v0.2.1

The maintainer chose v0.2.1. The template is at v0.2.0 (PATCH = 0) and has been released and deployed since v0.0.46. `.kiro/steering/template-version-control.md`, Troubleshooting "Scenario 3", says a PATCH = 0 template that is already deployed is incremented to v0.x.1, so this fix bumps the template from v0.2.0 to v0.2.1.

The bump ends development mode for this template. From v0.2.1 on, non-breaking changes increment PATCH, and breaking changes need a new versioned file instead of being applied in place.

**Coordination with other v0.0.48 specs**: No `0-0-48-*forward-cloudfront-viewer*` spec exists. The forward-cloudfront-viewer work lives at `.kiro/specs/0-0-46-network-template-forward-cloudfront-viewer/` and was closed on 2026-12-08 without changing the template (`CLOSED.md`). The only other v0.0.48 spec, `0-0-48-cloudwatch-logs-iam-action-changes-from-aws`, changes pipeline modules and templates, not this template. If another v0.0.48 spec later edits this template, it shares v0.2.1 and the same header date per the steering's "Scenario 6" (subsequent developers use the same version number).

### Documentation

`docs/templates/v2/network/template-network-route53-cloudfront-s3-apigw-README.md` shows the escaped form at lines 283 and 319 (`` `^$\|^\/$\|^\/[a-zA-Z0-9\/_-]+[^\/]$` ``). Both become `` `^$\|^/$\|^/[a-zA-Z0-9/_-]+[^/]$` `` (the `\|` stays, because it escapes the table pipe). The README header changes to `v0.2.1/<implementation date>`, and the Version History gets a new `### v0.2.1` entry above `### v0.2.0`. The category README `docs/templates/v2/network/README.md` shows `**Version:** v0.2.0 | **Last Updated:** 2026-11-09` at line 13 (checked 2026-12-08); it changes to v0.2.1 and the implementation date. All blockquotes are preserved.

## Testing Strategy

### Validation Approach

Write the raw-text regression test first and run it on the unfixed template to see it fail on lines 354 and 376. Then add the preservation checks, apply the two-line fix, and re-run everything. Per `.kiro/steering/testing-guidelines.md`, all tests are fast unit tests; no property-based tests are added.

### Exploratory Bug Condition Checking

**Goal**: Show the regression test catches the defect on unfixed code.

**Test Plan**: New file `tests/test_template_yaml_escape_unit.py`. Read each `templates/v2/**/*.yml` as UTF-8 text, apply isBugCondition per line, collect `path:line` for every match, and assert the list is empty.

**Test Cases**:
1. **Repository scan**: fails on unfixed code with `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml:354` and `:376`.
2. **Detector self-check**: `isBugCondition('"^\\/"')` is false for an escaped backslash (`\\/`), true for `\/`, and true for `\\\/` (an escaped backslash followed by `\/`).

**Expected Counterexamples**: the two network template lines above and no others.

A YAML-loader parse is not added: PyYAML accepts `\/`, so loading the file would not detect this defect, and `load_template` already confirms every template loads.

### Fix Checking

```
FOR ALL line IN rawLines(templates/v2/**/*.yml) DO
  ASSERT NOT isBugCondition(line)
END FOR
```

### Preservation Checking

```
FOR ALL path IN ["", "/", "/static", "/v1/content", "/app/public"] DO
  ASSERT fullmatch(decoded(StaticOriginPath.AllowedPattern), path)
  ASSERT fullmatch(decoded(ApiOriginPath.AllowedPattern), path)
END FOR
FOR ALL path IN ["/static/", "static", "/{StageId}"] DO
  ASSERT NOT fullmatch(decoded(StaticOriginPath.AllowedPattern), path)
  ASSERT NOT fullmatch(decoded(ApiOriginPath.AllowedPattern), path)
END FOR
ASSERT load_template(fixed) = load_template(git show HEAD:template)   // one-off check during task 3
```

**Test Cases**:
1. **Decoded pattern**: existing tests at `tests/test_network_template_unit.py` lines 701-705 and 783-787 (unchanged).
2. **Accepted and rejected paths**: new parametrized unit test in `tests/test_template_yaml_escape_unit.py`, passing on unfixed code.
3. **Whole-template equality**: one-off comparison of the decoded fixed template against the decoded `HEAD` template, recorded in the task; not kept as a permanent test.

### Unit Tests

- Raw-text scan of `templates/v2/**/*.yml` for isBugCondition.
- Detector self-check on `\/`, `\\/`, and `\\\/`.
- Accepted and rejected origin paths for both parameters.

### Property-Based Tests

None. The input space is a fixed set of template files and eight example paths, so unit tests cover it completely (`.kiro/steering/testing-guidelines.md`, "Property Test Criteria").

### Integration Tests

- `.venv/bin/cfn-lint templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml`: same 7 warnings as the 2026-12-08 baseline (W8001 x2, W1001 x3, W1028 x2), exit code 4, no new findings.
- `.venv/bin/python scripts/cfn_lint_runner.py --templates-dir templates/v2 --verbose`: no new findings.
- `.venv/bin/python -m pytest tests/ -q`: all green. The suite took 49.5 seconds on 2026-12-08 (1075 tests), already above the 30-second target in the testing guidelines; the new tests must add under 1 second.
