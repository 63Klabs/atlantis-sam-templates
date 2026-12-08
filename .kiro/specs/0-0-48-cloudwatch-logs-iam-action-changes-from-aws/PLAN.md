# CloudWatch Logs IAM action changes from AWS

> **Status**: Locked, 2026-12-08
> **Issue**: [ISSUE.md](ISSUE.md) (GitHub #12). Also addresses the `logs:DescribeLogGroups` part of GitHub #13.
> **Reviewed against**: `dev` at `4a4edb4` on 2026-12-08

## 1. Summary

AWS is changing CloudWatch Logs authorization so that a Log Stream ARN (ending in `:*` or `:log-stream:<name>`) no longer authorizes log-group-level actions. The issue says the change starts April 26, 2027. In this repository, three statements definitely break, all in pipeline modules: the CodeBuild, PostDeploy, and Promote service roles each grant `logs:*` on `log-group:/aws/codebuild/<name>:*` and nothing on the plain log group ARN. One more action is uncertain. `logs:DescribeLogGroups` has no resource type, and the roles that need it grant it only on `log-group:*` (`storage-mgmt-role.yml`, `cloudformation-svc-role.yml`) or not at all (`pipeline-mgmt-role.yml`, GitHub #13). Every other `logs:` statement uses a trailing wildcard on the log group name, which matches both ARN forms. Three of the four public starters (00, 01, 03) are affected. They live in separate repositories and are tracked by their own issues. Starter 02 already has the fix on `main`.

The fix:
- Add a `logs:*` statement on the plain log group ARN next to each affected CodeBuild-type statement, and keep the existing stream statement.
- Add a read-only `logs:DescribeLogGroups` statement on `Resource: "*"` to the storage management, pipeline management, and pipeline CloudFormation service roles.
- Add a unit test that guards against the old patterns.
- Bump the PATCH version of every consuming template.
- Publish a developer advisory page in `docs/end-user/`.

## 2. Assessment of the issue

| # | Claim | Verdict | Evidence |
|---|-------|---------|----------|
| C1 | From April 26, 2027, log-group actions require a Log Group ARN; a Log Stream ARN no longer grants them. | **Partially confirmed.** AWS documentation now describes the two ARN forms and says "the ARN format you use must match the resource type the API authorizes on". I could not find the effective date in public documentation, so it comes only from the AWS notification quoted in the issue. | [CloudWatch Logs identity-based policies, Example 3/3a/3b/3c](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/iam-identity-based-access-control-cwl.html) |
| C2 | Exactly four actions stay scoped to log streams: `PutLogEvents`, `GetLogEvents`, `CreateLogStream`, `DeleteLogStream`. | **Confirmed.** These are the only four actions whose required resource type is `log-stream*`. | [Service Authorization Reference, CloudWatch Logs](https://docs.aws.amazon.com/service-authorization/latest/reference/list_logs.html) |
| C3 | Today a Log Stream ARN also grants log-group actions. | **Unverifiable by reading, consistent with evidence.** The CodeBuild roles only have the `:*` form and builds currently work, and AWS's own older guidance used `:*`. No verification is needed, because the fix is correct either way. | `templates/v2/modules/pipeline/codebuild-service-role.yml:53-58` |
| C4 | Atlantis templates have ALLOW statements that will stop granting access. | **Confirmed for three pipeline modules.** `DescribeLogGroups` is uncertain in three more (Decisions 2 and 6). See the Section 3 inventory. | `codebuild-service-role.yml:53-58`, `postdeploy-service-role.yml:62-67`, `promote-service-role.yml:63-68` |
| C5 | The changes split into "flows through Account-Wide and Prefix-based updates by the admin" and "the developer must change the starter app". | **Partially confirmed.** A third path exists: pipeline stacks. Each application's pipeline stack is updated by the developer or ops person through `deploy.py`. Modules are fetched at deploy time with no `versionId`, so the fix reaches a pipeline when its stack is next updated, even if the pipeline template `versionId` is pinned. The admin path carries the storage and pipeline management role changes. | `templates/v2/pipeline/template-pipeline.yml:162-177, 538`; `docs/end-user/README.md` (Versioning) |
| C6 | Starter apps contain affected statements. | **Confirmed for 00, 01, 03; starter 02 already fixed.** Starters 00 and 01 grant `logs:CreateLogGroup`, `CreateLogStream`, `PutLogEvents` on `!GetAtt AppLogGroup.Arn` (the `:*` form). Starter 03 grants the same three on an explicit `...-SchedContainer:*`. Starter 02 `main` already splits the statements and cites the April 26, 2027 date. Starter 02 issue #15 also lists `serverless-cloudfront-cache-invalidation` and `atlantis-mcp` as needing the same review. Those are outside this plan's scope (Section 7). | Public GitHub `main` of each `atlantis-starter-*` repo, `application-infrastructure/template.yml`, fetched 2026-12-08 |
| C7 | Proposed approach: add a group-ARN statement, keep the stream-ARN statement. | **Confirmed as AWS's documented pattern** (Example 3c). Adopted (Decision 1). | AWS doc above |

## 3. Current state

### Inventory of `logs:` statements (all of `templates/v2/`)

All templates outside `modules/` reach these statements only through `AWS::Include`. There are no inline `logs:` statements in parent templates, `docs/`, or `examples/`.

| Module (statement) | Actions | Resource | Affected? |
|--------------------|---------|----------|-----------|
| `pipeline/codebuild-service-role.yml:53` `AllowCodeBuildToManageItsLogs` | `logs:*` | `log-group:/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Build:*` | **Yes** (Decision 1) |
| `pipeline/postdeploy-service-role.yml:62` `AllowPostDeployToManageItsLogs` | `logs:*` | `...-PostDeploy:*` | **Yes** (Decision 1) |
| `pipeline/promote-service-role.yml:63` `AllowPromoteToManageItsLogs` | `logs:*` | `...-Promote:*` | **Yes** (Decision 1) |
| `management-roles/pipeline-mgmt-role.yml:165` `ManageLogsByResourcePrefix` | `logs:*` | `log-group:/aws/codebuild/${Prefix}-*` | No. The trailing `*` matches the group ARN. It has no working `DescribeLogGroups` grant today (GitHub #13, Decision 6). |
| `management-roles/storage-mgmt-role.yml:120` `LogGroupsLimitedCRUDThisDeploymentOnly` | group actions | `log-group:/aws/lambda/${Prefix}-*` | No (trailing wildcard) |
| `management-roles/storage-mgmt-role.yml:140` `LogGroupsListAll` | `DescribeLogGroups`, `ListTags*` | `log-group:*` | Uncertain for `DescribeLogGroups` (Decision 2). No for `ListTags*`. |
| `pipeline/cloudformation-svc-role.yml:275` `LogGroupsLimitedCRUDThisDeploymentOnly` | group actions | `/aws/lambda/...-*`, `/aws/apigateway/...-*`, `API-Gateway-Execution-Logs_*` | No (trailing wildcard) |
| `pipeline/cloudformation-svc-role.yml:295` `LogGroupsListAll` | `DescribeLogGroups`, `ListTags*` | `log-group:*` | Same as storage (Decision 2) |
| `pipeline-policies/codebuild-crud.yml:75` `LogGroupCRUDForCodeBuild` | group actions | `log-group:/aws/codebuild/*` | No (trailing wildcard). Its scope is tracked separately in #16. |
| `account-wide/bedrock-cloudwatch-role.yml:58` `PutBedrockModelInvocationLogs` | `CreateLogStream`, `PutLogEvents` | `...:log-stream:aws/bedrock/modelinvocations` | No. Stream-only actions. |
| `account-wide/apigw-cloudwatch-role.yml:22` | AWS managed `AmazonAPIGatewayPushToCloudWatchLogs` | `"*"` | No. `Resource: "*"` matches both forms, and AWS maintains the policy. ([policy](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AmazonAPIGatewayPushToCloudWatchLogs.html)) |

### Why the affected statements look the way they are

- The three CodeBuild-type roles were written with `logs:*` on `:*`, a form that was common AWS guidance. They came from the original inline pipeline templates (`git log -S"ManageItsLogs"` reaches `f29b3d5 init`) and were moved unchanged into modules in v0.0.39 (`5c2cbe9`).
- The pipeline READMEs document the intended access as "Full access to CodeBuild log group" (`docs/templates/v2/pipeline/template-pipeline-README.md:549, 571, 730`, and the same lines in the github and build-only READMEs).
- The log groups are created by the same pipeline stack (`codebuild-log-group.yml`, `postdeploy-log-group.yml`, `promote-log-group.yml`) under the same conditions as the roles. Their names match the CodeBuild project names (`codebuild-project.yml:40`, `postdeploy-project.yml:11`, `promote-project.yml:37`). The projects set no `LogsConfig`, so CodeBuild writes to the default `/aws/codebuild/<project-name>` group.
- `bedrock-cloudwatch-role.yml:23-26` already documents that `Fn::GetAtt` on a log group returns the `:*` form. Starter 02 uses the same reasoning.
- Field evidence on `DescribeLogGroups` (GitHub #13): CloudFormation Early Validation was denied `logs:DescribeLogGroups` while `pipeline-mgmt-role.yml` granted `logs:*` on `log-group:/aws/codebuild/${Prefix}-*`. So the action is not authorized against a named log group ARN today. That matches its missing resource type in the Service Authorization Reference, and it means the resource CloudWatch Logs evaluates for this action is not a documented contract. Decisions 2 and 6 remove the dependency on it.

### Who receives each change

| Change location | How it reaches deployments | Who acts |
|-----------------|----------------------------|----------|
| `templates/v2/modules/pipeline/*-service-role.yml`, `cloudformation-svc-role.yml` | Spliced in by `AWS::Include` at the next update of each pipeline stack. The include location carries no `versionId`. | Developer or ops person, by re-running `deploy.py` for each pipeline stack before April 26, 2027 |
| `templates/v2/modules/management-roles/storage-mgmt-role.yml`, `pipeline-mgmt-role.yml` | Next update of the prefix-based stack (`prefix-based-infrastructure.yml`), or the deprecated `template-service-role-storage.yml` / `template-service-role-pipeline.yml` | Account admin, once per prefix, before April 26, 2027 |
| Other account-wide and prefix-based modules | No change | None |
| Starter application templates (separate repositories) | Not at all. Each application owns a copy of its template. | Developer edits the application's `template.yml` by hand, or asks the MCP server for a recommendation |
| Self-hosted module buckets | The org must republish the updated modules to its own `S3ModuleLocation` | Org admin |

## 4. Review

### 4.1 Security

- **Least privilege, CodeBuild-type roles (Decision 1).** The new `logs:*` statement on the plain group ARN keeps the access these roles have today. It is scoped to one exact log group per role. Buildspec commands come from the application repository and run with these credentials, so they can delete or re-key their own build log group. That is true today and does not get worse. Narrowing is tracked in GitHub #17.
- **`Resource: "*"` for `DescribeLogGroups` (Decisions 2 and 6).** AGENTS.md discourages `Resource: "*"`. Here it is justified: the action has no resource type, so `"*"` is the only form AWS documents, and the action is list-only. It returns log group metadata (names, retention, KMS key ARNs, stored bytes), not log events. Each statement holds only this one action, with a comment citing the Service Authorization Reference.
  - For the storage management role and the CloudFormation service role, the existing `log-group:*` statement already exposes the same metadata.
  - For the pipeline management role, this is new account-wide metadata visibility, but it is limited to names and settings and needs no further mitigation. CloudFormation needs it for Early Validation (#13).
- **No widening elsewhere.** All other new resources are exact ARNs.
- **Fail-closed after the cutoff.** A stack that is not updated loses access, it does not gain any. The failure mode is AccessDenied, not exposure.
- **Disclosure.** This is an AWS-announced compatibility change, not a weakness. Nothing in ISSUE.md or this plan needs special handling in a public repository.

### 4.2 Software engineering

- **Fit.** Sibling statements follow AWS Example 3c and the starter 02 pattern. Existing Sids and statements stay unchanged, so diffs and audits stay readable. Modules must use long-form intrinsics (`template-module-standards.md`). These files use `Fn::Sub` with `arn:aws:` (not `${AWS::Partition}`), and the new statements follow each file's style.
- **Inline policy size.**
  - `cloudformation-svc-role.yml` renders to 9,470 characters in the worst case, against the 10,240 limit enforced by `tests/test_pipeline_cfn_svc_role_secrets_unit.py:170-184`. The new statement adds about 100 characters, which leaves about 670. Future additions to this role should watch this.
  - `pipeline-mgmt-role.yml` is about 6,200 characters before rendering, and `storage-mgmt-role.yml` is about 5,300.
  - The CodeBuild-type roles are well below the limit.
- **Tests.**
  - New `tests/test_cloudwatch_logs_arn_form_unit.py`. It parses every YAML file under `templates/v2/` and applies two rules:
    - **Rule A.** A `logs:` statement with a stream-form resource (`log-group:<literal-name>:*` or `:log-stream:`) that grants any action outside the four stream actions must have another statement in the same policy that grants those actions on the matching plain group ARN.
    - **Rule B.** An identity policy document (inline role policy or managed policy) that lists `logs:DescribeLogGroups` by name must have a statement granting it on `"*"`. One exception is allowlisted by name: the managed policy `pipeline-policies/codebuild-crud.yml` (`LogGroupCRUDForCodeBuild`, line 87). It is attached to pipeline CloudFormation service roles, which get the `"*"` grant from `cloudformation-svc-role.yml` under Decision 2. Changing it is out of scope, and its log group scope is tracked in #16.

    The test also checks the six new statements directly (Sid, exact resource, actions). It uses no network and runs in under a second, as `testing-guidelines.md` requires.
  - Version pins that will fail and must be updated:
    - `tests/test_pipeline_cfn_svc_role_secrets_unit.py:191-204` (four pipeline templates)
    - `tests/test_consuming_templates_artifacts_params_unit.py:48-52` (`prefix-based-infrastructure.yml` v2.0.2, `template-service-role-pipeline.yml` v0.0.19, `template-service-role-storage.yml` v0.0.4)
- **Versioning.** v0.0.46 bumped the PATCH of consuming templates for a module-only change (CHANGELOG v0.0.46). Following that precedent:
  - `template-pipeline.yml` v2.0.24 → v2.0.25
  - `template-pipeline-github.yml` v2.0.6 → v2.0.7
  - `template-pipeline-s3-source.yml` v2.0.1 → v2.0.2
  - `template-pipeline-build-only.yml` v2.0.7 → v2.0.8 (consumes the CodeBuild and Promote roles, not `cloudformation-svc-role.yml`)
  - `prefix-based-infrastructure.yml` v2.0.2 → v2.0.3 (storage and pipeline management roles)
  - `template-service-role-pipeline.yml` v0.0.19 → v0.0.20 (deprecated category, still published)
  - `template-service-role-storage.yml` v0.0.4 → v0.0.5 (deprecated category, still published)

  All are non-breaking PATCH bumps for templates already past PATCH 0.

### 4.3 Cloud engineering

- **Topology.** Only identity policies change. Updating an inline policy on an `AWS::IAM::Role` happens in place, with no replacement and no new ARN.
- **Rollout.** AWS rolls the change out region by region. Because existing statements stay, there is no gap before, during, or after the change. Each pipeline stack needs one update, and each prefix-based stack needs one update, both before April 26, 2027. The advisory includes CLI one-liners, in the style of `docs/admin-ops/approval-audit-cli.md`. One lists pipeline CodeBuild roles that lack the new Sid, and one lists management roles that lack `LogGroupsDescribeAll`.
- **Order.** Pipeline stack and prefix-based stack updates are independent. Neither depends on the other being updated first.
- **Side effect, Decision 6.** After the prefix-based update, CloudFormation Early Validation can check for existing `AWS::Logs::LogGroup` resources on pipeline stacks. It previously reported these checks as `SKIPPED` (#13). Real name conflicts now fail at change set creation instead of during stack creation. This is the intended Early Validation behavior.
- **Self-hosting.** Organizations that mirror modules to their own `S3ModuleLocation` must sync the updated modules first. Otherwise a redeploy pulls the old module.
- **Stages.** The CodeBuild-type roles exist only when `DeployEnvironment` is not `DEV`. The CloudFormation service role and the management roles exist for all pipelines and prefixes.
- **Cost and quotas.** None.
- **Verification after deploy.** After release, on one updated TEST pipeline and its prefix:
  1. Run a build and confirm logs appear.
  2. Run `aws iam simulate-principal-policy` and confirm `allowed` for:
     - the CodeBuild role, `logs:CreateLogGroup` on the plain group ARN
     - the CloudFormation service role, `logs:DescribeLogGroups` with resource `*`
     - the pipeline management role, `logs:DescribeLogGroups` with resource `*`
  3. Create a pipeline change set and confirm that `CodeBuildLogGroup` no longer reports `SKIPPED`.

  The simulator cannot model AWS's future evaluation change, but it does confirm that the new statements match.

## 5. Gaps and observations

- **Effective date** comes only from the AWS notification (C1). The fix does not depend on the exact date.
- **Whether CodeBuild calls `CreateLogGroup` on an existing group** is not documented. This change does not need the answer (Decision 1). It is carried by #17.
- **Starters are out of this repository.** Tracked by starter issues 00#9, 01#7, and 03#4 (Decision 5). The advisory links to them.
- **MCP indexing.** *Assumption:* the MCP index includes `docs/end-user/`. Confirm with the MCP maintainer when the advisory is published.
- **Developer-owned templates beyond starters.** Applications may have added their own Lambda, Step Functions, or ECS roles that use `!GetAtt <LogGroup>.Arn` with `CreateLogGroup` or other group actions, or that grant `DescribeLogGroups` on a log group ARN. The advisory explains how to find both patterns.
- **Deprecated actions** `TagLogGroup`, `UntagLogGroup`, and `ListTagsLogGroup` remain in several statements. This is unrelated to this change (note only).
- **Affected docs**:
  - `docs/templates/v2/pipeline/template-pipeline-README.md`, `template-pipeline-github-README.md`, `template-pipeline-build-only-README.md`, `template-pipeline-s3-source-README.md`: role permission bullets and version.
  - `docs/templates/v2/account/prefix-based-infrastructure-README.md`: management role log permissions and version.
  - `docs/templates/v2/service-role/template-service-role-pipeline-README.md` (`:323`) and `template-service-role-storage-README.md` (`:333`): CloudWatch Logs permission lists and version.
  - `docs/end-user/README.md`: link to the new page.
  - New `docs/end-user/cloudwatch-logs-log-group-arn-change.md`.
  - `CHANGELOG.md` v0.0.48.

## 6. Proposed approach

1. **CodeBuild-type service roles (Decision 1).** In each of `codebuild-service-role.yml`, `postdeploy-service-role.yml`, and `promote-service-role.yml`, keep the existing `Allow*ToManageItsLogs` statement unchanged and add one statement directly after it:
   - Sid: `AllowCodeBuildToManageItsLogGroup`, `AllowPostDeployToManageItsLogGroup`, `AllowPromoteToManageItsLogGroup`
   - Action: `logs:*`
   - Resource: `Fn::Sub: "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-<Build|PostDeploy|Promote>"` (no trailing `:*`)
   - A comment explaining the two ARN forms and the April 26, 2027 change, matching the wording in starter 02.
2. **`DescribeLogGroups` on `"*"` (Decisions 2 and 6).** Add one statement to each of `storage-mgmt-role.yml`, `cloudformation-svc-role.yml`, and `pipeline-mgmt-role.yml`:
   - Sid: `LogGroupsDescribeAll`
   - Action: `logs:DescribeLogGroups` only
   - Resource: `"*"`
   - A comment saying that `DescribeLogGroups` has no resource type in the Service Authorization Reference, so `"*"` is required, and that the action is list-only.
   - Placement: directly after the existing `LogGroupsListAll` statement in `storage-mgmt-role.yml` and `cloudformation-svc-role.yml`, which stays unchanged. Directly after `ManageLogsByResourcePrefix` in `pipeline-mgmt-role.yml`.
   - The `events` permissions from #13 are not part of this change.
3. **Version headers.** PATCH bump with the release date for the seven templates listed in Section 4.2. Update the pins in the two tests that check versions.
4. **Regression guard.** Add `tests/test_cloudwatch_logs_arn_form_unit.py` as described in Section 4.2.
5. **Documentation (Decision 3).**
   - Pipeline, prefix-based, and service-role READMEs: update the role permission bullets and versions.
   - New `docs/end-user/cloudwatch-logs-log-group-arn-change.md`, linked from `docs/end-user/README.md` under "Standards and Guides". It covers:
     - what changed and when
     - who acts on what (the table in Section 3)
     - that pipeline stacks only need a redeploy
     - how to find affected statements in an application template (`!GetAtt <LogGroup>.Arn` or `...:*` used with any action other than the four stream actions, and `DescribeLogGroups` on a log group ARN)
     - before/after YAML for the starter 00/01/03 patterns, modeled on starter 02, with links to the starter issues
     - the CLI inventory one-liners
     - a self-hosting note
     - a prompt developers can give the MCP server.
   - CHANGELOG v0.0.48:
     - A `### Fixed` entry listing the six modules and seven template bumps, with the spec link, `addresses [#12]`, and a note that it addresses the `logs:DescribeLogGroups` part of [#13].
     - `### Update-Time Notes` covering:
       - Redeploy every pipeline stack before April 26, 2027.
       - Redeploy the prefix-based stack for each prefix (or the deprecated storage and pipeline service-role stacks) before the same date.
       - Self-hosted orgs sync modules first.
       - Early Validation now checks pipeline log groups.
       - Developers update application templates following the advisory.

Alternatives considered:
- **Split the existing stream statement's actions** (for example, reduce it to the four stream actions). Rejected for this change, because it alters the existing statement, and AWS advises keeping it as-is during the regional rollout. Covered by #17.
- **Use a single statement listing both ARNs.** Valid IAM. Rejected because a separate statement with its own Sid makes the purpose clear and matches AWS Example 3c and starter 02.
- **Use `Fn::GetAtt <LogGroup>.Arn` and strip `:*`.** Not possible inside the role module without adding a dependency on the log group's logical ID. The modules intentionally build ARNs from parameters (same reasoning as `bedrock-cloudwatch-role.yml:23-26`).
- **Move `DescribeLogGroups` out of `LogGroupsListAll`** instead of duplicating it. Rejected for now, because it changes an existing statement during the rollout. The duplicate is harmless.
- **Grant `DescribeLogGroups` on `log-group:*` in `pipeline-mgmt-role.yml`**, as #13 suggested. Rejected by Decision 6 for consistency with Decision 2.

## 7. Related improvements

| Item | Class | Rationale | Effort | Risk |
|------|-------|-----------|--------|------|
| ARN-form regression test (Section 6.4) | Include | Prevents the old patterns from coming back in new modules | S | Low |
| CLI inventory one-liners in the advisory | Include | Admins need to know which stacks are still unpatched before the cutoff | S | Low |
| `pipeline-mgmt-role.yml` `DescribeLogGroups` (from #13) | Include (Decision 6) | Same shape as Decision 2, same admin rollout. #13 commented on 2026-12-08. | S | Low |
| Starter 00 fix | Spin off, **created** [atlantis-starter-00-basic-apigw-lambda-nodejs#9](https://github.com/63Klabs/atlantis-starter-00-basic-apigw-lambda-nodejs/issues/9) | Separate repository | S | Low |
| Starter 01 fix | Spin off, **created** [atlantis-starter-01-basic-apigw-lambda-py#7](https://github.com/63Klabs/atlantis-starter-01-basic-apigw-lambda-py/issues/7) | Separate repository | S | Low |
| Starter 03 fix | Spin off, **created** [atlantis-starter-03-serverless-codebuild-container#4](https://github.com/63Klabs/atlantis-starter-03-serverless-codebuild-container/issues/4) | Separate repository | S | Low |
| Narrow `logs:*` in the CodeBuild-type roles and `pipeline-mgmt-role.yml:165` | Spin off, **created** [#17](https://github.com/63Klabs/atlantis-sam-templates/issues/17) | Least-privilege hardening, separate from AWS compatibility | M | Medium |
| `events:ListTargetsByRule` and `events:ListTagsForResource` for `pipeline-mgmt-role.yml` | Stays with #13 | Unrelated to CloudWatch Logs | S | Low |
| `serverless-cloudfront-cache-invalidation` and `atlantis-mcp` | Note | Listed in starter 02 #15 as needing the same review. Not reviewed in this plan, and tracked from #15. | S | Low |
| Replace deprecated `TagLogGroup`, `UntagLogGroup`, `ListTagsLogGroup` | Note | AWS is phasing them out. The replacement actions are already granted alongside them. | S | Low |
| `DescribeLogGroups` listed in resource-scoped CRUD statements | Note | Has no resource type, so these entries are ineffective (confirmed by #13's field evidence). Harmless. Left in place. | S | Low |

## 8. Risks and mitigations

| Risk | Mitigation |
|------|------------|
| Pipeline stacks are not redeployed before April 26, 2027 | Update-Time Notes, an advisory with a CLI inventory command, and about 4.5 months of lead time from release |
| Prefix-based stacks are not redeployed before the cutoff | Same as above. Only `DescribeLogGroups` is at stake, and only if AWS changes how it is evaluated. |
| Self-hosted module buckets keep the old modules | Explicit self-hosting step in Update-Time Notes and the advisory |
| `Resource: "*"` statements flagged in review | Single list-only action, justification comment citing the Service Authorization Reference, recorded as Decisions 2 and 6 |
| Early Validation now fails change sets on real log group name conflicts | Intended behavior (#13). Mentioned in Update-Time Notes. |
| `cloudformation-svc-role.yml` inline policy nears the 10,240-character limit | About 670 characters of headroom remain after this change. The existing size test catches overflow. |
| Developer application templates have unknown affected statements | Advisory explains how to search and fix them, and the MCP server can be asked to review a template |
| Version bumps break the existing version-pin tests | Update the pins in the same change |
| New `logs:*` statements flagged as wildcard actions | Each is scoped to one exact log group ARN and mirrors today's effective access (Decision 1). Narrowing is tracked in #17. |
| Starters stay unfixed while the advisory points developers at them | Starter issues created. The advisory links to them and to starter 02 as the reference. |

## 9. Locked decisions

| # | Decision | Rationale |
|---|----------|-----------|
| 1 (Q1 → A) | The new log group statement in the CodeBuild, PostDeploy, and Promote service roles grants `logs:*` on the plain log group ARN | Keeps today's effective access, matches AWS's "equivalent statement" guidance and the documented "Full access" intent, and has no risk to buildspecs. Narrowing is deferred to #17. |
| 2 (Q2 → B) | Add a separate `logs:DescribeLogGroups` statement on `Resource: "*"` to `storage-mgmt-role.yml` and `cloudformation-svc-role.yml`, keeping `LogGroupsListAll` unchanged | The action has no resource type, and #13 shows it is not authorized against a named group ARN today. Making it independent of how CloudWatch Logs evaluates it avoids broken deployments. List-only, justified by comment. |
| 3 (Q3 → A) | Publish the developer advisory as `docs/end-user/cloudwatch-logs-log-group-arn-change.md`, linked from `docs/end-user/README.md` and the CHANGELOG | A stable, discoverable page the MCP server and starter issues can cite |
| 4 (Q4) | 4a to 4c: reopened as Q5, because GitHub verification found no tracking. 4d: spun out as GitHub #17 after a duplicate check against #1 to #16. | #16 is related but covers `codebuild-crud.yml` |
| 5 (Q5 → B) | Created one issue per starter repository with the same title as starter 02 #15: 00#9, 01#7, 03#4 (2026-12-08), labeled `enhancement` | Public, linkable tracking for the developer advisory and the MCP server. The approval label is left to the maintainer. |
| 6 (Q6 → A) | Fold only the `logs:DescribeLogGroups` part of #13 into this spec, using the same `LogGroupsDescribeAll` statement on `"*"` in `pipeline-mgmt-role.yml`. #13 keeps the `events` part. A comment explaining the split was posted on #13 (2026-12-08). | One statement of the same shape as Decision 2, in the same admin rollout. Lets regression Rule B apply to every inline role policy without exceptions. |

## 10. Open questions and recommendations

No open questions.
