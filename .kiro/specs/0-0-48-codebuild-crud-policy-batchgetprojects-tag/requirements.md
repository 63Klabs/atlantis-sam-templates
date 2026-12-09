# Requirements Document

**Spec:** v0.0.48 CodeBuild CRUD policy: allow `BatchGetProjects` by project name

## Introduction

The account-wide managed policy `<OrgPrefix>-ManagedPolicyForPipeline-CodeBuildCrud` lets a pipeline's CloudFormation service role manage CodeBuild projects, scoped by the `atlantis:ApplicationDeploymentId` tag (attribute-based access control, ABAC). It grants `codebuild:BatchGetProjects` only under the condition that the project's `aws:ResourceTag/atlantis:ApplicationDeploymentId` equals the caller's principal tag. A project that is about to be created has no tags, so the call that checks whether the project name already exists is denied, and the stack operation fails with `AccessDenied`. Every application that adds an `AWS::CodeBuild::Project` through a pipeline that attaches this policy is affected, including apps built from `atlantis-starter-03-serverless-codebuild-container`.

This spec covers four changes:

- Add one statement to `templates/v2/modules/pipeline-policies/codebuild-crud.yml` that allows only `codebuild:BatchGetProjects` on projects whose name starts with the caller's deployment ID, with no tag condition.
- Rename the five policy ARN exports in `templates/v2/account/account-wide-infrastructure.yml` from `-ProjectPipeline-` to `-ManagedPolicyForPipeline-`.
- Replace the wrong `ProjectPipeline-` policy names with the real `ManagedPolicyForPipeline-` names in the `OrgPrefix` description, the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` output values, and the account-wide documentation, without renaming any managed policy.
- Add tests, changelog entries, and a release verification procedure.

Every existing statement in the module stays unchanged, including the existing `BatchGetProjects` grant under the tag condition, so no role loses access.

- **GitHub Issue**: [#14](https://github.com/63Klabs/atlantis-sam-templates/issues/14). Also addresses [#15](https://github.com/63Klabs/atlantis-sam-templates/issues/15) (policy name in docs and in the `CodeBuildCrudPolicyName` output).
- **Type**: fix
- **Plan**: [PLAN.md](PLAN.md) (locked 2026-12-08, Decisions 1 to 7)
- **Spin-off**: [#18](https://github.com/63Klabs/atlantis-sam-templates/issues/18) (audit of all `pipeline-policies` managed policies)
- **Related**: [#16](https://github.com/63Klabs/atlantis-sam-templates/issues/16) (codebuild-crud log group scope), [#17](https://github.com/63Klabs/atlantis-sam-templates/issues/17) (narrow `logs:*`), `63Klabs/atlantis-starter-03-serverless-codebuild-container#3` (starter documentation)

## Glossary

- **Deployment ID**: `<Prefix>-<ProjectId>-<StageId>`. It is the value of the `atlantis:ApplicationDeploymentId` tag on the pipeline's CloudFormation service role, and the leading part of every Atlantis resource name for that deployment.
- **By-name statement**: the new statement with Sid `CodeBuildReadOwnDeploymentByName`.
- **Tag statements**: the existing statements `CodeBuildCreateWithTagMatch`, `CodeBuildManageWithTagMatch`, and `CodeBuildTagOperations`.
- **Module**: `templates/v2/modules/pipeline-policies/codebuild-crud.yml`, the body of the managed policy resource.
- **Account template**: `templates/v2/account/account-wide-infrastructure.yml` (header `v2.1.0`, PATCH 0, development mode).
- **Policy exports**: the five exports of the account template that carry policy ARNs: `CodeBuildCrud`, `CognitoCrud`, `SecretsReadDeployment`, `SecretsReadApplication`, `SecretsReadPrefix`. Each is currently `${OrgPrefix}-ProjectPipeline-<Policy>-Arn`.
- **Account README**: `docs/templates/v2/account/account-wide-infrastructure-README.md`.
- **Account category README**: `docs/templates/v2/account/README.md`.
- **Test suite**: the fast unit tests under `tests/`, run with the repository `.venv`.

## Verified Behavior

These facts were confirmed during planning (PLAN.md Sections 2 and 3) and drive the requirements:

1. `codebuild:BatchGetProjects` appears only in `CodeBuildManageWithTagMatch` (`codebuild-crud.yml:37-47`), under the `aws:ResourceTag/atlantis:ApplicationDeploymentId` condition. No other statement in the module names the action.
2. IAM policy variables are allowed in the `Resource` element after the fifth colon of the ARN. A variable that has no value matches no resource, so a role without the `atlantis:ApplicationDeploymentId` tag gets no access from a statement scoped this way (IAM policy variables documentation).
3. `BatchGetProjects` supports project resource-level permissions, and AWS shows it scoped as `arn:aws:codebuild:<region>:<account>:project/<name pattern>`.
4. `BatchGetProjects` returns plaintext environment variables of each project, so the read must stay scoped by name and must not use `project/*`.
5. `AWS::Include` does not support YAML shorthand tags. `Fn::Sub` with `${!...}` leaves the IAM variable in the rendered policy.
6. The CloudFormation pre-deployment validation documentation lists `AWS::CodeBuild::Project` as unsupported. Whether the denied call comes from validation or from the CodeBuild resource handler's own already-exists check is not verified. The fix does not depend on the answer.
7. The module has no dedicated test today. `tests/test_cloudwatch_logs_arn_form_unit.py` pins the `LogGroupCRUDForCodeBuild` statement and scans `modules/pipeline-policies` for `logs:` text outside comments.
8. `tests/test_secrets_read_managed_policy_unit.py` pins the old export names (`EXISTING_OUTPUTS` and `TestTemplateOutputs.test_arn_output`) and accepts only the header version `v2.1.0` with a valid recent date.
9. No template in `templates/v2` uses `Fn::ImportValue` on a policy export, and a code search of the public `63Klabs` repositories finds the old export names only in this repository.
10. CloudFormation does not allow an exported output value to be modified or deleted while another stack imports it.
11. The real managed policy names are `<OrgPrefix>-ManagedPolicyForPipeline-CodeBuildCrud` and `<OrgPrefix>-ManagedPolicyForPipeline-CognitoCrud`, under the `RolePath` path. The account template gives `ProjectPipeline-` names in the `OrgPrefix` description (`:159`) and the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` output values (`:532`, `:545`). The README repeats them in the `OrgPrefix` description, two example ARNs, and two output examples, and its CodeBuild and Cognito resource sections give no name.
12. The account template header comment block (lines 1-40) does not name the exports or the policy names.

## Out of Scope

- Renaming any managed policy, or changing any text in the account template other than the five export names, the two `*PolicyName` output values, the `OrgPrefix` description example, and the header date.
- The log group scope of `LogGroupCRUDForCodeBuild` (tracked in #16) and narrowing `logs:*` in pipeline roles (tracked in #17).
- The audit of all `pipeline-policies` managed policies and any fix it leads to (tracked in #18).
- Any change to `cloudformation-svc-role.yml`, pipeline templates, or other modules.
- Changes to starter repositories (tracked in `atlantis-starter-03-serverless-codebuild-container#3`).
- Mitigating name overlap between deployments whose IDs share a leading part (for example `acme-orders-prod` and `acme-orders-prod-test`). This is documented, not fixed.

## Requirements

### 1. Read-by-Name Statement in the CodeBuild CRUD Module

**User Story:** As a developer whose application adds a CodeBuild project through a pipeline, I want the pipeline's CloudFormation service role to be allowed to check for an existing project of the same name, so that creating the project no longer fails with `AccessDenied` on `codebuild:BatchGetProjects`.

#### Acceptance Criteria

1.1 THE module SHALL contain exactly one statement with Sid `CodeBuildReadOwnDeploymentByName`, Effect `Allow`, Action `codebuild:BatchGetProjects` and no other action, and no `Condition`.

1.2 THE Resource of the by-name statement SHALL be a single-element list containing `Fn::Sub: "arn:aws:codebuild:${AWS::Region}:${AWS::AccountId}:project/${!aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*"`, so the rendered policy contains `arn:aws:codebuild:<region>:<account>:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*`.

1.3 THE by-name statement SHALL NOT grant `codebuild:BatchGetProjects` on `*`, on `project/*`, or on any ARN whose project name part does not start with the policy variable.

1.4 THE by-name statement SHALL be placed between `CodeBuildCreateWithTagMatch` and `CodeBuildManageWithTagMatch`.

1.5 THE by-name statement SHALL be preceded by a comment banner, in the style of the neighboring statements, that states: the existence check runs before the project exists, so the project has no tags and `aws:ResourceTag` cannot match; the statement scopes by name using the caller's deployment ID tag; a caller without the tag gets no match; the scope must not be widened to `project/*` because `BatchGetProjects` returns plaintext environment variables; and `BatchGetProjects` also stays in `CodeBuildManageWithTagMatch` on purpose.

1.6 THE module SHALL use long-form intrinsic functions only (no `!Sub`, `!Ref`), SHALL NOT declare a logical ID or a `Resources:` wrapper, and SHALL keep `Version: "2012-10-17"` on the policy document.

1.7 THE module header comment SHALL keep the existing parent contract (`OrgPrefix`, `RolePath`) and SHALL add a statement that the policy relies on the `atlantis:ApplicationDeploymentId` tag being present on the CloudFormation service role and on project names starting with the deployment ID.

1.8 NO non-comment line of the by-name statement SHALL contain the text `logs:`.

### 2. Existing Statements and Scope Preserved

**User Story:** As an account administrator, I want the change to add access only for the project-existence check, so that no role gains or loses any other CodeBuild or logs permission.

#### Acceptance Criteria

2.1 THE statements `CodeBuildCreateWithTagMatch`, `CodeBuildManageWithTagMatch`, `CodeBuildTagOperations`, `LogGroupCRUDForCodeBuild`, and `DenyCodeBuildTagTampering` SHALL remain in the module with the same Sid, Effect, Action, Resource, and Condition as at the start of this spec.

2.2 THE `CodeBuildManageWithTagMatch` statement SHALL still list `codebuild:BatchGetProjects` with its existing `aws:ResourceTag` condition.

2.3 THE managed policy name, description, and path properties SHALL remain unchanged.

2.4 THE only added statement in the module SHALL be the by-name statement.

### 3. Policy Export Names, Name Outputs, and Description

**User Story:** As an account administrator, I want the exported policy ARN names, the policy name outputs, and the parameter description to use the real managed policy names, so that I can find the policy in IAM from any of them.

#### Acceptance Criteria

3.1 IN the account template, THE `Export.Name` of each of the following outputs SHALL change from `${OrgPrefix}-ProjectPipeline-<Policy>-Arn` to `${OrgPrefix}-ManagedPolicyForPipeline-<Policy>-Arn`:
- `CodeBuildCrudPolicyArn` (`CodeBuildCrud`)
- `CognitoCrudPolicyArn` (`CognitoCrud`)
- `SecretsReadDeploymentPolicyArn` (`SecretsReadDeployment`)
- `SecretsReadApplicationPolicyArn` (`SecretsReadApplication`)
- `SecretsReadPrefixPolicyArn` (`SecretsReadPrefix`)

3.2 THE `Value` and `Description` of each of the five outputs in 3.1 SHALL remain unchanged.

3.3 THE `Value` of the `CodeBuildCrudPolicyName` output SHALL change from `${OrgPrefix}-ProjectPipeline-CodeBuildCrud` to `${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud`, and the `Value` of the `CognitoCrudPolicyName` output SHALL change from `${OrgPrefix}-ProjectPipeline-CognitoCrud` to `${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud`. Each new value SHALL equal the `ManagedPolicyName` string of the matching module. Their `Description` SHALL remain unchanged, and they SHALL remain without an `Export`.

3.4 THE `OrgPrefix` parameter description SHALL change its example from `'ACME-ProjectPipeline-CodeBuildCrud'` to `'ACME-ManagedPolicyForPipeline-CodeBuildCrud'`. Its type, default, pattern, and constraints SHALL remain unchanged.

3.5 EVERY other parameter, resource, condition, and output of the account template SHALL remain unchanged.

3.6 NO managed policy name created by any module SHALL change.

3.7 THE text `ProjectPipeline-` SHALL NOT appear in the account template after the change. (The CodePipeline logical ID `ProjectPipeline` in the pipeline templates is unrelated and stays.)

### 4. Account Template Header

**User Story:** As a maintainer, I want the header of the account template to record the change date, so that the change is visible and deployment tooling sees a changed template.

#### Acceptance Criteria

4.1 THE account template header line SHALL change only its date to the date the change is made, in `YYYY-MM-DD` format, and its version SHALL remain `v2.1.0`.

4.2 THE account template header comment block SHALL otherwise remain unchanged (Verified Behavior 12).

### 5. Tests

**User Story:** As a maintainer, I want fast unit tests that lock the new statement, the preserved statements, and the new export names, so that a later edit cannot widen the read or revert the names unnoticed.

#### Acceptance Criteria

5.1 A new file `tests/test_codebuild_crud_batchgetprojects_unit.py` SHALL contain unit tests that load the module with the helpers in `tests/cfn_test_utils.py`, with no property-based tests.

5.2 THE tests SHALL assert that: exactly one statement has Sid `CodeBuildReadOwnDeploymentByName`; its Action is exactly `["codebuild:BatchGetProjects"]`; it has no `Condition`; its Resource is exactly the single `Fn::Sub` string in 1.2; and its position is between `CodeBuildCreateWithTagMatch` and `CodeBuildManageWithTagMatch`.

5.3 THE tests SHALL assert that the Resource, after the `Fn::Sub` escape is applied (`${!` becomes `${`) and the region and account tokens are replaced, equals `arn:aws:codebuild:<region>:<account>:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*`.

5.4 THE tests SHALL assert that no statement in the module allows `codebuild:BatchGetProjects` on `*` or `project/*` without a `Condition`.

5.5 THE tests SHALL assert that the five statements named in 2.1 equal a snapshot of their current definitions, and that `codebuild:BatchGetProjects` is still an action of `CodeBuildManageWithTagMatch`.

5.6 THE tests SHALL assert that the module has no `Resources:` wrapper, no logical ID, and no shorthand tag text (`!Sub`, `!Ref`, `!GetAtt`).

5.7 THE tests SHALL assert that the by-name statement text contains no `logs:` outside comments (1.8).

5.8 THE expectations in `tests/test_secrets_read_managed_policy_unit.py` for the five export names (`EXISTING_OUTPUTS` and `TestTemplateOutputs.test_arn_output`) SHALL be changed to the new `-ManagedPolicyForPipeline-` names, and the comment above `EXISTING_OUTPUTS` SHALL say that the export names were deliberately renamed in v0.0.48 and cite this spec.

5.9 A test SHALL assert that the account template text contains no `ProjectPipeline-`, that every policy export name is `${OrgPrefix}-ManagedPolicyForPipeline-<Policy>-Arn`, that the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` output values equal the `ManagedPolicyName` strings of `codebuild-crud.yml` and `cognito-crud.yml`, and that the `OrgPrefix` description names `ACME-ManagedPolicyForPipeline-CodeBuildCrud`.

5.10 THE full test suite SHALL pass, including `tests/test_cloudwatch_logs_arn_form_unit.py` and the header test in `tests/test_secrets_read_managed_policy_unit.py`, and SHALL complete in under 30 seconds.

### 6. Template Documentation

**User Story:** As an administrator reading the account README, I want the real policy names, ARNs, and export names, and a clear note where the template outputs differ, so that I can find the policy in IAM and pass its ARN to a pipeline.

#### Acceptance Criteria

6.1 IN the Account README `CloudFormationCodeBuildPolicy` section, THE text SHALL describe the by-name read statement and SHALL add Key Configuration lines in the layout of the Secrets sections: Managed Policy Name `{OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud`, Path (the `RolePath` parameter), and Scope Tag Key `atlantis:ApplicationDeploymentId`.

6.2 THE same section SHALL contain a blockquote that states: the policy reads projects by name, `<deployment id>-*`, in addition to the tag-matched grant; the CloudFormation service role must carry the `atlantis:ApplicationDeploymentId` tag; projects must be named with the deployment ID; and deployments whose IDs share a leading part (for example `acme-orders-prod` and `acme-orders-prod-test`) can read each other's project definitions through this statement.

6.3 IN the Account README `CloudFormationCognitoPolicy` section, THE text SHALL add the same Key Configuration lines with Managed Policy Name `{OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud`.

6.4 THE example ARNs of the `CodeBuildCrudPolicyArn` and `CognitoCrudPolicyArn` outputs SHALL be `arn:aws:iam::123456789012:policy/ACME-ManagedPolicyForPipeline-CodeBuildCrud` and `arn:aws:iam::123456789012:policy/ACME-ManagedPolicyForPipeline-CognitoCrud`, with a blockquote stating that the form is `policy{RolePath}{Name}`, that the path appears when `RolePath` is not `/`, and that the ARN should be copied from the output or export.

6.5 THE Export Name rows of the five policy outputs and the `aws cloudformation list-exports` example in the Account README SHALL use the new `-ManagedPolicyForPipeline-` names. THE Account category README export pattern for the Secrets policies SHALL use the new name.

6.6 THE example values of the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` outputs SHALL be `ACME-ManagedPolicyForPipeline-CodeBuildCrud` and `ACME-ManagedPolicyForPipeline-CognitoCrud`. THE existing note that says these outputs report a `ProjectPipeline-` value SHALL be replaced by a note that, from v0.0.48, all five `*PolicyName` outputs report the real managed policy name.

6.7 THE Account README `OrgPrefix` description SHALL match the corrected template description (3.4).

6.8 THE Account category README SHALL list the two real policy names in its policy overview, in the layout of the Secrets table.

6.9 THE Account README SHALL carry the updated header date and a note that the five policy export names and the two `*PolicyName` output values changed in v0.0.48, giving the old and new forms.

6.10 THE text `ProjectPipeline-` SHALL NOT appear in the Account README or the Account category README, except in the note required by 6.9.

6.11 ALL existing blockquotes in the edited documents SHALL be preserved, except the note replaced under 6.6, and the edits SHALL follow `.kiro/steering/markdown-format.md` and `.kiro/steering/documentation-end-user-cfn-templates.md`.

### 7. Changelog

**User Story:** As a maintainer and as a user reading release notes, I want the change, the breaking export rename, and the update steps recorded under the unreleased version.

#### Acceptance Criteria

7.1 THE `CHANGELOG.md` SHALL contain, under `## v0.0.48 (unreleased)`, a `### Fixed` entry that links to this spec, states that it addresses [#14], names `codebuild-crud.yml`, and describes the symptom as `AccessDenied` for `codebuild:BatchGetProjects` on a project that does not exist yet, without stating whether it occurs during validation or at resource creation.

7.2 THE `### Fixed` entry SHALL contain a sub-item for the policy name corrections (the `OrgPrefix` description, the two `*PolicyName` output values, and the README), stating that it addresses [#15].

7.3 THE `CHANGELOG.md` SHALL contain, under `## v0.0.48 (unreleased)`, a `### Breaking Changes` entry for the five renamed exports and the two changed `*PolicyName` output values, with the old and new value of each, a statement that no template in this repository imports the exports, a statement that the old output values did not name a real policy, and a statement that the change was applied in place under the template's development-mode governance (v2.1.0, PATCH 0).

7.4 THE `CHANGELOG.md` SHALL contain, under `## v0.0.48 (unreleased)`, `### Update-Time Notes` that state:
- Sync the module to the S3 module bucket first (a self-hosted bucket must be synced before the update, otherwise the update succeeds and changes nothing).
- Then update the account-wide stack in each account. Pipeline stacks need no update.
- The CloudFormation service role must carry the `atlantis:ApplicationDeploymentId` tag, and project names must start with the deployment ID.
- Before the update, run `aws cloudformation list-imports --export-name <old name>` for each of the five old export names. The update fails for any export that another stack imports. Update any private importer or script to the new name.

7.5 THE `### Fixed` entry SHALL mention [#18] as the follow-up audit of all `pipeline-policies` managed policies.

7.6 THE entries SHALL follow `.kiro/steering/changelog.md`.

7.7 THE documentation and changelog updates SHALL be the final required task in `tasks.md`.

### 8. Release Verification

**User Story:** As a maintainer, I want to confirm the change in a deployed account, so that the release is known to fix the failure and the rename is known to be safe before the release is published.

#### Acceptance Criteria

8.1 AFTER the module is synced and the account-wide stack is updated in a test account, THE deployed managed policy `<OrgPrefix>-ManagedPolicyForPipeline-CodeBuildCrud` SHALL contain a statement with Sid `CodeBuildReadOwnDeploymentByName` whose `Resource` is `arn:aws:codebuild:<region>:<account>:project/${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*` (read with `aws iam get-policy-version`).

8.2 AFTER the update in 8.1, a change set that adds an `AWS::CodeBuild::Project` named `<deployment id>-Test`, created by a pipeline CloudFormation service role that carries the `atlantis:ApplicationDeploymentId` tag and has the policy attached, SHALL succeed, and executing it SHALL create the project with no `AccessDenied` for `codebuild:BatchGetProjects`.

8.3 THE result of 8.2 SHALL record where the denial occurred before the fix (change set creation or resource creation), or state that it could not be reproduced, in `task-notes.md`.

8.4 AFTER the update in 8.1, a role without the `atlantis:ApplicationDeploymentId` tag, or with a different tag value, SHALL NOT be allowed `codebuild:BatchGetProjects` on a project named `<deployment id>-Test` through the by-name statement.

8.5 BEFORE the update in 8.1, `aws cloudformation list-imports --export-name <old name>` SHALL report no importing stack for each of the five old export names. AFTER the update, `aws cloudformation list-exports` SHALL show the five new names and none of the old names, and the `CodeBuildCrudPolicyName` and `CognitoCrudPolicyName` output values SHALL name policies that `aws iam get-policy` finds under `RolePath`.

8.6 THE release verification SHALL be run only by the maintainer, who chooses the account. It SHALL make no change other than the stack updates in 8.1 and 8.2, the test project, and a change set that is deleted after inspection. The test project SHALL be deleted afterward.

8.7 THE results SHALL be recorded in `task-notes.md`, and the release SHALL NOT proceed until 8.1, 8.2, 8.4, and 8.5 pass.

## Open Items to Carry into Design

- How the tests load the module and the parent template (the helpers in `tests/cfn_test_utils.py` and the patterns in `tests/test_secrets_read_managed_policy_unit.py`), and how they simulate `Fn::Sub` for 5.3.
- How 5.5 stores the snapshot of the five preserved statements without making the test brittle to comment-only edits.
- How to read `tasks.md` and `task-notes.md` for the verification in 8.3 to 8.5 without requiring the maintainer to know every pipeline name in advance. The commands must be read-only except for the steps named in 8.6.
- Whether the Account README needs a short migration paragraph for the export rename in addition to the changelog (6.9 asks only for a note).
