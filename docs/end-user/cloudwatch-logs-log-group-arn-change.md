# CloudWatch Logs Log Group ARN Change

AWS is changing how Amazon CloudWatch Logs authorizes IAM actions, with an effective date of April 26, 2027. This page explains what changes, what you must do before that date, and how to fix IAM statements in an application template that was created from an Atlantis starter.

- [What is changing](#what-is-changing)
- [What you need to do](#what-you-need-to-do)
- [Find affected statements in your application template](#find-affected-statements-in-your-application-template)
- [Fix: Lambda execution role (starters 00 and 01)](#fix-lambda-execution-role-starters-00-and-01)
- [Fix: CodeBuild execution role (starter 03)](#fix-codebuild-execution-role-starter-03)
- [If your role grants logs:DescribeLogGroups](#if-your-role-grants-logsdescribeloggroups)
- [Check which roles still need the update](#check-which-roles-still-need-the-update)
- [Ask the MCP server](#ask-the-mcp-server)
- [Related](#related)

## What is changing

CloudWatch Logs has two resource types with different ARN forms:

| Resource type | ARN form |
|---------------|----------|
| Log group | `arn:aws:logs:<region>:<account>:log-group:<name>` (nothing after the name) |
| Log stream | The log group ARN followed by `:*` or `:log-stream:<name>` |

Today, an IAM statement that uses a log stream ARN also grants log group actions. Starting April 26, 2027, a log stream ARN will authorize only four actions, and every other CloudWatch Logs action that authorizes on a log group (for example `logs:CreateLogGroup`) needs a log group ARN. AWS is rolling the change out region by region.

The four actions that stay scoped to log streams are:

- `logs:CreateLogStream`
- `logs:DeleteLogStream`
- `logs:GetLogEvents`
- `logs:PutLogEvents`

In CloudFormation, `Fn::GetAtt <LogGroup>.Arn` on an `AWS::Logs::LogGroup` returns the log stream form (it ends in `:*`). `Ref <LogGroup>` returns the log group name, so you can build the log group ARN with `!Sub 'arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:${<LogGroup>}'`.

AWS's documented pattern is one statement on the log group ARN for the log group actions, and one statement on the log stream ARN for the stream actions. Keep the existing log stream statement and add the log group statement next to it, so that access is not lost before, during, or after the regional rollout.

- [CloudWatch Logs identity-based policy examples, Example 3c](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/iam-identity-based-access-control-cwl.html) shows the combined policy for log group and log stream actions.
- [Actions, resources, and condition keys for Amazon CloudWatch Logs](https://docs.aws.amazon.com/service-authorization/latest/reference/list_logs.html) (Service Authorization Reference) lists the resource type each action requires. The four stream actions require `log-stream`. `logs:CreateLogGroup` requires `log-group`. `logs:DescribeLogGroups` has no resource type.

> **Note:** The April 26, 2027 date and the region-by-region rollout come from the notice AWS sent to affected accounts. The public AWS documentation linked above describes the two ARN forms but does not state the date.

## What you need to do

All of the following must happen before April 26, 2027.

| Who | What | How |
|-----|------|-----|
| Developer or operations member | Redeploy every pipeline stack | Run the pipeline stack update with `deploy.py`. The updated modules are read when the stack updates, so no template version change is required. This updates the CodeBuild, PostDeploy, Promote, and pipeline CloudFormation service roles |
| Account administrator | Redeploy each prefix-based stack | Update `prefix-based-infrastructure.yml` for each prefix. If you still use the deprecated pipeline and storage service-role stacks (`template-service-role-pipeline.yml` and `template-service-role-storage.yml`), redeploy those instead |
| Administrator of a self-hosted module bucket | Sync the updated modules first | Pipeline and prefix-based stacks read modules from your bucket, so a redeploy before the sync picks up the old modules |
| Developer | Edit your own application templates | Follow the [fixes below](#find-affected-statements-in-your-application-template). Application templates created from the starters do not receive updates from this repository |

Each stack update modifies the role's inline policy in place. No role is replaced.

## Find affected statements in your application template

An IAM statement in your application template needs a change when either of these is true:

- It grants any action other than the four stream actions on a log stream ARN. That includes `!GetAtt <LogGroup>.Arn`, an ARN that ends in `:*`, and an ARN that contains `:log-stream:`. An action list such as `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents` on a log stream ARN is the typical case.
- It grants `logs:DescribeLogGroups` only on a log group ARN.

A statement whose log group name ends in a wildcard (for example `log-group:/aws/lambda/acme-*`) matches both ARN forms and is not affected by this change.

To list candidates, search the template:

```bash
grep -n "GetAtt .*LogGroup.*\.Arn\|log-group:.*:\*" template.yml
```

The search does not find every case, so read each hit and check its actions. Check every IAM role and policy in the template, not only the roles that came from the starter.

## Fix: Lambda execution role (starters 00 and 01)

Starters 00 and 01 grant `logs:CreateLogGroup`, `logs:CreateLogStream`, and `logs:PutLogEvents` on `!GetAtt AppLogGroup.Arn`, which is a log stream ARN. Split the statement in two. Starter 02 on `main` uses this pattern.

Before:

```yaml
- Sid: LambdaAccessToWriteLogs
  Action:
  - logs:CreateLogGroup
  - logs:CreateLogStream
  - logs:PutLogEvents
  Effect: Allow
  Resource: !GetAtt AppLogGroup.Arn
```

After:

```yaml
# CloudWatch Logs uses two ARN forms. Fn::GetAtt Arn on AWS::Logs::LogGroup returns a Log Stream ARN
# (it ends in :*), which authorizes only the log stream actions. Log group actions need the plain
# Log Group ARN. From April 26, 2027 AWS no longer accepts a Log Stream ARN for log group actions.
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

Replace `AppLogGroup` with the logical ID of your `AWS::Logs::LogGroup` resource.

## Fix: CodeBuild execution role (starter 03)

Starter 03 grants `logs:CreateLogGroup`, `logs:CreateLogStream`, and `logs:PutLogEvents` on an explicit log stream ARN that ends in `:*`. The CodeBuild service role needs both a log group ARN statement and a log stream ARN statement.

Before:

```yaml
- Sid: CloudWatchLogsAccess
  Effect: Allow
  Action:
    - logs:CreateLogGroup
    - logs:CreateLogStream
    - logs:PutLogEvents
  Resource:
    - !Sub 'arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-SchedContainer:*'
```

After:

```yaml
# CloudWatch Logs uses two ARN forms. The Log Stream ARN (ends in :*) authorizes only the log stream
# actions. Log group actions need the plain Log Group ARN. From April 26, 2027 AWS no longer accepts
# a Log Stream ARN for log group actions.
- Sid: CloudWatchLogsWriteLogStreams
  Effect: Allow
  Action:
    - logs:CreateLogStream
    - logs:PutLogEvents
  Resource:
    - !Sub 'arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:${SchedContainerLogGroup}:*' # Log Stream ARN
- Sid: CloudWatchLogsCreateLogGroup
  Effect: Allow
  Action:
    - logs:CreateLogGroup
  Resource:
    - !Sub 'arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:${SchedContainerLogGroup}' # Log Group ARN (Ref is the log group name)
```

`${SchedContainerLogGroup}` is the log group name from the log group resource in the template. The literal name `/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-SchedContainer` works as well if you prefer not to reference the resource. Use your own log group name and Sids if your template differs.

After you deploy the change, verify that the policy grants only the access you intend and that your application or build still writes logs.

## If your role grants logs:DescribeLogGroups

`logs:DescribeLogGroups` has no resource type in the Service Authorization Reference, so it cannot be granted on a log group ARN with the expected result. If your role needs it, put it in its own statement with `Resource: "*"`. The action is list-only.

```yaml
- Sid: LogGroupsDescribeAll
  Effect: Allow
  Action:
    - logs:DescribeLogGroups
  Resource: "*"
```

Keep your other log statements as they are.

## Check which roles still need the update

The commands below are read-only. They list the roles in the current account that do not yet contain the new statement. IAM is global, so run each command once per account, not once per region. The commands need the IAM permissions `iam:ListRoles`, `iam:ListRolePolicies`, and `iam:GetRolePolicy`.

Pipeline CodeBuild, PostDeploy, and Promote roles that do not have the log group statement (`AllowCodeBuildToManageItsLogGroup`, `AllowPostDeployToManageItsLogGroup`, or `AllowPromoteToManageItsLogGroup`):

```bash
for role in $(aws iam list-roles --output text \
  --query "Roles[?ends_with(RoleName, '-CodeBuildServiceRole') || ends_with(RoleName, '-PostDeployServiceRole') || ends_with(RoleName, '-PromoteServiceRole')].RoleName"); do
  found=no
  for pol in $(aws iam list-role-policies --role-name "$role" --query 'PolicyNames' --output text); do
    aws iam get-role-policy --role-name "$role" --policy-name "$pol" --query 'PolicyDocument' --output json \
      | grep -Ewq 'Allow(CodeBuild|PostDeploy|Promote)ToManageItsLogGroup' && found=yes
  done
  [ "$found" = no ] && echo "Needs pipeline stack update: $role"
done
```

Pipeline CloudFormation service roles and prefix management roles that do not have `LogGroupsDescribeAll`:

```bash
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

Each listed role is fixed by redeploying the stack that owns it. The role name suffix tells you which stack:

| Role name suffix | Stack to redeploy |
|------------------|-------------------|
| `-CloudFormationSvcRole` | The pipeline stack |
| `-CodeBuildServiceRole` | The pipeline stack |
| `-PostDeployServiceRole` | The pipeline stack |
| `-PromoteServiceRole` | The pipeline stack |
| `-CloudFormation-Service-Role-Pipeline-Management` | The prefix-based stack (or the deprecated pipeline service-role stack) |
| `-CloudFormation-Service-Role-Storage-Management` | The prefix-based stack (or the deprecated storage service-role stack) |

> **Note:** DEV pipelines do not have CodeBuild-type roles, so they do not appear in the first list.

> **Note:** If your organization hosts its own module bucket, sync the updated modules before you redeploy. A redeploy against an unsynced bucket succeeds but leaves the role in these lists.

## Ask the MCP server

You can give this prompt to the Atlantis MCP server to review an application template. Change the template path if yours differs.

> Using the Atlantis MCP server, review `application-infrastructure/template.yml` for the CloudWatch Logs log group ARN change described in `docs/end-user/cloudwatch-logs-log-group-arn-change.md` of atlantis-sam-templates. List every IAM statement that grants a CloudWatch Logs action other than CreateLogStream, PutLogEvents, GetLogEvents, or DeleteLogStream on a log stream ARN (including `!GetAtt <LogGroup>.Arn`), and every statement that grants `logs:DescribeLogGroups` only on a log group ARN. Compare with the current Atlantis starter templates, and propose the corrected statements.

## Related

- [atlantis-sam-templates #12](https://github.com/63Klabs/atlantis-sam-templates/issues/12): CloudWatch Logs IAM action changes from AWS (Atlantis templates and modules)
- [atlantis-sam-templates #13](https://github.com/63Klabs/atlantis-sam-templates/issues/13): the `logs:DescribeLogGroups` part is covered by the same change
- [Starter 00 issue #9](https://github.com/63Klabs/atlantis-starter-00-basic-apigw-lambda-nodejs/issues/9)
- [Starter 01 issue #7](https://github.com/63Klabs/atlantis-starter-01-basic-apigw-lambda-py/issues/7)
- [Starter 02 issue #15](https://github.com/63Klabs/atlantis-starter-02-apigw-lambda-cache-data-nodejs/issues/15)
- [Starter 03 issue #4](https://github.com/63Klabs/atlantis-starter-03-serverless-codebuild-container/issues/4)
- [atlantis-starter-02-apigw-lambda-cache-data-nodejs](https://github.com/63Klabs/atlantis-starter-02-apigw-lambda-cache-data-nodejs) already uses the fixed pattern on `main` (`LambdaAccessToWriteLogStreams` and `LambdaAccessToCreateLogGroup`) and is the reference implementation
