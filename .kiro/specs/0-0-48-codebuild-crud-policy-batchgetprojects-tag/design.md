# Design Document

**Spec:** v0.0.48 CodeBuild CRUD policy: allow `BatchGetProjects` by project name

## Overview

This design implements [requirements.md](requirements.md) and the locked [PLAN.md](PLAN.md) (Decisions 1 to 7). It adds one IAM statement to one module, changes nine lines of the account template, adds one test file, updates one existing test file, and updates two READMEs and the changelog.

| File | Change |
|------|--------|
| `templates/v2/modules/pipeline-policies/codebuild-crud.yml` | Add `CodeBuildReadOwnDeploymentByName`; extend the header comment |
| `templates/v2/account/account-wide-infrastructure.yml` | Header date; `OrgPrefix` description example; five `Export.Name` values; two `*PolicyName` output values |
| `tests/test_codebuild_crud_batchgetprojects_unit.py` | New |
| `tests/test_secrets_read_managed_policy_unit.py` | Export name expectations and one test name |
| `docs/templates/v2/account/account-wide-infrastructure-README.md` | Header date, `OrgPrefix`, two resource sections, seven output sections, the `list-exports` example, new migration section |
| `docs/templates/v2/account/README.md` | Policy overview table; export name pattern |
| `CHANGELOG.md` | `### Fixed`, `### Breaking Changes`, `### Update-Time Notes` entries under v0.0.48 |

No parameter, condition, or resource is added or removed. The managed policy `CloudFormationCodeBuildPolicy` is updated in place. Five exports are replaced (old name removed, new name added). Two non-exported output values change.

### Decisions that resolve the open items in requirements.md

| # | Open item | Decision | Evidence |
|---|-----------|----------|----------|
| D1 | How tests load the module and template, and simulate `Fn::Sub` (5.3) | Load both files with `tests.cfn_test_utils.load_template`. In the module, intrinsics are long form, so `Fn::Sub` is a plain dict key. Simulate `Fn::Sub` in a small helper: every `${...}` in the string must be `${AWS::Region}`, `${AWS::AccountId}`, or start with `${!`; replace the first two with fixed values and `${!` with `${`. Any other placeholder fails the test. | `load_template` registers the shorthand tags and returns `{"!Sub": ...}` for the parent and `{"Fn::Sub": ...}` for modules. `sub_value()` in `test_secrets_read_managed_policy_unit.py` already accepts both. CloudFormation documents `${!Literal}` as rendering `${Literal}`. |
| D2 | Snapshot of the preserved statements without brittleness to comments (5.5) | Store each of the five statements as a parsed Python dict literal in the test file and compare with `==` against the parsed module. Comments and whitespace do not affect parsed YAML. | Same approach as `EXISTING_STATEMENT_SNAPSHOTS` in `tests/test_cloudwatch_logs_arn_form_unit.py`. |
| D3 | Release verification commands (8.1 to 8.5) | Read-only `aws cloudformation list-imports`, `list-exports`, `describe-stacks`, `aws iam get-policy`, `get-policy-version`, and `simulate-principal-policy`, plus one change set and one test stack. Commands are in Release Verification Design. No pipeline name has to be known in advance: the maintainer picks one test pipeline. | Requirement 8.6 limits changes to the stack updates, a test project, and a deleted change set. |
| D4 | Migration paragraph in the Account README (open item 5) | Yes. Add a short level-2 section `## Migration from v0.0.47 names` with an old-to-new table and the `list-imports` check. The changelog Breaking Changes entry links to it as its migration guide. | `.kiro/steering/changelog.md` requires a Migration Guide link for breaking changes. |
| D5 | Test name `test_existing_export_names_unchanged` | Rename to `test_existing_export_names` and update its docstring. The old name would describe the opposite of what it checks. | The test now asserts the new names. |
| D6 | Changelog heading placement | Append to the existing `### Fixed` and `### Update-Time Notes` headings under v0.0.48. Add `### Breaking Changes` between them, following the v0.0.46 order (Fixed or Changed, Deprecated, Breaking Changes, Update-Time Notes). | v0.0.48 currently has `### Fixed` and `### Update-Time Notes` only. |
| D7 | The README note at `:699` (says the CodeBuild and Cognito name outputs report `ProjectPipeline-`) | Replace it with a note that, from v0.0.48, all five `*PolicyName` outputs report the real managed policy name. Requirement 6.11 allows this one replacement. | The mismatch it describes no longer exists after Requirement 3.3. |

## Module Design (Requirements 1 and 2)

File: `templates/v2/modules/pipeline-policies/codebuild-crud.yml`.

### Header comment (1.7)

Replace lines 1 to 4 with:

```yaml
# -- Managed Policy: CodeBuild and Logs CRUD (Account-Wide, ABAC-Scoped) --
# Parent template must define: OrgPrefix, RolePath
# NOTE: AWS::Include does not support YAML shorthand tags (!Sub, !Ref, etc.)
#       All intrinsic functions must use long-form syntax (Fn::Sub, Ref, etc.)
#
# Relies on the atlantis:ApplicationDeploymentId tag (<Prefix>-<ProjectId>-<StageId>)
# being present on the calling CloudFormation service role, and on CodeBuild
# project names starting with that value (<Prefix>-<ProjectId>-<StageId>-*).
# A role without the tag is granted nothing by this policy.
```

The `Type`, `ManagedPolicyName`, `Description`, and `Path` lines stay as they are (2.3).

### New statement (1.1 to 1.5, 1.8)

Insert after the `CodeBuildCreateWithTagMatch` statement (after current line 30, the end of its `Condition`) and before the `CodeBuild Project - Update, Delete, Read` banner. Indentation and style match the neighboring statements: six spaces before `- Sid:`, unquoted Sid, double-quoted `Fn::Sub`.

```yaml

      # ------------------------------------------------------------------
      # CodeBuild Project - Read by name
      # When a stack adds a project, CloudFormation first checks whether a
      # project with that name already exists by calling BatchGetProjects.
      # The project does not exist yet, so it has no tags and the
      # aws:ResourceTag condition below cannot match. This statement scopes
      # the read by name instead: the project name must start with the
      # caller's atlantis:ApplicationDeploymentId tag. A caller without the
      # tag matches no resource (fail closed).
      # Do not widen this to project/*: BatchGetProjects returns each
      # project's plaintext environment variables.
      # BatchGetProjects also stays in CodeBuildManageWithTagMatch on
      # purpose, for tagged projects.
      # ------------------------------------------------------------------

      - Sid: CodeBuildReadOwnDeploymentByName
        Effect: Allow
        Action:
          - codebuild:BatchGetProjects
        Resource:
          - Fn::Sub: "arn:aws:codebuild:${AWS::Region}:${AWS::AccountId}:project/${!aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*"
```

Rendered `Resource` (after `AWS::Include` and `Fn::Sub`, for us-east-2 and account 123456789012):

```text
arn:aws:codebuild:us-east-2:123456789012:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*
```

At request time IAM replaces the variable with the caller's tag value, for example `project/acme-orders-test-*`.

Notes:

- The statement has no `Condition` (1.1). The other statements, including `CodeBuildManageWithTagMatch` with `codebuild:BatchGetProjects`, are not edited (2.1, 2.2).
- No non-comment line contains `logs:` (1.8). The comment lines do not either, which keeps `_has_logs_text` in `tests/test_cloudwatch_logs_arn_form_unit.py` unaffected (that check already sees `logs:` in this file from `LogGroupCRUDForCodeBuild`).
- The hardcoded `arn:aws:` partition follows Decision 2.

### Update behavior

Updating the account-wide stack changes the policy document of `CloudFormationCodeBuildPolicy` in place. IAM creates a new default policy version. Every role that has the policy attached gets the new statement immediately. Pipeline stacks are not updated.

## Account Template Design (Requirements 3 and 4)

File: `templates/v2/account/account-wide-infrastructure.yml`. These nine lines change and nothing else (3.5, 4.2):

| Line | Before | After |
|------|--------|-------|
| 7 | `# Version: v2.1.0/2026-11-12` | `# Version: v2.1.0/<implementation date>` |
| 159 | `... would produce policy names like 'ACME-ProjectPipeline-CodeBuildCrud'."` | `... would produce policy names like 'ACME-ManagedPolicyForPipeline-CodeBuildCrud'."` |
| 528 | `Name: !Sub "${OrgPrefix}-ProjectPipeline-CodeBuildCrud-Arn"` | `Name: !Sub "${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud-Arn"` |
| 532 | `Value: !Sub "${OrgPrefix}-ProjectPipeline-CodeBuildCrud"` | `Value: !Sub "${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud"` |
| 541 | `Name: !Sub "${OrgPrefix}-ProjectPipeline-CognitoCrud-Arn"` | `Name: !Sub "${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud-Arn"` |
| 545 | `Value: !Sub "${OrgPrefix}-ProjectPipeline-CognitoCrud"` | `Value: !Sub "${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud"` |
| 554 | `Name: !Sub "${OrgPrefix}-ProjectPipeline-SecretsReadDeployment-Arn"` | `Name: !Sub "${OrgPrefix}-ManagedPolicyForPipeline-SecretsReadDeployment-Arn"` |
| 564 | `Name: !Sub "${OrgPrefix}-ProjectPipeline-SecretsReadApplication-Arn"` | `Name: !Sub "${OrgPrefix}-ManagedPolicyForPipeline-SecretsReadApplication-Arn"` |
| 574 | `Name: !Sub "${OrgPrefix}-ProjectPipeline-SecretsReadPrefix-Arn"` | `Name: !Sub "${OrgPrefix}-ManagedPolicyForPipeline-SecretsReadPrefix-Arn"` |

The implementation date is the date the task is done, in `YYYY-MM-DD`. The header test requires it to be on or after 2026-11-09.

Line numbers are as of commit `0aff18c`. The implementer matches on the text, not the number.

### Export name length

The longest new export name is `${OrgPrefix}-ManagedPolicyForPipeline-SecretsReadDeployment-Arn`. With the maximum `OrgPrefix` length of 20, that is 20 + 1 + 24 + 1 + 21 + 4 = 71 characters, well under the CloudFormation export name limit of 255.

### Update behavior

- CloudFormation removes each old export and adds the new one in the same stack update. If another stack imports an old export, the update fails and rolls back, and nothing changes. The Update-Time Note tells admins to run `list-imports` first.
- The two `*PolicyName` outputs are not exported, so their value change affects only readers of the stack outputs.
- The header date change makes the template text differ, so tooling that compares the template body sees a change (Decision 3).

## Test Design (Requirement 5)

The suite runs with the repository `.venv` (`pytest tests/`). All new tests are example-based unit tests. No property-based tests are added (`.kiro/steering/testing-guidelines.md`).

### New file `tests/test_codebuild_crud_batchgetprojects_unit.py`

Structure:

```python
"""
Unit tests for spec 0-0-48-codebuild-crud-policy-batchgetprojects-tag.

Sections:
  1. Module: codebuild-crud.yml by-name BatchGetProjects statement (Req 1, 2)
  2. Account template: policy names, outputs, exports (Req 3, 4)

Validates: Requirements 1.1-1.8, 2.1-2.4, 3.1-3.7, 4.1, 5.1-5.7, 5.9
"""
```

Shared data:

- `MODULE = PROJECT_ROOT / "templates/v2/modules/pipeline-policies/codebuild-crud.yml"`
- `COGNITO_MODULE = .../cognito-crud.yml`
- `PARENT = PROJECT_ROOT / "templates/v2/account/account-wide-infrastructure.yml"`
- `NEW_SID = "CodeBuildReadOwnDeploymentByName"`
- `EXPECTED_SUB = "arn:aws:codebuild:${AWS::Region}:${AWS::AccountId}:project/${!aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*"`
- `EXPECTED_RENDERED = "arn:aws:codebuild:us-east-2:123456789012:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*"`
- `PRESERVED_SNAPSHOTS`: a dict of Sid to the parsed statement, for `CodeBuildCreateWithTagMatch`, `CodeBuildManageWithTagMatch`, `CodeBuildTagOperations`, `LogGroupCRUDForCodeBuild`, and `DenyCodeBuildTagTampering`, copied from the module at commit `0aff18c` (D2).
- `POLICY_EXPORTS = ["CodeBuildCrud", "CognitoCrud", "SecretsReadDeployment", "SecretsReadApplication", "SecretsReadPrefix"]`, mapped to output logical IDs `<Policy>PolicyArn`.

Helpers:

- `statements()`: the parsed `Properties.PolicyDocument.Statement` list of the module.
- `render_sub(template_string)`: implements D1. Raises `AssertionError` on any placeholder other than `${AWS::Region}`, `${AWS::AccountId}`, or `${!...}`.
- `statement_block(raw_text, sid)`: the raw lines from the `- Sid: <sid>` line up to the next `- Sid:` line or the next comment banner (`# ----`), used for text checks.
- `sub_value(node)`: accepts `{"!Sub": ...}` or `{"Fn::Sub": ...}` (same as the existing test file).

Tests, section 1 (module):

| Test | Asserts | Req |
|------|---------|-----|
| `test_new_statement_exists_once` | Exactly one statement has `Sid == NEW_SID` | 1.1, 5.2 |
| `test_new_statement_effect_action_no_condition` | `Effect == "Allow"`, `Action == ["codebuild:BatchGetProjects"]`, no `Condition` key | 1.1, 5.2 |
| `test_new_statement_resource_exact` | `Resource == [{"Fn::Sub": EXPECTED_SUB}]` | 1.2, 5.2 |
| `test_new_statement_resource_renders` | `render_sub(EXPECTED_SUB-from-module) == EXPECTED_RENDERED` | 1.2, 5.3 |
| `test_new_statement_position` | Index of `CodeBuildCreateWithTagMatch` + 1 == index of `NEW_SID` == index of `CodeBuildManageWithTagMatch` - 1 | 1.4, 5.2 |
| `test_no_unconditioned_wide_batchgetprojects` | No Allow statement that lists `codebuild:BatchGetProjects` (or `codebuild:*`, `*`) without a `Condition` has a resource equal to `*`, or a rendered resource ending in `:project/*` | 1.3, 5.4 |
| `test_preserved_statements_unchanged` (parametrized over `PRESERVED_SNAPSHOTS`) | The statement with that Sid exists once and equals the snapshot | 2.1, 5.5 |
| `test_manage_statement_keeps_batchgetprojects` | `codebuild:BatchGetProjects` is in `CodeBuildManageWithTagMatch.Action` and its `Condition` is unchanged | 2.2, 5.5 |
| `test_only_one_statement_added` | The set of Sids equals the five snapshot Sids plus `NEW_SID` | 2.4 |
| `test_policy_properties_unchanged` | `ManagedPolicyName`, `Description`, and `Path` equal their current values, and `PolicyDocument.Version == "2012-10-17"` | 1.6, 2.3 |
| `test_module_is_resource_body_only` | Top-level keys are `{"Type", "Properties"}`; `Type == "AWS::IAM::ManagedPolicy"`; no `Resources` key | 1.6, 5.6 |
| `test_module_has_no_shorthand_tags` | No non-comment line matches `!(Sub|Ref|GetAtt|If|Join|Select|Split|ImportValue|FindInMap|Equals|Not|And|Or|Base64|Cidr|GetAZs)\b` | 1.6, 5.6 |
| `test_new_statement_has_no_logs_text` | No non-comment line of `statement_block(raw, NEW_SID)` contains `logs:` | 1.8, 5.7 |
| `test_header_states_tag_dependency` | The leading comment block mentions `OrgPrefix`, `RolePath`, `atlantis:ApplicationDeploymentId`, and `<Prefix>-<ProjectId>-<StageId>-*` | 1.7 |
| `test_new_statement_comment_warns_against_wildcard` | The comment banner directly above `NEW_SID` contains `project/*` and `plaintext` | 1.5 |

Tests, section 2 (account template):

| Test | Asserts | Req |
|------|---------|-----|
| `test_template_has_no_projectpipeline_text` | `"ProjectPipeline-"` is not in the raw template text | 3.7, 5.9 |
| `test_policy_export_names` (parametrized over `POLICY_EXPORTS`) | `sub_value(Outputs[<Policy>PolicyArn].Export.Name) == "${OrgPrefix}-ManagedPolicyForPipeline-<Policy>-Arn"`, and `Value` is `Ref` to the expected logical ID | 3.1, 3.2, 5.9 |
| `test_name_outputs_equal_module_policy_names` (parametrized over CodeBuild and Cognito) | `sub_value(Outputs[<X>CrudPolicyName].Value)` equals the module's `ManagedPolicyName["Fn::Sub"]`, and the output has no `Export` | 3.3, 3.6, 5.9 |
| `test_orgprefix_description_names_real_policy` | `Parameters.OrgPrefix.Description` contains `'ACME-ManagedPolicyForPipeline-CodeBuildCrud'` | 3.4, 5.9 |
| `test_module_policy_names_unchanged` | `codebuild-crud.yml` and `cognito-crud.yml` `ManagedPolicyName` are `${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud` and `${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud` | 3.6 |

The header version and date (4.1) are already covered by `TestTemplateHeader.test_version_line_is_v2_1_0_with_valid_recent_date` in the existing file, so the new file does not repeat it.

### Changes to `tests/test_secrets_read_managed_policy_unit.py` (5.8)

- Replace the comment above `EXISTING_OUTPUTS` with:

  ```python
  # Names that existed before spec 0-0-47 and must remain (Requirement 5.10, 8.8).
  # The export names were deliberately renamed from -ProjectPipeline- to
  # -ManagedPolicyForPipeline- in v0.0.48
  # (spec 0-0-48-codebuild-crud-policy-batchgetprojects-tag, Requirement 3.1).
  ```

- `EXISTING_OUTPUTS["CodeBuildCrudPolicyArn"] = "${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud-Arn"` and `EXISTING_OUTPUTS["CognitoCrudPolicyArn"] = "${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud-Arn"`. The two `*PolicyName` entries stay `None`.
- `TestTemplateOutputs.test_arn_output`: the expected export becomes `f"${{OrgPrefix}}-ManagedPolicyForPipeline-{info['policy']}-Arn"`.
- Rename `TestExistingContentPreserved.test_existing_export_names_unchanged` to `test_existing_export_names` with the docstring `"""Existing outputs keep their exports, under the v0.0.48 export names."""` (D5).

### Other existing tests (5.10)

- `tests/test_cloudwatch_logs_arn_form_unit.py`: `test_existing_statements_unchanged` (the `LogGroupCRUDForCodeBuild` snapshot) and `test_unchanged_modules_have_no_new_logs_statements` must still pass. The new statement adds no `logs:` action, so the logs Sid inventory for `codebuild-crud.yml` stays `["LogGroupCRUDForCodeBuild"]`. Rule B's allowlist entry for this file stays valid because the file still lists `logs:DescribeLogGroups` without a `*` grant.
- `tests/test_cfn_templates.py` runs cfn-lint on the templates. The parent template changes only string values. No new cfn-lint ignore is expected.
- The full suite must finish in under 30 seconds.

## Documentation Design (Requirement 6)

All prose is one line per paragraph (`.kiro/steering/markdown-format.md`). Existing blockquotes are kept, except the one replaced under D7.

### `docs/templates/v2/account/account-wide-infrastructure-README.md`

1. **Header** (6.9): `**Version:** v2.1.0/<implementation date>`.

2. **`OrgPrefix`** (6.7): the description sentence becomes `Organization-level prefix prepended to managed policy names for identification and grouping. For example, 'ACME' would produce policy names like 'ACME-ManagedPolicyForPipeline-CodeBuildCrud'.`

3. **`CloudFormationCodeBuildPolicy`** (6.1, 6.2): after the existing paragraph, add:

   ```markdown
   **Key Configuration:**

   - **Managed Policy Name:** `{OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud`
   - **Path:** The `RolePath` parameter
   - **Scope Tag Key:** `atlantis:ApplicationDeploymentId`
   - **Tag Value Format:** `<Prefix>-<ProjectId>-<StageId>`

   **Read by name (`Sid: CodeBuildReadOwnDeploymentByName`):** allows only `codebuild:BatchGetProjects` on `arn:aws:codebuild:{Region}:{AccountId}:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*`, with no tag condition. CloudFormation calls `BatchGetProjects` to check whether a project name is already taken before it creates the project, and a project that does not exist yet has no tags, so the tag-matched statements cannot allow that call. `BatchGetProjects` is also still allowed on tagged projects through the tag-matched statement.

   > **Important:** The read-by-name statement works only when the CloudFormation service role carries the `atlantis:ApplicationDeploymentId` tag and the project name starts with that value (`<Prefix>-<ProjectId>-<StageId>-`). A role without the tag is granted nothing.
   >
   > Name matching is by leading characters. Deployments whose IDs share a leading part (for example `acme-orders-prod` and `acme-orders-prod-test`) can read each other's project definitions, including plaintext environment variables, through this statement. Avoid deployment IDs that extend another deployment's ID.
   ```

   Keep the `**Module Source:**` line last in the section.

4. **`CloudFormationCognitoPolicy`** (6.3): after the existing paragraph, add the same `**Key Configuration:**` list with Managed Policy Name `{OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud`.

5. **`CodeBuildCrudPolicyArn`** and **`CognitoCrudPolicyArn`** (6.4, 6.5): set Export Name to `{OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud-Arn` and `{OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud-Arn`, Example Value to `arn:aws:iam::123456789012:policy/ACME-ManagedPolicyForPipeline-CodeBuildCrud` and `...-CognitoCrud`, and add under each table:

   ```markdown
   > **Note:** The ARN has the form `arn:aws:iam::{AccountId}:policy{RolePath}{PolicyName}`. With the default `RolePath` of `/` it is `policy/ACME-...`; with `/service-roles/` it is `policy/service-roles/ACME-...`. Copy the value from the output or export instead of building it by hand.
   ```

6. **`CodeBuildCrudPolicyName`** and **`CognitoCrudPolicyName`** (6.6): Example Value `ACME-ManagedPolicyForPipeline-CodeBuildCrud` and `ACME-ManagedPolicyForPipeline-CognitoCrud`. Add an `| Export | None (not exported) |` row to match the Secrets name outputs.

7. **The three `SecretsRead*PolicyArn` outputs** (6.5): Export Name `{OrgPrefix}-ManagedPolicyForPipeline-SecretsRead<Level>-Arn`. Example values are already correct.

8. **The `:699` note** (6.6, D7) becomes:

   ```markdown
   > **Note:** From v0.0.48, all five `*PolicyName` outputs report the real managed policy name (`{OrgPrefix}-ManagedPolicyForPipeline-<Policy>`). Earlier versions reported `{OrgPrefix}-ProjectPipeline-CodeBuildCrud` and `{OrgPrefix}-ProjectPipeline-CognitoCrud` for the CodeBuild and Cognito policies, which did not name a real policy. See [Migration from v0.0.47 names](#migration-from-v0047-names).
   ```

9. **`list-exports` example** (6.5, `:971`): `Exports[?Name=='ACME-ManagedPolicyForPipeline-SecretsReadDeployment-Arn'].Value`.

10. **New section** (6.9, D4), placed directly after the Outputs section:

    ```markdown
    ## Migration from v0.0.47 names

    v0.0.48 renamed the policy ARN exports and corrected two policy name outputs. The managed policies themselves were not renamed, and their ARNs did not change.

    | Output | v0.0.47 and earlier | v0.0.48 and later |
    |--------|---------------------|-------------------|
    | `CodeBuildCrudPolicyArn` (export) | `{OrgPrefix}-ProjectPipeline-CodeBuildCrud-Arn` | `{OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud-Arn` |
    | `CognitoCrudPolicyArn` (export) | `{OrgPrefix}-ProjectPipeline-CognitoCrud-Arn` | `{OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud-Arn` |
    | `SecretsReadDeploymentPolicyArn` (export) | `{OrgPrefix}-ProjectPipeline-SecretsReadDeployment-Arn` | `{OrgPrefix}-ManagedPolicyForPipeline-SecretsReadDeployment-Arn` |
    | `SecretsReadApplicationPolicyArn` (export) | `{OrgPrefix}-ProjectPipeline-SecretsReadApplication-Arn` | `{OrgPrefix}-ManagedPolicyForPipeline-SecretsReadApplication-Arn` |
    | `SecretsReadPrefixPolicyArn` (export) | `{OrgPrefix}-ProjectPipeline-SecretsReadPrefix-Arn` | `{OrgPrefix}-ManagedPolicyForPipeline-SecretsReadPrefix-Arn` |
    | `CodeBuildCrudPolicyName` (value) | `{OrgPrefix}-ProjectPipeline-CodeBuildCrud` | `{OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud` |
    | `CognitoCrudPolicyName` (value) | `{OrgPrefix}-ProjectPipeline-CognitoCrud` | `{OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud` |

    > **Important:** CloudFormation cannot remove an export that another stack imports. Before updating the account-wide stack, check each old export name for importers:
    >
    > ```bash
    > aws cloudformation list-imports --export-name ACME-ProjectPipeline-CodeBuildCrud-Arn
    > ```
    >
    > Repeat for the other four old names. A stack that is listed must switch to the new name (or to the policy ARN itself) before the account-wide stack is updated, otherwise the update fails and rolls back. Update any script that looks up an old export name or reads the old `*PolicyName` value.
    ```

    No template in this repository imports these exports, so pipeline stacks are not affected.

11. **"Prerequisites to Verify" section** (`:1000`): no change. It mentions `codebuild-crud.yml` only for its tag dependency, which still holds.

### `docs/templates/v2/account/README.md`

1. Under `### Centralized Pipeline Policies` (6.8), after the existing paragraph, add:

   ```markdown
   | Policy | Policy name | Tag that must match |
   |--------|-------------|---------------------|
   | CodeBuild CRUD | `${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud` | `atlantis:ApplicationDeploymentId` (`<Prefix>-<ProjectId>-<StageId>`); `BatchGetProjects` is also allowed on projects named `<Prefix>-<ProjectId>-<StageId>-*` |
   | Cognito CRUD | `${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud` | `atlantis:ApplicationDeploymentId` (`<Prefix>-<ProjectId>-<StageId>`) |

   Policy ARNs are exported as `${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud-Arn` and `${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud-Arn` and are passed to the `CloudFormationSvcRoleIncludeManagedPolicyArns` pipeline parameter.
   ```

2. In `### Secrets Read Managed Policies` (6.5), change `${OrgPrefix}-ProjectPipeline-SecretsRead<Level>-Arn` to `${OrgPrefix}-ManagedPolicyForPipeline-SecretsRead<Level>-Arn`.

After these edits, `ProjectPipeline-` appears only in the migration section and the replaced note of the Account README (6.10). A check with `grep -n "ProjectPipeline-" docs/templates/v2/account/*.md` confirms it.

## Changelog Design (Requirement 7)

Append under `## v0.0.48 (unreleased)` (D6). The symptom is described without naming the validation phase (7.1, Decision 6).

Append to `### Fixed`:

```markdown
- **CodeBuild CRUD Policy: Read Projects by Name** [Spec: 0-0-48-codebuild-crud-policy-batchgetprojects-tag](.kiro/specs/0-0-48-codebuild-crud-policy-batchgetprojects-tag/) addresses [#14](https://github.com/63Klabs/atlantis-sam-templates/issues/14) and [#15](https://github.com/63Klabs/atlantis-sam-templates/issues/15) - Stacks that add an `AWS::CodeBuild::Project` through a pipeline that attaches the account-wide CodeBuild CRUD policy failed with `AccessDenied` for `codebuild:BatchGetProjects` on the new project, because the policy allowed that action only on projects that already carry the `atlantis:ApplicationDeploymentId` tag, and a project that does not exist yet has no tags. The policy now also allows `BatchGetProjects` on projects whose name starts with the caller's deployment ID. No other permission changed. A follow-up audit of all `pipeline-policies` managed policies is tracked in [#18](https://github.com/63Klabs/atlantis-sam-templates/issues/18).
  - Modules: pipeline-policies/codebuild-crud.yml - Added `CodeBuildReadOwnDeploymentByName` (`codebuild:BatchGetProjects` on `project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*`, no tag condition); `CodeBuildManageWithTagMatch` is unchanged
  - Account: account-wide-infrastructure.yml v2.1.0 - Policy names corrected from `ProjectPipeline-` to the real `ManagedPolicyForPipeline-` names in the `OrgPrefix` description and the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` outputs, and the five policy exports renamed (see Breaking Changes); date-only header bump, development mode
  - Documentation: account-wide-infrastructure-README.md, account/README.md - Corrected the CodeBuild and Cognito policy names, ARN examples (including `RolePath`), and export names; documented the read-by-name statement and its tag and naming requirements; added a migration section
```

Add `### Breaking Changes` between `### Fixed` and `### Update-Time Notes`:

```markdown
### Breaking Changes
- **Account: account-wide-infrastructure.yml v2.1.0** [Spec: 0-0-48-codebuild-crud-policy-batchgetprojects-tag](.kiro/specs/0-0-48-codebuild-crud-policy-batchgetprojects-tag/) - The five policy ARN exports were renamed from `<OrgPrefix>-ProjectPipeline-<Policy>-Arn` to `<OrgPrefix>-ManagedPolicyForPipeline-<Policy>-Arn` (`CodeBuildCrud`, `CognitoCrud`, `SecretsReadDeployment`, `SecretsReadApplication`, `SecretsReadPrefix`), and the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` output values changed from `<OrgPrefix>-ProjectPipeline-<Policy>` to the real policy names `<OrgPrefix>-ManagedPolicyForPipeline-<Policy>`. The old output values never named a real policy. No template in this repository imports these exports. A stack that imports an old export name blocks the account-wide stack update until it is switched to the new name. Applied in place per the template's development-mode governance (v2.1.0, PATCH 0); no new versioned file.
  - **Migration Guide:** [docs/templates/v2/account/account-wide-infrastructure-README.md#migration-from-v0047-names](docs/templates/v2/account/account-wide-infrastructure-README.md#migration-from-v0047-names)
```

Append to `### Update-Time Notes`:

```markdown
- **CodeBuild CRUD policy and renamed policy exports** [Spec: 0-0-48-codebuild-crud-policy-batchgetprojects-tag](.kiro/specs/0-0-48-codebuild-crud-policy-batchgetprojects-tag/)
  - If you host the templates and modules in your own S3 bucket, sync `templates/v2/modules/pipeline-policies/codebuild-crud.yml` first. An update from an unsynced bucket succeeds but keeps the old policy
  - Before the update, run `aws cloudformation list-imports --export-name <old name>` for each of the five old `-ProjectPipeline-` export names. The update fails for any export that another stack imports. Switch importers and scripts to the new names first
  - Then update the account-wide stack (`account-wide-infrastructure.yml`) in each account. Pipeline stacks need no update; attached roles get the new statement immediately
  - The read-by-name statement requires the `atlantis:ApplicationDeploymentId` tag on the pipeline CloudFormation service role and project names that start with `<Prefix>-<ProjectId>-<StageId>-`
```

Existing changelog text is not modified.

## Release Verification Design (Requirement 8)

Run by the maintainer in a test account they choose, after the module and template are published (or synced to a test bucket). `ACME`, `us-east-2`, and `123456789012` stand for the real values. Record every result in `task-notes.md` (8.7).

1. **Before the update: exports are safe to rename** (8.5).

   ```bash
   for p in CodeBuildCrud CognitoCrud SecretsReadDeployment SecretsReadApplication SecretsReadPrefix; do
     echo "== ACME-ProjectPipeline-$p-Arn"
     aws cloudformation list-imports --export-name "ACME-ProjectPipeline-$p-Arn" 2>&1
   done
   ```

   Expected for each: an error saying the export is not imported by any stack, or an empty `Imports` list. Any listed stack stops the procedure.

2. **Optional reproduction before the update** (8.3). With the old policy still in place, create a change set for a test stack that adds a project named `<deployment id>-Test`, using a pipeline CloudFormation service role that carries the tag and has the policy attached. Record whether the change set fails (`aws cloudformation describe-events --change-set-name <arn>`) or whether the denial appears only on execution. Delete the change set and any partly created stack.

3. **Update the account-wide stack** with a change set. Expect `Modify` on `CloudFormationCodeBuildPolicy` with `Replacement: False` and output changes only. Execute it.

4. **The deployed statement is correct** (8.1).

   ```bash
   ARN=$(aws cloudformation list-exports \
     --query "Exports[?Name=='ACME-ManagedPolicyForPipeline-CodeBuildCrud-Arn'].Value" --output text)
   VER=$(aws iam get-policy --policy-arn "$ARN" --query 'Policy.DefaultVersionId' --output text)
   aws iam get-policy-version --policy-arn "$ARN" --version-id "$VER" \
     --query "PolicyVersion.Document.Statement[?Sid=='CodeBuildReadOwnDeploymentByName']"
   ```

   Expected `Resource`: `arn:aws:codebuild:us-east-2:123456789012:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*`. A literal `${!aws:...}` or a missing variable fails the gate. If the CLI prints a URL-encoded document, decode it before comparing.

5. **Exports and name outputs after the update** (8.5).

   ```bash
   aws cloudformation list-exports --query "Exports[?contains(Name, 'ProjectPipeline-') || contains(Name, 'ManagedPolicyForPipeline-')].Name"
   aws cloudformation describe-stacks --stack-name <account-wide stack> \
     --query "Stacks[0].Outputs[?ends_with(OutputKey, 'PolicyName')].[OutputKey,OutputValue]"
   aws iam get-policy --policy-arn "arn:aws:iam::123456789012:policy<RolePath>ACME-ManagedPolicyForPipeline-CodeBuildCrud"
   ```

   Expected: five `ManagedPolicyForPipeline-` names and no `ProjectPipeline-` policy export names; each `*PolicyName` value is found by `get-policy` under the stack's `RolePath`.

6. **The fix works** (8.2). Create and execute a change set for the test stack that adds `<deployment id>-Test`, using the tagged pipeline CloudFormation service role. Expected: the change set succeeds and execution creates the project, with no `AccessDenied` for `codebuild:BatchGetProjects`.

7. **No wider access** (8.4).

   ```bash
   aws iam simulate-principal-policy \
     --policy-source-arn <tagged CloudFormation service role ARN> \
     --action-names codebuild:BatchGetProjects \
     --resource-arns \
       "arn:aws:codebuild:us-east-2:123456789012:project/<deployment id>-Test" \
       "arn:aws:codebuild:us-east-2:123456789012:project/<another deployment id>-Test" \
     --context-entries "ContextKeyName=aws:PrincipalTag/atlantis:ApplicationDeploymentId,ContextKeyValues=<deployment id>,ContextKeyType=string"
   ```

   Expected: `allowed` for the role's own name and `implicitDeny` for the other deployment's name. Run it again with the context entry omitted against a role that has no tag: `implicitDeny` for both. The simulator's handling of principal tags in `Resource` is not confirmed by AWS documentation. If its result is inconclusive, confirm 8.4 by repeating step 6 with a project named for another deployment ID and expecting `AccessDenied`.

8. **Clean up** (8.6). Delete the test stack (and so the test project) and any remaining change sets.

The release does not proceed until steps 1, 4, 5, 6, and 7 pass (8.7).

## Error Handling and Failure Modes

| Case | Behavior |
|------|----------|
| A stack imports an old export name | The account-wide stack update fails and rolls back; nothing changes. Fix: switch the importer to the new name (or the ARN), then update. |
| Self-hosted module bucket not synced | The update succeeds, the exports are renamed, but the policy keeps the old statements. Step 4 of the release verification catches it. Fix: sync, then update again. |
| The CloudFormation service role has no `atlantis:ApplicationDeploymentId` tag | The new statement matches nothing and the original `AccessDenied` remains. The README note states the requirement. |
| The project name does not start with the deployment ID | Same as above for that project. Atlantis naming requires the prefix. |
| `Fn::Sub` renders the variable incorrectly | Unit test `test_new_statement_resource_renders` and release step 4 catch it. |
| Another action is denied once `BatchGetProjects` is allowed | Not widened in this spec. Record it in `task-notes.md` and add it to #18. |

## Security Considerations

- The only new grant is a single read action, `codebuild:BatchGetProjects`, on projects named with the caller's own deployment ID, in the stack's account and Region. It has no tag condition because the target project may not exist yet. It never uses `project/*`, because `BatchGetProjects` returns plaintext environment variables. A unit test blocks a future widening.
- Fail closed: a missing principal tag leaves the variable without a value, and IAM then matches no resource.
- Residual risk: deployment IDs that extend another deployment's ID can read each other's project definitions. This is the same limit as every other name-scoped statement in the repository, and the README documents it.
- No trust policy, permissions boundary, write action, or Deny changes. `DenyCodeBuildTagTampering` is unchanged.
- The export rename and output corrections change identifiers only. The managed policies, their ARNs, and their attachments do not change.
- #18 records further leads (for example the Deny on `cognito-idp:UntagResource` that cannot apply). None are fixed here.

## Rollout and Rollback

1. Merge, then publish the module and templates through the normal release process to the `63klabs` bucket and its regional mirrors.
2. Maintainer release verification (Requirement 8) in a test account.
3. Announce through the CHANGELOG. Admins check `list-imports`, then update the account-wide stack in each account.

Rollback: revert the module and template files and update the account-wide stack again. The policy returns to the previous statements and the old export names return. If a stack started importing a new export name in the meantime, it blocks the rollback in the same way, so switch it back first.

## Task Ordering (input to tasks.md)

1. Write `tests/test_codebuild_crud_batchgetprojects_unit.py` and confirm the new-statement and template tests fail on the current code while the snapshot tests pass.
2. Add the header comment and the `CodeBuildReadOwnDeploymentByName` statement to `codebuild-crud.yml`.
3. Change the account template lines (header date, `OrgPrefix` description, five export names, two name outputs).
4. Update `tests/test_secrets_read_managed_policy_unit.py` (export names, comment, test rename).
5. Run the full suite with `.venv`, including cfn-lint and the sibling `test_cloudwatch_logs_arn_form_unit.py`.
6. Final required task: update the Account README and the Account category README, and add the CHANGELOG entries.
7. Release verification (maintainer, after publish): Requirement 8, recorded in `task-notes.md`.
