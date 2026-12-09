"""
Unit tests for spec 0-0-48-codebuild-crud-policy-batchgetprojects-tag.

Sections:
  1. Module: codebuild-crud.yml by-name BatchGetProjects statement (Req 1, 2)
  2. Account template: policy names, outputs, exports (Req 3, 4)

Shared data and helpers sit at the top of the file. Both templates are loaded
with tests.cfn_test_utils.load_template. In the module, intrinsic functions are
long form, so Fn::Sub is a plain dict key. In the account template they are
shorthand, so the same node is {"!Sub": ...}; sub_value() accepts both.

Fn::Sub is simulated by render_sub(): every ${...} in the string must be
${AWS::Region}, ${AWS::AccountId}, or start with ${! (a literal that renders as
${...}). Any other placeholder fails the test.

The tests are fast example-based unit tests. No property-based tests are used.

Validates: Requirements 1.1-1.8, 2.1-2.4, 3.1-3.7, 4.1, 5.1-5.7, 5.9
"""
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.cfn_test_utils import load_template

# ---------------------------------------------------------------------------
# Shared data
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).parent.parent
MODULE = PROJECT_ROOT / "templates" / "v2" / "modules" / "pipeline-policies" / "codebuild-crud.yml"
COGNITO_MODULE = PROJECT_ROOT / "templates" / "v2" / "modules" / "pipeline-policies" / "cognito-crud.yml"
PARENT = PROJECT_ROOT / "templates" / "v2" / "account" / "account-wide-infrastructure.yml"

NEW_SID = "CodeBuildReadOwnDeploymentByName"

EXPECTED_SUB = (
    "arn:aws:codebuild:${AWS::Region}:${AWS::AccountId}:project/"
    "${!aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*"
)
EXPECTED_RENDERED = (
    "arn:aws:codebuild:us-east-2:123456789012:project/"
    "${aws:PrincipalTag/atlantis:ApplicationDeploymentId}-*"
)

# Policy names in the account template. Each has a <Policy>PolicyArn output.
POLICY_EXPORTS = [
    "CodeBuildCrud",
    "CognitoCrud",
    "SecretsReadDeployment",
    "SecretsReadApplication",
    "SecretsReadPrefix",
]

# Fixed values substituted for the pseudo parameters allowed by render_sub().
RENDER_REGION = "us-east-2"
RENDER_ACCOUNT_ID = "123456789012"

# Parsed copies of the statements that existed before this spec, taken from
# codebuild-crud.yml at commit 0aff18c. Parsed YAML is compared, so comments
# and whitespace do not matter (design D2). The module uses long-form
# Fn::Sub, so it appears as a plain dict key.
_TAG_KEY = "atlantis:ApplicationDeploymentId"
_PRINCIPAL_TAG = "${aws:PrincipalTag/atlantis:ApplicationDeploymentId}"

PRESERVED_SNAPSHOTS = {
    "CodeBuildCreateWithTagMatch": {
        "Sid": "CodeBuildCreateWithTagMatch",
        "Effect": "Allow",
        "Action": ["codebuild:CreateProject"],
        "Resource": "*",
        "Condition": {
            "StringEquals": {
                "aws:RequestTag/atlantis:ApplicationDeploymentId": _PRINCIPAL_TAG,
            },
        },
    },
    "CodeBuildManageWithTagMatch": {
        "Sid": "CodeBuildManageWithTagMatch",
        "Effect": "Allow",
        "Action": [
            "codebuild:UpdateProject",
            "codebuild:DeleteProject",
            "codebuild:BatchGetProjects",
        ],
        "Resource": "*",
        "Condition": {
            "StringEquals": {
                "aws:ResourceTag/atlantis:ApplicationDeploymentId": _PRINCIPAL_TAG,
            },
        },
    },
    "CodeBuildTagOperations": {
        "Sid": "CodeBuildTagOperations",
        "Effect": "Allow",
        "Action": ["codebuild:TagResource", "codebuild:UntagResource"],
        "Resource": "*",
        "Condition": {
            "StringEquals": {
                "aws:ResourceTag/atlantis:ApplicationDeploymentId": _PRINCIPAL_TAG,
            },
        },
    },
    "LogGroupCRUDForCodeBuild": {
        "Sid": "LogGroupCRUDForCodeBuild",
        "Effect": "Allow",
        "Action": [
            "logs:CreateLogGroup",
            "logs:DeleteLogGroup",
            "logs:PutRetentionPolicy",
            "logs:DeleteRetentionPolicy",
            "logs:TagLogGroup",
            "logs:UntagLogGroup",
            "logs:TagResource",
            "logs:UntagResource",
            "logs:ListTagsForResource",
            "logs:DescribeLogGroups",
        ],
        "Resource": [
            {"Fn::Sub": "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/*"},
        ],
    },
    "DenyCodeBuildTagTampering": {
        "Sid": "DenyCodeBuildTagTampering",
        "Effect": "Deny",
        "Action": [
            "codebuild:TagResource",
            "codebuild:UntagResource",
            "codebuild:CreateProject",
            "codebuild:UpdateProject",
        ],
        "Resource": "*",
        "Condition": {
            "StringNotEquals": {
                "aws:RequestTag/atlantis:ApplicationDeploymentId": _PRINCIPAL_TAG,
            },
            "Null": {
                "aws:RequestTag/atlantis:ApplicationDeploymentId": "false",
            },
        },
    },
}

# Current policy properties that must not change (R1.6, R2.3).
EXPECTED_POLICY_NAME = {"Fn::Sub": "${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud"}
EXPECTED_DESCRIPTION = (
    "Allows CloudFormation service roles to manage CodeBuild projects and "
    "/aws/codebuild/ log groups scoped by atlantis:ApplicationDeploymentId tag (ABAC)"
)
EXPECTED_PATH = {"Ref": "RolePath"}

_PLACEHOLDER_RE = re.compile(r"\$\{([^}]*)\}")
_SID_LINE_RE = re.compile(r"^\s*-\s*Sid:\s*(\S+)\s*$")
_BANNER_RE = re.compile(r"^\s*#\s*-{4,}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def statements():
    """Return the parsed PolicyDocument.Statement list of the codebuild-crud module."""
    module = load_template(MODULE)
    statement_list = module["Properties"]["PolicyDocument"]["Statement"]
    return statement_list if isinstance(statement_list, list) else [statement_list]


def sub_value(node):
    """Return the string inside a short-form (!Sub) or long-form (Fn::Sub) node."""
    assert isinstance(node, dict), node
    for key in ("!Sub", "Fn::Sub"):
        if key in node:
            return node[key]
    raise AssertionError(f"Not a Sub node: {node!r}")


def render_sub(template_string):
    """
    Simulate Fn::Sub for a string with no variable map.

    ${AWS::Region} and ${AWS::AccountId} are replaced with fixed values and
    ${!Literal} renders as ${Literal}. Any other placeholder raises
    AssertionError so a test cannot silently pass on an unresolved variable.
    """
    def replace(match):
        name = match.group(1)
        if name == "AWS::Region":
            return RENDER_REGION
        if name == "AWS::AccountId":
            return RENDER_ACCOUNT_ID
        if name.startswith("!"):
            return "${" + name[1:] + "}"
        raise AssertionError(
            f"Unexpected placeholder ${{{name}}} in Fn::Sub string: {template_string!r}"
        )

    return _PLACEHOLDER_RE.sub(replace, template_string)


def statement_block(raw_text, sid):
    """
    Return the raw lines of one statement as a list of strings.

    The block starts at the '- Sid: <sid>' line and ends before the next
    '- Sid:' line or the next comment banner ('# ----'), whichever comes first.
    Returns an empty list when the Sid is not found.
    """
    lines = raw_text.splitlines()
    block = []
    inside = False
    for line in lines:
        sid_match = _SID_LINE_RE.match(line)
        if inside:
            if sid_match or _BANNER_RE.match(line):
                break
            block.append(line)
        elif sid_match and sid_match.group(1).strip("\"'") == sid:
            inside = True
            block.append(line)
    return block


# ---------------------------------------------------------------------------
# Section 1: module - preserved statements and policy properties (Req 2)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("sid", sorted(PRESERVED_SNAPSHOTS))
def test_preserved_statements_unchanged(sid):
    """Each pre-existing statement exists once and equals its snapshot (R2.1, R5.5)."""
    matches = [s for s in statements() if s.get("Sid") == sid]
    assert len(matches) == 1, f"Expected exactly one statement with Sid {sid}, found {len(matches)}"
    assert matches[0] == PRESERVED_SNAPSHOTS[sid]


def test_manage_statement_keeps_batchgetprojects():
    """BatchGetProjects stays in CodeBuildManageWithTagMatch with its tag condition (R2.2, R5.5)."""
    manage = next(s for s in statements() if s.get("Sid") == "CodeBuildManageWithTagMatch")
    assert "codebuild:BatchGetProjects" in manage["Action"]
    assert manage["Condition"] == {
        "StringEquals": {
            f"aws:ResourceTag/{_TAG_KEY}": _PRINCIPAL_TAG,
        },
    }


def test_policy_properties_unchanged():
    """ManagedPolicyName, Description, Path, and policy Version keep their values (R2.3)."""
    properties = load_template(MODULE)["Properties"]
    assert properties["ManagedPolicyName"] == EXPECTED_POLICY_NAME
    assert properties["Description"] == EXPECTED_DESCRIPTION
    assert properties["Path"] == EXPECTED_PATH
    assert properties["PolicyDocument"]["Version"] == "2012-10-17"


# ---------------------------------------------------------------------------
# Section 1: module - new by-name BatchGetProjects statement (Req 1, 2.4)
# ---------------------------------------------------------------------------

def _module_text():
    """Return the raw text of the codebuild-crud module."""
    return MODULE.read_text(encoding="utf-8")


def _is_comment(line):
    return line.lstrip().startswith("#")


def _new_statement():
    """Return the new statement, failing with a clear message when it is missing."""
    matches = [s for s in statements() if s.get("Sid") == NEW_SID]
    assert len(matches) == 1, f"Expected exactly one statement with Sid {NEW_SID}, found {len(matches)}"
    return matches[0]


def _as_list(value):
    return value if isinstance(value, list) else [value]


def _rendered_resources(statement):
    """Return each Resource of a statement as a rendered string."""
    rendered = []
    for resource in _as_list(statement.get("Resource", [])):
        if isinstance(resource, dict):
            rendered.append(render_sub(sub_value(resource)))
        else:
            rendered.append(resource)
    return rendered


def _leading_comment_block(raw_text):
    """Return the comment lines at the top of the file, before the first non-comment line."""
    block = []
    for line in raw_text.splitlines():
        if not line.strip():
            continue
        if not _is_comment(line):
            break
        block.append(line)
    return block


def _comment_banner_above(raw_text, sid):
    """
    Return the contiguous comment lines directly above the '- Sid: <sid>' line.

    Blank lines between the banner and the Sid line are skipped. Returns an
    empty list when the Sid line is not found or has no banner.
    """
    lines = raw_text.splitlines()
    sid_index = None
    for index, line in enumerate(lines):
        match = _SID_LINE_RE.match(line)
        if match and match.group(1).strip("\"'") == sid:
            sid_index = index
            break
    if sid_index is None:
        return []
    index = sid_index - 1
    while index >= 0 and not lines[index].strip():
        index -= 1
    banner = []
    while index >= 0 and _is_comment(lines[index]):
        banner.append(lines[index])
        index -= 1
    banner.reverse()
    return banner


def test_new_statement_exists_once():
    """Exactly one statement has the Sid CodeBuildReadOwnDeploymentByName (R1.1, R5.2)."""
    matches = [s for s in statements() if s.get("Sid") == NEW_SID]
    assert len(matches) == 1, f"Expected exactly one statement with Sid {NEW_SID}, found {len(matches)}"


def test_new_statement_effect_action_no_condition():
    """The new statement allows only BatchGetProjects and has no Condition (R1.1, R5.2)."""
    statement = _new_statement()
    assert statement["Effect"] == "Allow"
    assert statement["Action"] == ["codebuild:BatchGetProjects"]
    assert "Condition" not in statement


def test_new_statement_resource_exact():
    """Resource is the single Fn::Sub project ARN with the principal tag literal (R1.2, R5.2)."""
    assert _new_statement()["Resource"] == [{"Fn::Sub": EXPECTED_SUB}]


def test_new_statement_resource_renders():
    """The Fn::Sub renders to the project ARN with a literal IAM variable (R1.2, R5.3)."""
    resource = _new_statement()["Resource"]
    assert len(resource) == 1
    assert render_sub(sub_value(resource[0])) == EXPECTED_RENDERED


def test_new_statement_position():
    """The new statement sits directly between the Create and Manage statements (R1.4, R5.2)."""
    sids = [s.get("Sid") for s in statements()]
    assert NEW_SID in sids, f"{NEW_SID} not found in {sids}"
    new_index = sids.index(NEW_SID)
    assert sids.index("CodeBuildCreateWithTagMatch") + 1 == new_index
    assert new_index == sids.index("CodeBuildManageWithTagMatch") - 1


def test_only_one_statement_added():
    """The module has the five preserved statements plus the new one, nothing else (R2.4)."""
    sids = [s.get("Sid") for s in statements()]
    assert sorted(sids) == sorted(set(PRESERVED_SNAPSHOTS) | {NEW_SID})


def test_no_unconditioned_wide_batchgetprojects():
    """
    No Allow statement grants BatchGetProjects (directly or through a wildcard
    action) without a Condition on a resource of '*' or 'project/*' (R1.3, R5.4).
    """
    for statement in statements():
        if statement.get("Effect") != "Allow" or "Condition" in statement:
            continue
        actions = _as_list(statement.get("Action", []))
        grants_batch_get = any(
            action in ("*", "codebuild:*", "codebuild:BatchGetProjects") for action in actions
        )
        if not grants_batch_get:
            continue
        for resource in _rendered_resources(statement):
            assert resource != "*", (
                f"{statement.get('Sid')} allows BatchGetProjects on '*' without a Condition"
            )
            assert not resource.endswith(":project/*"), (
                f"{statement.get('Sid')} allows BatchGetProjects on every project without a Condition"
            )


def test_new_statement_has_no_logs_text():
    """No non-comment line of the new statement contains 'logs:' (R1.8, R5.7)."""
    block = statement_block(_module_text(), NEW_SID)
    assert block, f"Statement {NEW_SID} not found in the module text"
    code_lines = [line for line in block if not _is_comment(line)]
    assert not [line for line in code_lines if "logs:" in line]


def test_header_states_tag_dependency():
    """The leading comment block names the parameters and the tag and naming dependency (R1.7)."""
    header = "\n".join(_leading_comment_block(_module_text()))
    for required in (
        "OrgPrefix",
        "RolePath",
        "atlantis:ApplicationDeploymentId",
        "<Prefix>-<ProjectId>-<StageId>-*",
    ):
        assert required in header, f"Header comment block does not mention {required!r}"


def test_new_statement_comment_warns_against_wildcard():
    """The banner above the new statement warns against project/* and plaintext variables (R1.5)."""
    banner = "\n".join(_comment_banner_above(_module_text(), NEW_SID))
    assert banner, f"No comment banner found above {NEW_SID}"
    assert "project/*" in banner
    assert "plaintext" in banner


# ---------------------------------------------------------------------------
# Section 1: module - AWS::Include compatibility (Req 1.6)
# ---------------------------------------------------------------------------

_SHORTHAND_TAG_RE = re.compile(
    r"!(Sub|Ref|GetAtt|If|Join|Select|Split|ImportValue|FindInMap|Equals|Not|And|Or|Base64|Cidr|GetAZs)\b"
)


def test_module_is_resource_body_only():
    """The module is a bare resource body: only Type and Properties, no Resources key (R1.6, R5.6)."""
    module = load_template(MODULE)
    assert set(module.keys()) == {"Type", "Properties"}
    assert module["Type"] == "AWS::IAM::ManagedPolicy"
    assert "Resources" not in module


def test_module_has_no_shorthand_tags():
    """No non-comment line uses a YAML shorthand intrinsic tag, which AWS::Include rejects (R1.6, R5.6)."""
    offenders = [
        f"line {number}: {line.strip()}"
        for number, line in enumerate(_module_text().splitlines(), start=1)
        if not _is_comment(line) and _SHORTHAND_TAG_RE.search(line)
    ]
    assert not offenders, f"Shorthand intrinsic tags found: {offenders}"


# ---------------------------------------------------------------------------
# Section 2: account template - policy names, outputs, exports (Req 3)
# ---------------------------------------------------------------------------

# Logical ID of the AWS::Include resource behind each policy in the account
# template. The <Policy>PolicyArn output is a Ref to it.
POLICY_RESOURCE_IDS = {
    "CodeBuildCrud": "CloudFormationCodeBuildPolicy",
    "CognitoCrud": "CloudFormationCognitoPolicy",
    "SecretsReadDeployment": "SecretsReadDeploymentPolicy",
    "SecretsReadApplication": "SecretsReadApplicationPolicy",
    "SecretsReadPrefix": "SecretsReadPrefixPolicy",
}

# Policy name output -> module that defines the real ManagedPolicyName.
NAME_OUTPUT_MODULES = {
    "CodeBuildCrudPolicyName": MODULE,
    "CognitoCrudPolicyName": COGNITO_MODULE,
}

EXPECTED_MODULE_POLICY_NAMES = {
    MODULE: "${OrgPrefix}-ManagedPolicyForPipeline-CodeBuildCrud",
    COGNITO_MODULE: "${OrgPrefix}-ManagedPolicyForPipeline-CognitoCrud",
}


def _ref_value(node):
    """Return the target of a short-form (!Ref) or long-form (Ref) node."""
    assert isinstance(node, dict), node
    for key in ("!Ref", "Ref"):
        if key in node:
            return node[key]
    raise AssertionError(f"Not a Ref node: {node!r}")


def test_policy_resource_ids_exist():
    """Every logical ID used by the export test is a resource of the account template."""
    resources = load_template(PARENT)["Resources"]
    for policy, resource_id in POLICY_RESOURCE_IDS.items():
        assert resource_id in resources, f"{policy}: resource {resource_id} not found"


def test_template_has_no_projectpipeline_text():
    """The account template no longer contains 'ProjectPipeline-' anywhere (R3.7, R5.9)."""
    text = PARENT.read_text(encoding="utf-8")
    offenders = [
        f"line {number}: {line.strip()}"
        for number, line in enumerate(text.splitlines(), start=1)
        if "ProjectPipeline-" in line
    ]
    assert not offenders, f"'ProjectPipeline-' still present: {offenders}"


@pytest.mark.parametrize("policy", POLICY_EXPORTS)
def test_policy_export_names(policy):
    """Each <Policy>PolicyArn output exports the ManagedPolicyForPipeline name and refs its policy (R3.1, R3.2, R5.9)."""
    outputs = load_template(PARENT)["Outputs"]
    output_id = f"{policy}PolicyArn"
    assert output_id in outputs, f"Output {output_id} not found"
    output = outputs[output_id]
    assert "Export" in output, f"Output {output_id} has no Export"
    assert sub_value(output["Export"]["Name"]) == f"${{OrgPrefix}}-ManagedPolicyForPipeline-{policy}-Arn"
    assert _ref_value(output["Value"]) == POLICY_RESOURCE_IDS[policy]


@pytest.mark.parametrize("output_id", sorted(NAME_OUTPUT_MODULES))
def test_name_outputs_equal_module_policy_names(output_id):
    """CodeBuild and Cognito name outputs equal the module's ManagedPolicyName and are not exported (R3.3, R3.6, R5.9)."""
    outputs = load_template(PARENT)["Outputs"]
    assert output_id in outputs, f"Output {output_id} not found"
    output = outputs[output_id]
    module_name = load_template(NAME_OUTPUT_MODULES[output_id])["Properties"]["ManagedPolicyName"]
    assert sub_value(output["Value"]) == sub_value(module_name)
    assert "Export" not in output, f"Output {output_id} must not be exported"


def test_orgprefix_description_names_real_policy():
    """The OrgPrefix description example is the real CodeBuild policy name (R3.4, R5.9)."""
    description = load_template(PARENT)["Parameters"]["OrgPrefix"]["Description"]
    assert "'ACME-ManagedPolicyForPipeline-CodeBuildCrud'" in description


@pytest.mark.parametrize("module_path", [MODULE, COGNITO_MODULE], ids=lambda path: path.name)
def test_module_policy_names_unchanged(module_path):
    """The CodeBuild and Cognito module ManagedPolicyName values are the real names (R3.6)."""
    name = load_template(module_path)["Properties"]["ManagedPolicyName"]
    assert sub_value(name) == EXPECTED_MODULE_POLICY_NAMES[module_path]
