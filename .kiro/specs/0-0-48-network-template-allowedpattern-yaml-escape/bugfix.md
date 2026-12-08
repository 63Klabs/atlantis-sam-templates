# Bugfix Requirements Document

## Introduction

CloudFormation's own YAML parser rejects the raw text of `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml` (v0.2.0, released in v0.0.46) with `Template format error: YAML not well-formed. (line 354, column 27)`. The cause is the `\/` escape inside the double-quoted `AllowedPattern` values of `StaticOriginPath` (line 354) and `ApiOriginPath` (line 376). `\/` is a valid escape in YAML 1.2, which PyYAML and cfn-lint accept, but CloudFormation's YAML parser does not accept it. The patterns date from v0.0.29. The defect was observed on 2026-12-08 during release verification of spec 0-0-46 (`.kiro/specs/0-0-46-network-template-apioriginprotection-origin/PLAN.md`, section 11).

The supported deployment paths are the Atlantis CLI and the AWS SAM CLI (the Atlantis CLI wraps the SAM CLI). Both re-serialize the YAML through PyYAML before CloudFormation sees it, so supported deployments are not affected, which is why released stacks work. On 2026-12-08, `aws cloudformation validate-template --template-url https://63klabs.s3.us-east-2.amazonaws.com/atlantis/templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml` returned `Template format error: YAML not well-formed. (line 354, column 27)`, confirming that the published copy has the defect when CloudFormation reads it directly. The fix is cleanup and regression prevention: the published raw file becomes valid YAML for CloudFormation, and a test keeps the escape from returning and reaching a supported path through some other tool.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN CloudFormation reads the unmodified network template as raw YAML (for example `validate-template --template-url` against the published S3 copy) THEN the system rejects it with `Template format error: YAML not well-formed. (line 354, column 27)`

1.2 WHEN any `.yml` file under `templates/v2/` (including `modules/`) contains a `/` preceded by an odd number of backslashes THEN the repository test suite and cfn-lint pass, so the defect is not caught before release

### Expected Behavior (Correct)

2.1 WHEN CloudFormation reads the unmodified network template as raw YAML THEN the system SHALL parse it without a YAML format error at the `StaticOriginPath` or `ApiOriginPath` `AllowedPattern` lines

2.2 WHEN any `.yml` file under `templates/v2/` contains a `/` preceded by an odd number of backslashes THEN the repository test suite SHALL fail and report the file path and line number

### Unchanged Behavior (Regression Prevention)

3.1 WHEN the template is loaded by a YAML parser that accepted the old text (PyYAML, cfn-lint, `sam package`, `aws cloudformation package`) THEN the system SHALL CONTINUE TO decode the `StaticOriginPath` and `ApiOriginPath` `AllowedPattern` values to exactly `^$|^/$|^/[a-zA-Z0-9/_-]+[^/]$`, so stacks deployed through a re-serializing tool see no change-set difference

3.2 WHEN a `StaticOriginPath` or `ApiOriginPath` value of `""`, `/`, `/static`, `/v1/content`, or `/app/public` is supplied THEN the system SHALL CONTINUE TO accept it

3.3 WHEN a `StaticOriginPath` or `ApiOriginPath` value of `/static/`, `static`, or `/{StageId}` is supplied THEN the system SHALL CONTINUE TO reject it with the existing `ConstraintDescription`

3.4 WHEN the template is decoded THEN every other parameter, resource, condition, rule, mapping, and output SHALL CONTINUE TO be identical to v0.2.0 as released (the header comment changes to v0.2.1)

3.5 WHEN other templates use the `\\/` form (an escaped backslash followed by `/`) THEN the system SHALL CONTINUE TO accept them unchanged
