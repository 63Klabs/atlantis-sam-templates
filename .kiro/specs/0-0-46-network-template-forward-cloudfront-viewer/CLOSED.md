# Closed: Network template: forward CloudFront-Viewer-Address to the API Gateway origin

> **Status**: Closed 2026-12-08 without implementation. No template, management role, test, or version changed under this spec.
> **Issue**: [ISSUE.md](ISSUE.md) (GitHub [#9](https://github.com/63Klabs/atlantis-sam-templates/issues/9))
> **Plan**: [PLAN.md](PLAN.md) (Decision 9)
> **Delivered by**: [0-0-46-network-template-apioriginprotection-origin](../0-0-46-network-template-apioriginprotection-origin/) (GitHub #10, released in v0.0.46)

## Why this spec has no requirements, design, or tasks

The issue asked for the API behaviors to forward `CloudFront-Viewer-Address` to the API Gateway origin, on the assumption that the managed `AllViewerExceptHostHeader` origin request policy does not forward CloudFront headers.

Runtime checks on 2026-11-08 (recorded in [#10 PLAN.md, Section 2.1](../0-0-46-network-template-apioriginprotection-origin/PLAN.md)) showed that assumption is false for Regional APIs:

- A Regional API behind the distribution already receives `CloudFront-Viewer-Address` with the true viewer address under the managed policy.
- A viewer-sent `CloudFront-Viewer-Address` is replaced with CloudFront's own value, so it cannot be spoofed by the viewer.
- `requestContext.identity.sourceIp` on a Regional API is also the true viewer address.
- An edge-optimized API receives neither. The AWS-managed distribution in front of the API drops the header, and `sourceIp` is an edge address. No setting on the Atlantis distribution can change that.

The request was already satisfied on Regional APIs and cannot be satisfied on edge-optimized APIs, so nothing was built.

## Why this folder uses the 0-0-46 prefix

This spec was planned during the v0.0.46 cycle alongside #10, which edits the same network template. The two plans were locked together on 2026-11-08, and #10 absorbed the documentation work. Per Decision 7, this spec stayed open until #10 and the ingress documentation shipped.

The folder was briefly renamed to `0-0-48-...` while deciding whether it still needed work. It was moved back because v0.0.46 is the release in which the outcome shipped, and because #10's PLAN.md links to this path.

## Closure checks (2026-12-08, `dev` at `4a4edb4`, v0.0.47)

| Item | Result |
|------|--------|
| API behaviors use the managed `AllViewerExceptHostHeader` policy | Unchanged. `templates/v2/network/template-network-route53-cloudfront-s3-apigw.yml` v0.2.0, `OriginRequestPolicyId` `b689b0a8-53d0-40ab-baf2-68738e2966ac` on the default behavior (when the API is at the root) and on the path-based API behavior |
| No custom origin request policy permissions on the management role | Unchanged. `network-cloudfront-mgmt-policy.yml` grants read actions only, which is correct because no custom policy is needed |
| Ingress documentation (hand-off to #10) | Shipped in v0.0.46. `docs/end-user/api-ingress-standard.md` covers Regional versus edge-optimized APIs, `CloudFront-Viewer-Address`, parsing `X-Forwarded-For` right to left, and that HTTP APIs and IPv6 viewers were not tested |
| Network template README links to the ingress page | Shipped in v0.0.46 |
| Test pinning the managed policy ID (optional hand-off) | Shipped in v0.0.46. `tests/test_network_template_unit.py` (`MANAGED_ALL_VIEWER_EXCEPT_HOST_HEADER_ID`) |
| Origin secret header so header-based client IP is trustworthy against direct calls | Shipped in v0.0.46 as `ApiOriginProtection` (#10) |

## Not done, and still open as notes only

- Removing the deprecated `HeadersToForwardToApi` parameter. It is unused, but removing it is a breaking parameter change.
- Testing HTTP APIs (`requestContext.http.sourceIp`) and IPv6 viewers. The ingress page tells users to verify these in their own environment.

## Closing the GitHub issue

Close #9 as completed by #10 with a comment along these lines:

> The managed `AllViewerExceptHostHeader` policy already delivers `CloudFront-Viewer-Address` to a Regional API, and a viewer-sent value is replaced by CloudFront. Edge-optimized APIs receive neither the header nor an accurate `sourceIp`, and no distribution setting can change that. Guidance shipped in v0.0.46: see `docs/end-user/api-ingress-standard.md`. Origin protection shipped as `ApiOriginProtection` (#10).
