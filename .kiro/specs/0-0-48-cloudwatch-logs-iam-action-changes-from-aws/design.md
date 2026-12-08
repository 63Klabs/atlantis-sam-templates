# Design Document

**Spec:** v0.0.48 CloudWatch Logs IAM Action Changes from AWS

## Overview

This design implements [requirements.md](requirements.md) and the locked [PLAN.md](PLAN.md). It adds six IAM statements across six modules, bumps seven consuming template versions, adds one test file, updates two existing tests, and updates documentation.

| File | Change |
|------|--------|
| `templates/v2/modules/pipeline/codebuild-service-role.yml` | Add `AllowCodeBuildToManageItsLogGroup` |
| `templates/v2/modules/pipeline/postdeploy-service-role.yml` | Add `AllowPostDeployToManageItsLogGroup` |
| `templates/v2/modules/pipeline/promote-service-role.yml` | Add `AllowPromoteToManageItsLogGroup` |
| `templates/v2/modules/pipeline/cloudformation-svc-role.yml` | Add `LogGroupsDescribeAll` |
| `templates/v2/modules/management-roles/storage-mgmt-role.yml` | Add `LogGroupsDescribeAll` |
| `templates/v2/modules/management-roles/pipeline-mgmt-role.yml` | Add `LogGroupsDescribeAll` |
| Seven consuming templates | `# Version:` header PATCH bump and date only |
| `tests/test_cloudwatch_logs_arn_form_unit.py` | New |
| `tests/test_pipeline_cfn_svc_role_secrets_unit.py`, `tests/test_consuming_templates_artifacts_params_unit.py` | Version pins only |
| Docs and `CHANGELOG.md` | See Documentation Design |

No parameter, condition, output, export, or resource is added or removed. Every change to a deployed stack is an in-place update of an IAM role's inline policy.

### Decisions that resolve the open items in requirements.md

| # | Open item | Decision | Evidence |
|---|-----------|----------|----------|
| D1 | Rule A matching and pairing (6.2) | Normalize each resource string by replacing every `${...}` placeholder with a colon-free token. Then classify the string with two regular expressions, and pair a stream ARN with its group ARN by exact string equality after removing the stream suffix. Details are in Test Design. | Every `logs:` resource in `templates/v2/` is a plain string or a single `Fn::Sub` string. Placeholders such as `${AWS::Region}` contain colons, so they must be neutralized before splitting on `:`. A prototype scan on 2026-12-08 loaded all files and found the ten `logs:` statements listed in PLAN.md Section 3, with no load errors. |
| D2 | Inline versus managed for Rule B (6.3) | Apply Rule B to every identity policy document: `Properties.Policies[].PolicyDocument` of `AWS::IAM::Role`, and `Properties.PolicyDocument` of `AWS::IAM::Policy` and `AWS::IAM::ManagedPolicy`. Skip `AssumeRolePolicyDocument` and resource policies (S3, SNS, and others). Allowlist `modules/pipeline-policies/codebuild-crud.yml` only. Requirement 6.3 was reworded to match. | The allowlisted file is a managed policy, so a rule limited to inline role policies would never reach it. Applying the rule to both kinds makes the allowlist meaningful and catches future managed policies. |
| D3 | Rule B action matching | Rule B triggers only on the literal action `logs:DescribeLogGroups` (case-insensitive). Wildcards such as `logs:*` do not trigger it. | The CodeBuild-type roles and `ManageLogsByResourcePrefix` grant `logs:*` on scoped log groups and are not meant to provide `DescribeLogGroups`. Matching wildcards would force grants that are out of scope. |
| D4 | CLI inventory commands (8.6) | Use `aws iam list-roles` with a JMESPath `ends_with` filter on role names. For each role, use `list-role-policies` and `get-role-policy`, then search the returned document for the Sid with `grep -w`. | Role names are fixed by the modules (Section "Role names" below). `grep` on the Sid works whether or not the CLI URL-decodes the document, because a Sid contains only letters and digits. AWS documents that `GetRolePolicy` returns a URL-encoded document and that "some SDKs do this decoding automatically". |
| D5 | Template header comments (5.2) | No header comment changes. Only the `# Version:` line changes. | None of the seven consuming templates mention logs, log groups, or role permissions in their header comment block (checked 2026-12-08). |
| D6 | Statement YAML style | Match each module's existing style: quoted or unquoted Sid, list indentation, and `Fn::Sub` quoting, as shown in the snippets below. | Keeps diffs minimal. `template-module-standards.md` requires long-form intrinsics, which all snippets use. |

## Module Design

### CodeBuild-type roles (Requirement 1)

Each new statement goes directly after the existing `Allow*ToManageItsLogs` statement (Requirement 1.4). In `codebuild-service-role.yml`, after line 58:

```yaml
          # CloudWatch Logs uses two ARN forms. The statement above uses the Log Stream ARN (ends in :*),
          # which authorizes the log stream actions (CreateLogStream, PutLogEvents, GetLogEvents,
          # DeleteLogStream). Log group actions need the plain Log Group ARN below. From April 26, 2027
          # AWS no longer accepts a Log Stream ARN for log group actions. Keep both statements.
          - Sid: "AllowCodeBuildToManageItsLogGroup"
            Effect: Allow
            Action:
              - logs:*
            Resource:
              Fn::Sub: "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Build"
```

`postdeploy-service-role.yml` (after `AllowPostDeployToManageItsLogs`) and `promote-service-role.yml` (after `AllowPromoteToManageItsLogs`) use the same block with Sid `AllowPostDeployToManageItsLogGroup` or `AllowPromoteToManageItsLogGroup`, and with suffix `-PostDeploy` or `-Promote`. The comment is identical in all three.

Each log group name is the `LogGroupName` of the matching log group module:
- `codebuild-log-group.yml`: `/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Build`
- `postdeploy-log-group.yml`: `...-PostDeploy`
- `promote-log-group.yml`: `...-Promote`

The test asserts this match (Requirement 1.5).

### `DescribeLogGroups` statements (Requirement 2)

`storage-mgmt-role.yml`, directly after `LogGroupsListAll` (line 147):

```yaml
      # logs:DescribeLogGroups has no resource type in the Service Authorization Reference, so it
      # must be granted on "*". It is a list-only action (log group names and settings, no log events).
      # Granting it here keeps it working regardless of how CloudWatch Logs evaluates the
      # log-group:* statement above after the April 26, 2027 authorization change.
      - Sid: "LogGroupsDescribeAll"
        Action:
        - logs:DescribeLogGroups
        Effect: Allow
        Resource: "*"
```

`cloudformation-svc-role.yml`, directly after `LogGroupsListAll` (line 302), uses the same comment and the module's indentation and unquoted Sid style:

```yaml
          - Sid: LogGroupsDescribeAll
            Action:
              - logs:DescribeLogGroups
            Effect: Allow
            Resource: "*"
```

`pipeline-mgmt-role.yml`, directly after `ManageLogsByResourcePrefix` (line 170). Its comment adds one sentence: "CloudFormation Early Validation uses it to check whether log groups already exist (GitHub #13)."

```yaml
      - Sid: LogGroupsDescribeAll
        Effect: Allow
        Action:
        - logs:DescribeLogGroups
        Resource: "*"
```

`Resource` is the plain string `"*"` in all three modules (Requirement 2.1).

### Role names (used by the CLI commands and tests)

| Module | Role name | Inline policy name |
|--------|-----------|--------------------|
| `codebuild-service-role.yml` | `${Prefix}-Worker-${ProjectId}-${StageId}-CodeBuildServiceRole` | `...-CodeBuildServicePolicy` |
| `postdeploy-service-role.yml` | `...-PostDeployServiceRole` | `...-PostDeployServicePolicy` |
| `promote-service-role.yml` | `...-PromoteServiceRole` | `...-PromoteServicePolicy` |
| `cloudformation-svc-role.yml` | `...-CloudFormationSvcRole` | `CloudFormationRolePolicy` |
| `pipeline-mgmt-role.yml` | `${PrefixUpper}-CloudFormation-Service-Role-Pipeline-Management` | `...-Policy` |
| `storage-mgmt-role.yml` | `${PrefixUpper}-CloudFormation-Service-Role-Storage-Management` | `...-Policy` |

### Update behavior

Changing `Policies` on an `AWS::IAM::Role` does not require replacement. The role name, ARN, trust policy, and attached managed policies stay the same. A failed update rolls back to the previous inline policy. IAM changes are eventually consistent, so a build that starts in the seconds after the update may still use the old policy. The old policy still works until AWS enforces the change in that region, so the delay has no effect.

### Size

`cloudformation-svc-role.yml` worst-case rendered size goes from 9,470 to about 9,570 characters (limit 10,240). The other five roles stay well below the limit. Requirement 4 is enforced by the existing size test for `cloudformation-svc-role.yml`. The new test adds a generic size check for the other five roles, using the same `render` approach with worst-case values for `Prefix` (8), `ProjectId` (26), `StageId` (8), and `PrefixUpper` (8).

## Version Design (Requirement 5)

Only the `# Version: vX.Y.Z/YYYY-MM-DD` line changes in each consuming template. The date is the implementation date.

| Template | From | To |
|----------|------|----|
| `templates/v2/pipeline/template-pipeline.yml` | v2.0.24 | v2.0.25 |
| `templates/v2/pipeline/template-pipeline-github.yml` | v2.0.6 | v2.0.7 |
| `templates/v2/pipeline/template-pipeline-s3-source.yml` | v2.0.1 | v2.0.2 |
| `templates/v2/pipeline/template-pipeline-build-only.yml` | v2.0.7 | v2.0.8 |
| `templates/v2/account/prefix-based-infrastructure.yml` | v2.0.2 | v2.0.3 |
| `templates/v2/service-role/template-service-role-pipeline.yml` | v0.0.19 | v0.0.20 |
| `templates/v2/service-role/template-service-role-storage.yml` | v0.0.4 | v0.0.5 |

Test pin updates:
- `tests/test_pipeline_cfn_svc_role_secrets_unit.py:194-197`: the four pipeline versions.
- `tests/test_consuming_templates_artifacts_params_unit.py:48-52`: `PREFIX_BASED_PATH` → `v2.0.3`, `SERVICE_ROLE_PIPELINE_PATH` → `v0.0.20`, `SERVICE_ROLE_STORAGE_PATH` → `v0.0.5`.

The new test file also asserts all seven versions, so that this spec's bump is checked where the change is defined.

## Test Design (Requirement 6)

### New file `tests/test_cloudwatch_logs_arn_form_unit.py`

The test uses `tests.cfn_test_utils.load_template` and needs no network or AWS credentials.

**Helpers**

- `iter_yaml_files()`: every `*.yml` and `*.yaml` under `templates/v2/`, sorted.
- `iter_identity_policy_documents(path, data)`: yields `(label, document)` pairs.
  - A module file has a top-level `Type` and is treated as one resource body.
  - A template file has `Resources`, and each resource with a `Type` is inspected. `Fn::Transform` include stubs have no `Type` and are skipped.
  - For `AWS::IAM::Role`, the helper yields each `Properties.Policies[i].PolicyDocument`. For `AWS::IAM::Policy` and `AWS::IAM::ManagedPolicy`, it yields `Properties.PolicyDocument`. It skips everything else, including `AssumeRolePolicyDocument`.
- `iter_statements(document)`: yields statement dicts.
  - It handles `Statement` given as a dict or a list.
  - For a list item of the form `{"Fn::If": [cond, a, b]}` or `{"!If": [...]}`, it yields each branch that is a dict with an `Effect`. It skips `AWS::NoValue` branches.
- `as_list(x)`: wraps a scalar in a list.
- `resource_strings(statement)`: returns the string form of each `Resource` entry.
  - It accepts a plain string, `{"Fn::Sub": "..."}`, `{"Fn::Sub": ["...", {...}]}` (first element), `{"!Sub": "..."}`, or a list of those.
  - Any other form (for example `Fn::GetAtt`, `Ref`, `Fn::ImportValue`, `Fn::If`) is returned as the sentinel `UNRESOLVED`.
- `normalize(arn)`: `re.sub(r"\$\{[^}]*\}", lambda m: "<" + m.group(0)[2:-1].replace(":", "_") + ">", arn)`. This turns `${AWS::Region}` into `<AWS__Region>` and leaves `*` untouched.

**Classification after `normalize`**

- `STREAM_STAR = re.compile(r"^(?P<group>.*:log-group:(?P<name>[^:*]+)):\*$")`. This is a log stream ARN with a literal group name.
- `STREAM_NAMED = re.compile(r"^(?P<group>.*:log-group:(?P<name>[^:*]+)):log-stream:.*$")`. This is a log stream ARN naming a stream.
- The paired log group ARN is `match.group("group")`.
- Not stream-form: anything else. That includes `log-group:*`, `log-group:/aws/lambda/<Prefix>-*`, and `"*"`.

The `[^:*]+` name class is what keeps wildcard group names out of Rule A. A trailing `*` in the name matches both ARN forms, so those statements are not affected by the change (Verified Behavior 3).

**Rule A (6.2)**

```text
STREAM_ACTIONS = {"logs:createlogstream", "logs:deletelogstream", "logs:getlogevents", "logs:putlogevents"}

for each identity policy document:
    for each Allow statement S with at least one action starting with "logs:" (or "*"):
        if S has NotAction or NotResource: fail("unsupported form, review manually")
        extra = [a for a in actions(S) if a.lower() not in STREAM_ACTIONS]
        if not extra: continue
        for r in resource_strings(S):
            if r is UNRESOLVED and any action starts with "logs:": fail("cannot classify resource")
            m = STREAM_STAR.match(normalize(r)) or STREAM_NAMED.match(normalize(r))
            if not m: continue
            group = m.group("group")
            for a in extra:
                covered = any(
                    T is Allow
                    and group in [normalize(x) for x in resource_strings(T)]
                    and any(fnmatch(a.lower(), p.lower()) for p in actions(T))
                    for T in statements of the same document)
                assert covered, f"{label}: {S.Sid} grants {a} on stream ARN {r} without a matching log group ARN statement"
```

`fnmatch` lets a group statement with `logs:*` cover `logs:*` or `logs:CreateLogGroup` in the stream statement. Today, `UNRESOLVED` resources with `logs:` actions do not occur. Failing on them makes the test fail closed if one is added later, for example `!GetAtt LogGroup.Arn` inside a module. The failure message then tells the author to use an `Fn::Sub` ARN, as the modules already do.

**Rule B (6.3)**

```text
RULE_B_ALLOWLIST = {
    "modules/pipeline-policies/codebuild-crud.yml":
        "Managed policy attached to pipeline CloudFormation service roles, which receive "
        "logs:DescribeLogGroups on * from cloudformation-svc-role.yml (Decision 2). "
        "Its log group scope is tracked in GitHub #16.",
}

for each identity policy document not in RULE_B_ALLOWLIST:
    if any Allow statement lists the literal action logs:DescribeLogGroups (case-insensitive):
        assert any Allow statement T with "logs:describeloggroups" in lowercased actions(T)
               and as_list(T.Resource) == ["*"]
```

A separate test asserts that every allowlist key still exists and still lists `logs:DescribeLogGroups`, so a stale entry is caught.

**Test cases**

| Test | Requirement | Checks |
|------|-------------|--------|
| `test_rule_a_all_templates` | 6.2 | Rule A over all files, parametrized by file so each failure names the file |
| `test_rule_b_all_templates` | 6.3 | Rule B over all files except the allowlist |
| `test_rule_b_allowlist_not_stale` | 6.3 | Each allowlisted file exists and lists the action |
| `test_codebuild_type_log_group_statement[codebuild,postdeploy,promote]` | 1.1 to 1.5, 6.4 | Exact Sid, Effect, `Action == ["logs:*"]`, Resource `Fn::Sub` string. Index equals the index of `Allow*ToManageItsLogs` plus one. Log group name equals the `LogGroupName` in the matching log group module. Comment text from 1.6 present in the raw file directly above the Sid. |
| `test_describe_all_statement[storage,pipeline-mgmt,cfn-svc]` | 2.1 to 2.4, 6.4 | Exact Sid, Effect, `Action == ["logs:DescribeLogGroups"]`, `Resource == "*"`, exactly one such Sid per module. Placement after `LogGroupsListAll` or `ManageLogsByResourcePrefix`. Comment present. |
| `test_pipeline_mgmt_role_no_new_events_actions` | 2.5 | `ManageEventRulesByResourcePrefix` actions equal the current seven |
| `test_existing_statements_unchanged` | 3.1, 6.5 | Each statement listed in 3.1 equals a snapshot constant copied from the files at `4a4edb4` |
| `test_unchanged_modules_have_no_new_logs_statements` | 3.3 | The `logs:` statements in the `account-wide/` and `pipeline-policies/` modules equal the PLAN.md Section 3 inventory (by Sid) |
| `test_inline_policy_size[...]` | 4.2 | Worst-case rendered size under 10,240 for the five roles not covered by the existing size test |
| `test_consuming_template_versions[...]` | 5.1 | Seven `# Version:` prefixes |
| `test_rule_a_rejects_old_pattern` / `test_rule_a_accepts_fixed_pattern` | 6.6 | In-memory documents: `logs:*` on `log-group:/x:*` alone fails, and adding `logs:*` on `log-group:/x` passes. `logs:CreateLogGroup` on `log-group:/x:log-stream:s` fails. `logs:PutLogEvents` on `log-group:/x:*` alone passes. `logs:*` on `log-group:/x-*` passes (wildcard name). |
| `test_rule_b_rejects_old_pattern` / `test_rule_b_accepts_fixed_pattern` | 6.6 | `logs:DescribeLogGroups` on `log-group:*` alone fails, and adding the `"*"` statement passes. `logs:*` on a scoped group alone passes (D3). |

Order of work: the two rule tests fail against `4a4edb4` with the expected findings (Rule A: three CodeBuild-type statements, Rule B: `storage-mgmt-role.yml` and `cloudformation-svc-role.yml`). They pass after the module changes. This confirms the rules detect the real cases.

All tests are plain pytest unit tests and run well under 1 second each (6.7). There are no property-based tests.

### Template validation (6.8)

The full suite runs with `.venv` (`pytest tests/`), including `tests/test_cfn_templates.py` (cfn-lint). Modules are validated as part of the parent templates where the existing test harness does that. No new cfn-lint ignore is expected. `Resource: "*"` with a list action does not trigger a cfn-lint rule.

## Documentation Design (Requirements 7 to 9)

### Template READMEs (Requirement 7)

| File | Change |
|------|--------|
| `docs/templates/v2/pipeline/template-pipeline-README.md` | Line 5 version. The CodeBuildServiceRole (549), PostDeployServiceRole (571), and PromoteServiceRole (730) **Logs** bullets become "Full access to its CodeBuild log group and that group's log streams (granted by two statements, one on the log group ARN and one on the log stream ARN)". The CloudFormationSvcRole **CloudWatch** bullet (613) gains "plus `logs:DescribeLogGroups` on `*` (list-only, the action has no resource type)". |
| `template-pipeline-github-README.md` | Same edits to the version line and to the **Logs** bullets of `CodeBuildServiceRole`, `PostDeployServiceRole`, and `PromoteServiceRole`, and to the **CloudWatch** bullet of `CloudFormationSvcRole`. Find these by heading, because the line numbers moved when the PostDeploy content was added (see below). |
| `template-pipeline-build-only-README.md` | Same edits at 5, 431, 498 (no CloudFormationSvcRole) |
| `template-pipeline-s3-source-README.md` | Version at 5 and the blockquote at 9 that states the version (the blockquote is kept and its version number updated). Its role sections are prose, not bullets. Add one sentence each to `CodeBuildServiceRole` (567), `PostDeployServiceRole` (574), and `PromoteServiceRole` (605) giving the log group and log stream wording above, and one to `CloudFormationSvcRole` (589) giving the `DescribeLogGroups` wording. |
| `docs/templates/v2/pipeline/README.md` | Version and Last Updated for the four templates (lines 12, 32, 51, 69) |
| `docs/templates/v2/account/prefix-based-infrastructure-README.md` | Version at 5. One sentence each under `PrefixBasedCloudFormationPipelineMgmtServiceRole` and `PrefixBasedCloudFormationStorageMgmtServiceRole`: "Includes `LogGroupsDescribeAll`, which grants `logs:DescribeLogGroups` on `*` (list-only, the action has no resource type)." The pipeline sentence adds "so CloudFormation Early Validation can check for existing log groups". |
| `docs/templates/v2/service-role/template-service-role-pipeline-README.md` | Version at 5. Item 4 **CloudWatch Logs** (323) adds `LogGroupsDescribeAll` with the same wording. |
| `docs/templates/v2/service-role/template-service-role-storage-README.md` | Version at 5. Item 5 **CloudWatch Logs** (333) adds `LogGroupsDescribeAll`. |

Existing blockquotes are kept (7.3). Any hard-wrapped paragraph that is touched is unwrapped (`markdown-format.md`).

### PostDeploy documentation gap in `template-pipeline-github-README.md` (done 2026-12-08)

During design, I found that `template-pipeline-github-README.md` had no PostDeploy content at all, although `template-pipeline-github.yml` defines the PostDeploy stage. The maintainer asked for it to be fixed in this spec as a doc-only change, with no separate issue. It was fixed before `tasks.md` was written.

The content was ported from `template-pipeline-README.md`. The PostDeploy parameters, conditions, and modules are identical in the two templates: a `diff` of the parameter block showed no differences, and both include the same `postdeploy-*.yml` modules. The added content:
- PostDeploy in Overview "Pipeline Stages" and "Key Features"
- a "Post Deploy Environment Information" parameter group (`PostDeployStageEnabled`, `PostDeployS3StaticHostBucket`, `PostDeployBuildSpec`), placed in Metadata order
- `PostDeploySvcRoleIncludeManagedPolicyArns` under External Resources
- `PostDeployServiceRole`, `PostDeployProject`, and `PostDeployLogGroup` in the Resources list and as sections. The role section also lists the `ReadStackDetailsAfterDeployment` and `ReadApiGatewayInfoForExport` read access from `postdeploy-service-role.yml`.
- PostDeploy-disabled and PostDeploy-enabled pipeline structures under `ProjectPipeline`. The promotion stages were renumbered, and the artifacts line was added.
- the six PostDeploy conditions
- a "With PostDeploy Stage for API Documentation Export" example
- a "PostDeploy Stage Fails" troubleshooting entry

The new `PostDeployServiceRole` **Logs** bullet keeps today's wording ("Full access to PostDeploy log group"). The documentation task in this spec updates it, together with the other role bullets.

Two link anchors in that README contain a stray space: `#cloudformationsvcr ole...` and `#codebuildsvcr ole...`. The same typo appears in `template-pipeline-README.md`. Those anchors are not changed here. The new `PostDeploySvcRoleIncludeManagedPolicyArns` link uses the correct anchor.

### Advisory page (Requirement 8)

File `docs/end-user/cloudwatch-logs-log-group-arn-change.md`, linked from `docs/end-user/README.md` under "Standards and Guides" as: "[CloudWatch Logs Log Group ARN Change](./cloudwatch-logs-log-group-arn-change.md) - What changes on April 26, 2027, what Atlantis updates for you, and how to fix your application template".

Outline:

1. **What is changing** (8.2): the two ARN forms, the four stream actions, `GetAtt` versus `Ref`, the date and region-by-region rollout, and links to AWS docs (identity-based policy Example 3c and the Service Authorization Reference).
2. **What you need to do** (8.3): a table with these rows:
   - Pipeline stacks: redeploy with `deploy.py`, no template version change required.
   - Prefix-based stacks: admin redeploys.
   - Self-hosted module bucket: sync first.
   - Application templates: developer edits.
   - All before April 26, 2027.
3. **Find affected statements in your application template** (8.4): the two patterns, with a `grep` hint (`grep -n "GetAtt .*LogGroup.*\.Arn\|log-group:.*:\*" template.yml`), and a note to check every role in the template, not only the ones from the starter.
4. **Fix: Lambda execution role (starters 00 and 01)** (8.5): before and after YAML, the same as in starter issues 00#9 and 01#7:

   ```yaml
   # Before
   - Sid: LambdaAccessToWriteLogs
     Action:
     - logs:CreateLogGroup
     - logs:CreateLogStream
     - logs:PutLogEvents
     Effect: Allow
     Resource: !GetAtt AppLogGroup.Arn
   # After
   - Sid: LambdaAccessToWriteLogStreams
     Action:
     - logs:CreateLogStream
     - logs:PutLogEvents
     Effect: Allow
     Resource: !GetAtt AppLogGroup.Arn # Log Stream ARN (ends in :*)
   - Sid: LambdaAccessToCreateLogGroup
     Action:
     - logs:CreateLogGroup
     Effect: Allow
     Resource: !Sub 'arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:${AppLogGroup}' # Log Group ARN (Ref is the log group name)
   ```

5. **Fix: CodeBuild execution role (starter 03)** (8.5): before and after YAML, the same as in starter issue 03#4.
6. **If your role grants `logs:DescribeLogGroups`**: put it in its own statement on `"*"`.
7. **Check which roles still need the update** (8.6): the commands below.
8. **Ask the MCP server** (8.7): the prompt below.
9. **Related**: links to #12, the starter issues, and starter 02 as the reference implementation.

**Inventory commands** (read-only, account-wide, since IAM is global):

```bash
# Pipeline CodeBuild, PostDeploy, and Promote roles missing the log group statement
for role in $(aws iam list-roles --output text \
  --query "Roles[?ends_with(RoleName, '-CodeBuildServiceRole') || ends_with(RoleName, '-PostDeployServiceRole') || ends_with(RoleName, '-PromoteServiceRole')].RoleName"); do
  found=no
  for pol in $(aws iam list-role-policies --role-name "$role" --query 'PolicyNames' --output text); do
    aws iam get-role-policy --role-name "$role" --policy-name "$pol" --query 'PolicyDocument' --output json \
      | grep -Ewq 'Allow(CodeBuild|PostDeploy|Promote)ToManageItsLogGroup' && found=yes
  done
  [ "$found" = no ] && echo "Needs pipeline stack update: $role"
done

# Pipeline CloudFormation service roles and prefix management roles missing LogGroupsDescribeAll
for role in $(aws iam list-roles --output text \
  --query "Roles[?ends_with(RoleName, '-CloudFormationSvcRole') || ends_with(RoleName, '-CloudFormation-Service-Role-Pipeline-Management') || ends_with(RoleName, '-CloudFormation-Service-Role-Storage-Management')].RoleName"); do
  found=no
  for pol in $(aws iam list-role-policies --role-name "$role" --query 'PolicyNames' --output text); do
    aws iam get-role-policy --role-name "$role" --policy-name "$pol" --query 'PolicyDocument' --output json \
      | grep -wq 'LogGroupsDescribeAll' && found=yes
  done
  [ "$found" = no ] && echo "Needs update: $role"
done
```

The page tells readers which stack to redeploy for each role-name suffix:
- `-CloudFormationSvcRole`, `-CodeBuildServiceRole`, `-PostDeployServiceRole`, `-PromoteServiceRole`: the pipeline stack.
- `-Pipeline-Management` and `-Storage-Management`: the prefix-based stack.

DEV pipelines have no CodeBuild-type roles, so they do not appear in the first list. The commands need `iam:ListRoles`, `iam:ListRolePolicies`, and `iam:GetRolePolicy`. The commands are verified at release (Requirement 10).

**MCP prompt:**

> Using the Atlantis MCP server, review `application-infrastructure/template.yml` for the CloudWatch Logs log group ARN change described in `docs/end-user/cloudwatch-logs-log-group-arn-change.md` of atlantis-sam-templates. List every IAM statement that grants a CloudWatch Logs action other than CreateLogStream, PutLogEvents, GetLogEvents, or DeleteLogStream on a log stream ARN (including `!GetAtt <LogGroup>.Arn`), and every statement that grants `logs:DescribeLogGroups` only on a log group ARN. Compare with the current Atlantis starter templates, and propose the corrected statements.

### Changelog (Requirement 9)

Under `## v0.0.48 (unreleased)` in `CHANGELOG.md`:

```markdown
### Fixed
- **CloudWatch Logs Log Group ARN Change** [Spec: 0-0-48-cloudwatch-logs-iam-action-changes-from-aws](.kiro/specs/0-0-48-cloudwatch-logs-iam-action-changes-from-aws/) addresses [#12](https://github.com/63Klabs/atlantis-sam-templates/issues/12) and the `logs:DescribeLogGroups` part of [#13](https://github.com/63Klabs/atlantis-sam-templates/issues/13) - <one-sentence summary of the AWS change and that no access is lost>
  - Modules: codebuild-service-role.yml, postdeploy-service-role.yml, promote-service-role.yml - Added `Allow*ToManageItsLogGroup` (`logs:*` on the plain log group ARN); the existing log stream ARN statement is unchanged
  - Modules: cloudformation-svc-role.yml, storage-mgmt-role.yml, pipeline-mgmt-role.yml - Added `LogGroupsDescribeAll` (`logs:DescribeLogGroups` on `*`; the action has no resource type)
  - Pipeline: template-pipeline.yml v2.0.25, template-pipeline-github.yml v2.0.7, template-pipeline-s3-source.yml v2.0.2, template-pipeline-build-only.yml v2.0.8 - Version bumps for the module changes
  - Account: prefix-based-infrastructure.yml v2.0.3 - Version bump for the management role changes
  - Service Role: template-service-role-pipeline.yml v0.0.20, template-service-role-storage.yml v0.0.5 - Version bumps for the management role changes
  - Documentation: docs/end-user/cloudwatch-logs-log-group-arn-change.md - New developer advisory
  - Documentation: template-pipeline-github-README.md - Added the missing PostDeploy stage documentation (parameters, resources, conditions, pipeline structure, example, troubleshooting)

### Update-Time Notes
- **CloudWatch Logs log group ARN change: redeploy before April 26, 2027** [Spec: ...](...)
  - <the five notes in Requirement 9.2>
```

If `### Fixed` or `### Update-Time Notes` already exists under v0.0.48 when this is implemented (the sibling spec `0-0-48-network-template-allowedpattern-yaml-escape` may add entries), the new entries are appended to the existing headings, not duplicated.

## Error Handling and Failure Modes

| Case | Behavior |
|------|----------|
| A pipeline stack is not updated before enforcement | The CodeBuild-type roles lose log group actions and keep stream actions. Logs still reach the existing group. If CodeBuild treats a denied `CreateLogGroup` as fatal, builds fail with AccessDenied. Fix: redeploy the pipeline stack. |
| A prefix-based stack is not updated before enforcement | If AWS changes how `DescribeLogGroups` is evaluated, storage stack deployments that manage log groups may fail with AccessDenied, and Early Validation skips log group checks. Fix: redeploy the prefix-based stack. |
| Self-hosted module bucket not synced | A redeploy succeeds but pulls the old module, and the inventory commands still list the role. Fix: sync, then redeploy. |
| A future module uses `!GetAtt LogGroup.Arn` with log group actions | Rule A fails with "cannot classify resource". Fix: use an `Fn::Sub` log group ARN. |
| Policy size grows past the limit | The size tests fail before release. |

## Security Considerations

- The only new `Resource: "*"` grants are three single-action, list-only `logs:DescribeLogGroups` statements. `DescribeLogGroups` has no resource type, so `"*"` is the only documented form (Decisions 2 and 6). Each carries a justification comment, and Rule B makes this form the standard.
- The three new `logs:*` statements are each limited to one exact log group ARN. They keep the access these roles already have and add no reach to other log groups (Decision 1). Narrowing is tracked in #17.
- No trust policy, permissions boundary, path, or managed policy attachment changes.
- The advisory's inventory commands are read-only, and the page states the IAM read permissions they need.

## Rollout and Rollback

1. Merge, then publish modules and templates through the normal release pipeline to the `63klabs` bucket and its regional mirrors.
2. Maintainer release verification (Requirement 10) in a test account: update one TEST pipeline stack and its prefix-based stack, inspect the change sets (only in-place IAM role `Modify`), run a build, run the simulator checks, create and delete a `CREATE` change set to confirm Early Validation, and run the inventory commands.
3. Announce through the CHANGELOG and the advisory. The starter issues (00#9, 01#7, 03#4) link to the advisory.

Rollback: revert the six module files and redeploy the affected stacks. Each change only adds a statement, so reverting returns the exact previous policy. The template version headers do not need to be reverted. A new PATCH can carry the revert.

## Task Ordering (input to tasks.md)

1. Write `tests/test_cloudwatch_logs_arn_form_unit.py` with the helpers, rules, and negative cases, and confirm Rules A and B report the expected findings on the current code.
2. Add the three CodeBuild-type statements.
3. Add the three `LogGroupsDescribeAll` statements.
4. Bump the seven template versions and update the two existing tests' pins.
5. Run the full suite, including cfn-lint.
6. Final required task: update the template READMEs, write the advisory and link it, and add the CHANGELOG entries.
7. Release verification (maintainer, after publish): Requirement 10.
