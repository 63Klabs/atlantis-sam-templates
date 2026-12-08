# SPEC: Template Size Limit for Inline Deployment

## Status: Future (spun out of 0-0-46 release verification, 2026-12-08)

## Summary

CloudFormation accepts at most 51,200 bytes when a template is sent inline (`TemplateBody`, `--template-body`). A template read from S3 (`TemplateURL`, `--template-url`) can be up to 1 MB. The console's file upload and `sam deploy --s3-bucket` go through S3, so released templates work for the team. Two templates are already over the inline limit, two are close, and nothing warns a developer when a change pushes a template over. Several READMEs show `--template-body file://...` examples that fail once a template crosses the limit.

## Scope update (2026-12-08)

The maintainer supports only the Atlantis CLI and the SAM CLI as deployment paths. `sam deploy` uploads the template to S3 and passes a template URL, where the limit is 1 MB, so the 51,200-byte inline limit does not affect supported deployments. This spec stays as a low-priority future item. The remaining parts worth doing are the developer size check (warn near 51,200 bytes, fail at 1 MB) and the `--template-body` README examples.

## Findings (measured 2026-12-08)

| Template | Bytes | Inline limit |
|---|---|---|
| `templates/v2/pipeline/template-pipeline-s3-source.yml` | 54,135 | Over by 2,935 |
| `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml` | 52,847 | Over by 1,647 |
| `templates/v2/pipeline/template-pipeline.yml` | 48,885 | 2,315 under |
| `templates/v2/pipeline/template-pipeline-github.yml` | 47,928 | 3,272 under |

Comment bytes in the two oversized templates:

| Template | Top-level comments | Indented comments | Subsection dividers |
|---|---|---|---|
| network | 2,898 | 3,798 | 990 |
| pipeline-s3-source | 3,933 | 9,928 | not measured |

Most top-level comments are the header and section comment blocks that `template-comments-meta-outputs.md` requires and says not to modify. The `# >!` lines are directives and should stay.

READMEs with `--template-body` examples: `docs/templates/v2/service-role/template-service-role-pipeline-README.md` (including one for `template-pipeline.yml`), `template-service-role-storage-README.md`, `template-service-role-codeconnections-github-README.md`, and `template-service-role-api-gateway-cloudwatch-README.md`.

## Options

- **A. Deploy from S3 and document it (recommended).** Note in each oversized template's README that it must be deployed with `--template-url`, the console upload, or `sam deploy --s3-bucket`. Change the `--template-body` examples for templates near the limit to `--template-url`.
- **B. Trim the templates (stopgap).** For the network template, removing the commented-out conditions and the explanatory resource comments frees roughly 1,500 bytes, which is about the 1,647 bytes needed and leaves no margin. Shortening the eight repeated function-ARN `ConstraintDescription` values (about 170 bytes each) and the four deprecated parameter descriptions frees roughly another 1,500 bytes. Together that is about 3 KB, enough to get under the limit but not enough to stay under for long. The s3-source template has more removable indented comments, so B is likely easier there (not analyzed line by line). Description changes are PATCH-level under `template-version-control.md`.
- **C. Move resource bodies into `AWS::Include` modules,** as the pipeline templates already do. `AWS::Include` cannot be used in the `Parameters` section, and `Parameters` is the largest section in both templates (network 23,008 bytes, s3-source 21,771 bytes), so only resources can move.
  - s3-source: it already uses 28 includes. The inline `ProjectPipeline` (about 7,000 bytes) and `CodePipelineServiceRole` (about 3,000 bytes) would bring it to roughly 44.5 KB. The `S3ModuleLocation` and `S3ModuleNamespace` parameters already exist. The pipeline definition is specific to the S3 source, so the modules would have a single consumer.
  - network: `CloudFrontDistribution` alone is 10,543 bytes; moving it would bring the template to roughly 44 KB after adding the module source parameters (about 1,200 bytes). The template has no `S3ModuleLocation` today, and the canonical definition has no default, so adding it is a new required parameter for existing stacks. Most network unit tests inspect `CloudFrontDistribution` and would need to load the module, cfn-lint would no longer validate the resource (E6101 suppression), and the many `!If` expressions would need long-form syntax.
  - Both: modules are not versioned, so a published module change reaches every stack at its next update, independent of the template version. Modules still load from S3, so the only gain is that the parent can be sent inline.
- **D. Remove the four deprecated origin-event function parameters** at the next breaking version of the network template. That saves about 2 KB.

## Developer check

Add a fast check that flags a template as it approaches or crosses the inline limit while development tasks run:

1. **Unit test** (for example `tests/test_template_size_unit.py`): measure every `templates/v2/**/*.yml` file. Emit a pytest warning above a warning threshold (for example 90%, 46,080 bytes) and above 51,200 bytes, naming the template and its size. Fail only above 1 MB, the hard S3 limit. Spec validation tasks and `buildspec.yml` already run `pytest`, so the warning shows up without extra steps.
2. **Steering line:** in the spec workflow steering, require the validation task of any spec that modifies a template to report the template's size before and after the change, and to add the README deployment note if it crosses 51,200 bytes.
3. **Optional Kiro hook:** on save of `templates/v2/**/*.yml`, report the file size when it is over the warning threshold.

## Open Questions

1. Which option or combination: A only, A + B, or A + C later?
2. Warning threshold: 90% (46,080 bytes) or another value?
3. Should the size check warn only, or fail for templates that the docs show deployed with `--template-body`?
4. Should it be a GitHub issue as well as this SPEC.md?
