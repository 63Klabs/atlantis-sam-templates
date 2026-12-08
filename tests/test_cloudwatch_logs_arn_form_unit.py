"""
Regression tests for the CloudWatch Logs log group / log stream ARN change.

From April 26, 2027 AWS requires a log group ARN
(``arn:aws:logs:<region>:<account>:log-group:<name>``) to authorize log group
actions. A log stream ARN (ending in ``:*`` or ``:log-stream:<name>``) will
authorize only the four stream actions.

This file holds the shared helpers (task 1.1) used by the rules and tests added
in later tasks:

- Rule A: a log stream ARN naming a literal log group, used with a non-stream
  action, needs a matching statement on the log group ARN.
- Rule B: ``logs:DescribeLogGroups`` named in an identity policy needs a
  statement granting it on ``"*"`` in the same document.

Helper behavior (see design.md "Test Design"):

- Identity policy documents are ``Properties.Policies[].PolicyDocument`` of an
  ``AWS::IAM::Role`` and ``Properties.PolicyDocument`` of an ``AWS::IAM::Policy``
  or ``AWS::IAM::ManagedPolicy``. Trust policies and resource policies are
  skipped.
- ``Resource`` entries are reduced to strings. Forms that cannot be reduced to a
  string are returned as the ``UNRESOLVED`` sentinel so rules can fail closed.
- ``${...}`` placeholders are neutralized by ``normalize`` before ARNs are
  classified, because placeholders such as ``${AWS::Region}`` contain colons.

Spec: .kiro/specs/0-0-48-cloudwatch-logs-iam-action-changes-from-aws/

Validates: Requirements 6.1
"""

import fnmatch
import json
import os
import re
import sys
from pathlib import Path

import pytest

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.cfn_test_utils import load_template


REPO_ROOT = Path(__file__).parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates" / "v2"

IDENTITY_POLICY_RESOURCE_TYPES = (
    "AWS::IAM::Role",
    "AWS::IAM::Policy",
    "AWS::IAM::ManagedPolicy",
)

# The four CloudWatch Logs actions whose required resource type is a log stream.
STREAM_ACTIONS = {
    "logs:createlogstream",
    "logs:deletelogstream",
    "logs:getlogevents",
    "logs:putlogevents",
}

# Classification patterns, applied to ``normalize(resource_string)``.
# The ``[^:*]+`` name class keeps wildcard log group names out of Rule A: a
# trailing ``*`` in the name matches both ARN forms, so those statements are
# not affected by the AWS change.
STREAM_STAR = re.compile(r"^(?P<group>.*:log-group:(?P<name>[^:*]+)):\*$")
STREAM_NAMED = re.compile(r"^(?P<group>.*:log-group:(?P<name>[^:*]+)):log-stream:.*$")


class _Unresolved:
    """Sentinel for a ``Resource`` entry that cannot be reduced to a string."""

    def __repr__(self):
        return "UNRESOLVED"

    __str__ = __repr__


UNRESOLVED = _Unresolved()


def iter_yaml_files():
    """Return every ``*.yml`` and ``*.yaml`` file under templates/v2, sorted."""
    files = set(TEMPLATES_DIR.rglob("*.yml")) | set(TEMPLATES_DIR.rglob("*.yaml"))
    return sorted(files)


def _iter_resource_bodies(data):
    """Yield ``(logical_id, resource_body)`` for a template or a module file.

    A module file has a top-level ``Type`` and is one resource body. A template
    has ``Resources``; entries without a ``Type`` (``Fn::Transform`` include
    stubs) are skipped.
    """
    if not isinstance(data, dict):
        return
    if "Type" in data:
        yield "<module>", data
        return
    resources = data.get("Resources")
    if not isinstance(resources, dict):
        return
    for logical_id, body in resources.items():
        if isinstance(body, dict) and "Type" in body:
            yield logical_id, body


def iter_identity_policy_documents(path, data):
    """Yield ``(label, policy_document)`` for each identity policy document.

    Covers ``Properties.Policies[].PolicyDocument`` of ``AWS::IAM::Role`` and
    ``Properties.PolicyDocument`` of ``AWS::IAM::Policy`` and
    ``AWS::IAM::ManagedPolicy``. ``AssumeRolePolicyDocument`` and resource
    policies (S3, SNS, and others) are skipped.

    Args:
        path: The file the data was loaded from (used in the label).
        data: The loaded template or module (``load_template`` output).
    """
    try:
        rel = Path(path).resolve().relative_to(TEMPLATES_DIR.resolve()).as_posix()
    except ValueError:
        rel = str(path)

    for logical_id, body in _iter_resource_bodies(data):
        resource_type = body.get("Type")
        if resource_type not in IDENTITY_POLICY_RESOURCE_TYPES:
            continue
        properties = body.get("Properties")
        if not isinstance(properties, dict):
            continue

        if resource_type == "AWS::IAM::Role":
            policies = properties.get("Policies")
            if not isinstance(policies, list):
                continue
            for index, policy in enumerate(policies):
                if not isinstance(policy, dict):
                    continue
                document = policy.get("PolicyDocument")
                if isinstance(document, dict):
                    yield f"{rel}:{logical_id}.Policies[{index}]", document
        else:
            document = properties.get("PolicyDocument")
            if isinstance(document, dict):
                yield f"{rel}:{logical_id}.PolicyDocument", document


def as_list(x):
    """Return ``x`` as a list: None becomes ``[]``, a scalar is wrapped."""
    if x is None:
        return []
    if isinstance(x, list):
        return x
    return [x]


def _if_branches(item):
    """Return the two branches of a ``Fn::If`` / ``!If`` item, else None."""
    if isinstance(item, dict) and len(item) == 1:
        key = next(iter(item))
        if key in ("Fn::If", "!If"):
            value = item[key]
            if isinstance(value, list) and len(value) == 3:
                return value[1], value[2]
    return None


def iter_statements(document):
    """Yield each statement dict of a policy document.

    ``Statement`` may be a dict or a list. A list item of the form
    ``{"Fn::If": [cond, a, b]}`` or ``{"!If": [cond, a, b]}`` yields each branch
    that is a dict with an ``Effect``. ``AWS::NoValue`` branches are skipped.
    """
    if not isinstance(document, dict):
        return
    for item in as_list(document.get("Statement")):
        branches = _if_branches(item)
        if branches is not None:
            for branch in branches:
                if isinstance(branch, dict) and "Effect" in branch:
                    yield branch
        elif isinstance(item, dict) and "Effect" in item:
            yield item


def _resource_entry_string(entry):
    """Reduce one ``Resource`` entry to a string, or return ``UNRESOLVED``."""
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict) and len(entry) == 1:
        key = next(iter(entry))
        if key in ("Fn::Sub", "!Sub"):
            value = entry[key]
            if isinstance(value, str):
                return value
            if isinstance(value, list) and value and isinstance(value[0], str):
                return value[0]
    return UNRESOLVED


def resource_strings(statement):
    """Return the string form of each ``Resource`` entry of a statement.

    Accepts a plain string, ``{"Fn::Sub": "..."}``,
    ``{"Fn::Sub": ["...", {...}]}`` (first element), ``{"!Sub": "..."}``, or a
    list of those. Any other form (``Fn::GetAtt``, ``Ref``, ``Fn::ImportValue``,
    ``Fn::If``, and so on) is returned as the ``UNRESOLVED`` sentinel.
    """
    return [_resource_entry_string(entry) for entry in as_list(statement.get("Resource"))]


def normalize(arn):
    """Replace every ``${...}`` placeholder with a colon-free ``<...>`` token.

    ``${AWS::Region}`` becomes ``<AWS__Region>``. ``*`` is left untouched.
    """
    return re.sub(r"\$\{[^}]*\}", lambda m: "<" + m.group(0)[2:-1].replace(":", "_") + ">", arn)


def _actions(statement):
    """Return the string actions of a statement (``Action`` only)."""
    return [a for a in as_list(statement.get("Action")) if isinstance(a, str)]


def _is_allow(statement):
    return statement.get("Effect") == "Allow"


def _is_logs_action(action):
    """True when the action is a ``logs:`` action or the all-services wildcard."""
    lowered = action.lower()
    return lowered.startswith("logs:") or lowered == "*"


# ---------------------------------------------------------------------------
# Rule A (Requirement 6.2)
# ---------------------------------------------------------------------------


def check_rule_a(document, label="<document>"):
    """Apply Rule A to one identity policy document and return the findings.

    Rule A: an ``Allow`` statement with a ``logs:`` action and a log stream ARN
    resource that names a literal log group (``log-group:<name>:*`` or
    ``log-group:<name>:log-stream:...``, where ``<name>`` has no wildcard), that
    grants an action other than the four stream actions (including ``logs:*``),
    needs a statement in the same document that grants that action on the
    matching log group ARN.

    The rule fails closed:

    - ``NotAction`` in an ``Allow`` statement is reported, because the actions
      it grants cannot be listed. ``NotResource`` is reported in a statement
      with a ``logs:`` action.
    - A resource that cannot be reduced to a string (``UNRESOLVED``) in a
      statement with a ``logs:`` action is reported.

    Action coverage uses case-insensitive ``fnmatch``, so a group statement
    with ``logs:*`` covers ``logs:*`` and ``logs:CreateLogGroup`` in the stream
    statement.

    Args:
        document: A policy document (a dict with ``Statement``).
        label: Text that names the document in findings.

    Returns:
        A list of finding strings. Empty when the document passes.
    """
    findings = []
    statements = [s for s in iter_statements(document) if _is_allow(s)]

    for statement in statements:
        sid = statement.get("Sid", "<no Sid>")

        if "NotAction" in statement:
            findings.append(
                f"{label}: statement {sid} uses NotAction; Rule A cannot tell whether it grants "
                f"logs: actions, review manually"
            )
            continue

        actions = _actions(statement)
        if not any(_is_logs_action(a) for a in actions):
            continue

        if "NotResource" in statement:
            findings.append(
                f"{label}: statement {sid} uses NotResource with a logs: action; "
                f"Rule A cannot classify it, review manually"
            )
            continue

        extra = [a for a in actions if a.lower() not in STREAM_ACTIONS]
        for resource in resource_strings(statement):
            if resource is UNRESOLVED:
                findings.append(
                    f"{label}: statement {sid} has a logs: action on a Resource that cannot be "
                    f"classified (UNRESOLVED); use an Fn::Sub log group or log stream ARN string"
                )
                continue

            match = STREAM_STAR.match(normalize(resource)) or STREAM_NAMED.match(normalize(resource))
            if not match:
                continue
            group = match.group("group")

            for action in extra:
                covered = any(
                    group in [normalize(r) for r in resource_strings(other) if r is not UNRESOLVED]
                    and any(fnmatch.fnmatch(action.lower(), p.lower()) for p in _actions(other))
                    for other in statements
                )
                if not covered:
                    findings.append(
                        f"{label}: statement {sid} grants {action} on log stream ARN {resource} "
                        f"without a statement granting it on the log group ARN "
                        f"(from April 26, 2027 AWS requires the log group ARN for non-stream actions)"
                    )
    return findings


@pytest.mark.parametrize(
    "path",
    iter_yaml_files(),
    ids=lambda p: p.relative_to(TEMPLATES_DIR).as_posix(),
)
def test_rule_a_all_templates(path):
    """Rule A holds for every identity policy document in every template and module."""
    data = load_template(path)
    findings = []
    for label, document in iter_identity_policy_documents(path, data):
        findings.extend(check_rule_a(document, label))
    assert not findings, "\n".join(findings)


# ---------------------------------------------------------------------------
# Rule B (Requirement 6.3)
# ---------------------------------------------------------------------------

DESCRIBE_LOG_GROUPS = "logs:describeloggroups"

# Files (relative to templates/v2) that Rule B does not apply to, with the reason.
# Keep this list as short as possible: each entry is an identity policy document that
# names logs:DescribeLogGroups without a "*" grant in the same document.
RULE_B_ALLOWLIST = {
    "modules/pipeline-policies/codebuild-crud.yml": (
        "Managed policy attached to pipeline CloudFormation service roles, which receive "
        "logs:DescribeLogGroups on * from cloudformation-svc-role.yml (Decision 2). "
        "Its log group scope is tracked in GitHub #16."
    ),
}


def _lists_describe_log_groups(statement):
    """True when the statement names the literal action ``logs:DescribeLogGroups``.

    Matching is case-insensitive. Wildcards such as ``logs:*`` do not match.
    """
    return any(a.lower() == DESCRIBE_LOG_GROUPS for a in _actions(statement))


def check_rule_b(document, label="<document>"):
    """Apply Rule B to one identity policy document and return the findings.

    Rule B: when an ``Allow`` statement lists the literal action
    ``logs:DescribeLogGroups``, a statement in the same document must grant that
    action on ``"*"`` (``Resource`` equal to ``"*"`` or ``["*"]``). The action has
    no resource type, so a grant on a log group ARN does not authorize it
    reliably after April 26, 2027. Wildcard actions such as ``logs:*`` do not
    trigger the rule.

    Args:
        document: A policy document (a dict with ``Statement``).
        label: Text that names the document in findings.

    Returns:
        A list of finding strings. Empty when the document passes.
    """
    statements = [s for s in iter_statements(document) if _is_allow(s)]
    naming = [s for s in statements if _lists_describe_log_groups(s)]
    if not naming:
        return []

    covered = any(as_list(s.get("Resource")) == ["*"] for s in naming)
    if covered:
        return []

    sids = ", ".join(str(s.get("Sid", "<no Sid>")) for s in naming)
    return [
        f"{label}: statement(s) {sids} list logs:DescribeLogGroups, but no statement in the same "
        f"document grants it on Resource \"*\" (the action has no resource type; add a statement "
        f"with Action logs:DescribeLogGroups and Resource \"*\")"
    ]


@pytest.mark.parametrize(
    "path",
    [p for p in iter_yaml_files() if p.relative_to(TEMPLATES_DIR).as_posix() not in RULE_B_ALLOWLIST],
    ids=lambda p: p.relative_to(TEMPLATES_DIR).as_posix(),
)
def test_rule_b_all_templates(path):
    """Rule B holds for every identity policy document, except allowlisted files."""
    data = load_template(path)
    findings = []
    for label, document in iter_identity_policy_documents(path, data):
        findings.extend(check_rule_b(document, label))
    assert not findings, "\n".join(findings)


def test_rule_b_allowlist_not_stale():
    """Each allowlisted file exists, still lists logs:DescribeLogGroups, and has a reason."""
    for relative, reason in RULE_B_ALLOWLIST.items():
        path = TEMPLATES_DIR / relative
        assert path.is_file(), f"Rule B allowlist entry no longer exists: {relative}"
        assert reason.strip(), f"Rule B allowlist entry has no reason: {relative}"
        data = load_template(path)
        listed = any(
            _lists_describe_log_groups(statement)
            for _label, document in iter_identity_policy_documents(path, data)
            for statement in iter_statements(document)
            if _is_allow(statement)
        )
        assert listed, (
            f"Rule B allowlist entry is stale, {relative} no longer lists logs:DescribeLogGroups; "
            f"remove it from RULE_B_ALLOWLIST"
        )


# ---------------------------------------------------------------------------
# Sanity tests for the helpers (task 1.1).
# ---------------------------------------------------------------------------


def test_iter_yaml_files_finds_templates_and_modules():
    files = iter_yaml_files()
    names = {f.relative_to(TEMPLATES_DIR).as_posix() for f in files}
    assert files == sorted(files)
    assert "modules/pipeline/codebuild-service-role.yml" in names
    assert "pipeline/template-pipeline.yml" in names


def test_normalize_neutralizes_placeholder_colons():
    arn = "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-Build:*"
    assert normalize(arn) == (
        "arn:aws:logs:<AWS__Region>:<AWS__AccountId>:log-group:/aws/codebuild/<Prefix>-Build:*"
    )
    assert normalize("*") == "*"


def test_stream_patterns_classify_normalized_arns():
    star = normalize("arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/x/${Prefix}-Build:*")
    named = normalize("arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/x/${Prefix}-Build:log-stream:s")
    group = "arn:aws:logs:<AWS__Region>:<AWS__AccountId>:log-group:/x/<Prefix>-Build"

    assert STREAM_STAR.match(star).group("group") == group
    assert STREAM_NAMED.match(named).group("group") == group
    assert not STREAM_STAR.match(group)
    assert not STREAM_STAR.match("*")
    # Wildcard group names are not stream-form (Verified Behavior 3).
    assert not STREAM_STAR.match(normalize("arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:*"))
    assert not STREAM_STAR.match(normalize("arn:aws:logs:r:a:log-group:/aws/lambda/${Prefix}-*"))


def test_resource_strings_forms():
    assert resource_strings({"Resource": "*"}) == ["*"]
    assert resource_strings({"Resource": {"Fn::Sub": "a-${X}"}}) == ["a-${X}"]
    assert resource_strings({"Resource": {"Fn::Sub": ["a-${X}", {"X": "y"}]}}) == ["a-${X}"]
    assert resource_strings({"Resource": {"!Sub": "a-${X}"}}) == ["a-${X}"]
    assert resource_strings({"Resource": ["a", {"Fn::Sub": "b"}]}) == ["a", "b"]
    assert resource_strings({}) == []

    for unresolved in (
        {"Fn::GetAtt": ["LogGroup", "Arn"]},
        {"!GetAtt": "LogGroup.Arn"},
        {"Ref": "X"},
        {"Fn::ImportValue": "X"},
        {"Fn::If": ["C", "a", "b"]},
    ):
        assert resource_strings({"Resource": unresolved}) == [UNRESOLVED]


def test_as_list():
    assert as_list("a") == ["a"]
    assert as_list(["a", "b"]) == ["a", "b"]
    assert as_list(None) == []


def test_iter_statements_handles_dict_list_and_if_branches():
    plain = {"Effect": "Allow", "Action": "logs:*", "Resource": "*"}
    assert list(iter_statements({"Statement": plain})) == [plain]

    other = {"Effect": "Allow", "Action": "s3:GetObject", "Resource": "*"}
    document = {
        "Statement": [
            plain,
            {"Fn::If": ["C", other, {"Ref": "AWS::NoValue"}]},
            {"!If": ["C", {"Ref": "AWS::NoValue"}, other]},
            {"!If": ["C", plain, other]},
        ]
    }
    assert list(iter_statements(document)) == [plain, other, other, plain, other]


def test_iter_identity_policy_documents_skips_trust_and_resource_policies():
    policy_doc = {"Statement": [{"Effect": "Allow", "Action": "logs:*", "Resource": "*"}]}
    data = {
        "Resources": {
            "Role": {
                "Type": "AWS::IAM::Role",
                "Properties": {
                    "AssumeRolePolicyDocument": {"Statement": []},
                    "Policies": [{"PolicyName": "p", "PolicyDocument": policy_doc}],
                },
            },
            "Managed": {"Type": "AWS::IAM::ManagedPolicy", "Properties": {"PolicyDocument": policy_doc}},
            "Inline": {"Type": "AWS::IAM::Policy", "Properties": {"PolicyDocument": policy_doc}},
            "Bucket": {"Type": "AWS::S3::BucketPolicy", "Properties": {"PolicyDocument": policy_doc}},
            "Include": {"Fn::Transform": {"Name": "AWS::Include"}},
        }
    }
    docs = list(iter_identity_policy_documents(TEMPLATES_DIR / "x.yml", data))
    assert [label for label, _ in docs] == [
        "x.yml:Role.Policies[0]",
        "x.yml:Managed.PolicyDocument",
        "x.yml:Inline.PolicyDocument",
    ]
    assert all(doc is policy_doc for _, doc in docs)


def test_iter_identity_policy_documents_reads_module_file():
    path = TEMPLATES_DIR / "modules" / "pipeline" / "codebuild-service-role.yml"
    docs = list(iter_identity_policy_documents(path, load_template(path)))
    assert len(docs) == 1
    label, document = docs[0]
    assert label.startswith("modules/pipeline/codebuild-service-role.yml")
    sids = [s.get("Sid") for s in iter_statements(document)]
    assert "AllowCodeBuildToManageItsLogs" in sids


def test_all_template_files_load_and_iterate():
    """Every file under templates/v2 loads and its policy documents iterate cleanly."""
    for path in iter_yaml_files():
        data = load_template(path)
        for _label, document in iter_identity_policy_documents(path, data):
            for statement in iter_statements(document):
                resource_strings(statement)


# ---------------------------------------------------------------------------
# Negative and positive in-memory cases for Rules A and B (task 1.4, R6.6).
# Each case builds a small policy document and calls check_rule_a / check_rule_b
# directly, so the results do not depend on the templates in the repository.
# ---------------------------------------------------------------------------

_ARN_PREFIX = "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:"
_REALISTIC_GROUP = "/aws/codebuild/${Prefix}-${ProjectId}-${StageId}-Build"


def _allow(action, resource, sid="S"):
    """Build an Allow statement; ``resource`` may be a string, dict, or list."""
    return {"Sid": sid, "Effect": "Allow", "Action": action, "Resource": resource}


def _document(*statements):
    return {"Version": "2012-10-17", "Statement": list(statements)}


def test_rule_a_rejects_old_pattern():
    # logs:* on a log stream ARN (:*) alone: the old CodeBuild-type pattern.
    star_alone = _document(_allow(["logs:*"], "arn:aws:logs:us-east-1:123456789012:log-group:/x:*"))
    findings = check_rule_a(star_alone, "star")
    assert len(findings) == 1
    assert "logs:*" in findings[0]
    assert "log-group:/x:*" in findings[0]

    # A non-stream action on a named log stream ARN alone.
    named_alone = _document(
        _allow("logs:CreateLogGroup", "arn:aws:logs:us-east-1:123456789012:log-group:/x:log-stream:s")
    )
    findings = check_rule_a(named_alone, "named")
    assert len(findings) == 1
    assert "logs:CreateLogGroup" in findings[0]

    # Realistic Fn::Sub form, as used by the pipeline modules.
    realistic = _document(
        _allow(["logs:*"], {"Fn::Sub": f"{_ARN_PREFIX}{_REALISTIC_GROUP}:*"}, sid="AllowCodeBuildToManageItsLogs")
    )
    findings = check_rule_a(realistic, "realistic")
    assert len(findings) == 1
    assert "AllowCodeBuildToManageItsLogs" in findings[0]

    # A group statement that grants a different action does not cover logs:*.
    wrong_action = _document(
        _allow("logs:*", "arn:aws:logs:us-east-1:123456789012:log-group:/x:*", sid="Stream"),
        _allow("logs:DescribeLogGroups", "arn:aws:logs:us-east-1:123456789012:log-group:/x", sid="Group"),
    )
    assert len(check_rule_a(wrong_action, "wrong-action")) == 1

    # A group statement for a different log group does not cover /x.
    wrong_group = _document(
        _allow("logs:*", "arn:aws:logs:us-east-1:123456789012:log-group:/x:*", sid="Stream"),
        _allow("logs:*", "arn:aws:logs:us-east-1:123456789012:log-group:/y", sid="Group"),
    )
    assert len(check_rule_a(wrong_group, "wrong-group")) == 1

    # Fail closed: NotAction and unresolvable resources are reported.
    not_action = _document(
        {"Sid": "NA", "Effect": "Allow", "NotAction": "s3:*", "Resource": f"{_ARN_PREFIX}/x:*"}
    )
    assert len(check_rule_a(not_action, "not-action")) == 1
    unresolved = _document(_allow("logs:*", {"Fn::GetAtt": ["LogGroup", "Arn"]}))
    findings = check_rule_a(unresolved, "unresolved")
    assert len(findings) == 1
    assert "UNRESOLVED" in findings[0]


def test_rule_a_accepts_fixed_pattern():
    stream_star = "arn:aws:logs:us-east-1:123456789012:log-group:/x:*"
    group = "arn:aws:logs:us-east-1:123456789012:log-group:/x"

    # Adding logs:* on the plain log group ARN fixes the old pattern.
    fixed = _document(_allow(["logs:*"], stream_star, sid="Stream"), _allow(["logs:*"], group, sid="Group"))
    assert check_rule_a(fixed, "fixed") == []

    # The group statement may grant the single action and still cover it.
    create_fixed = _document(
        _allow("logs:CreateLogGroup", "arn:aws:logs:us-east-1:123456789012:log-group:/x:log-stream:s", sid="Stream"),
        _allow(["logs:CreateLogGroup"], group, sid="Group"),
    )
    assert check_rule_a(create_fixed, "create-fixed") == []

    # Realistic Fn::Sub form, as the fixed CodeBuild-type modules will have it.
    realistic = _document(
        _allow(["logs:*"], {"Fn::Sub": f"{_ARN_PREFIX}{_REALISTIC_GROUP}:*"}, sid="AllowCodeBuildToManageItsLogs"),
        _allow(["logs:*"], {"Fn::Sub": f"{_ARN_PREFIX}{_REALISTIC_GROUP}"}, sid="AllowCodeBuildToManageItsLogGroup"),
    )
    assert check_rule_a(realistic, "realistic-fixed") == []

    # The four stream actions are valid on a log stream ARN alone.
    stream_only = _document(
        _allow(
            ["logs:CreateLogStream", "logs:PutLogEvents", "logs:GetLogEvents", "logs:DeleteLogStream"],
            stream_star,
        )
    )
    assert check_rule_a(stream_only, "stream-only") == []
    assert check_rule_a(_document(_allow("logs:PutLogEvents", stream_star)), "put-only") == []

    # A wildcard log group name matches both ARN forms, so it is out of scope.
    wildcard = _document(_allow("logs:*", "arn:aws:logs:us-east-1:123456789012:log-group:/x-*"))
    assert check_rule_a(wildcard, "wildcard-name") == []
    lambda_style = _document(
        _allow(["logs:*"], {"Fn::Sub": f"{_ARN_PREFIX}/aws/lambda/${{Prefix}}-*"}),
    )
    assert check_rule_a(lambda_style, "lambda-wildcard") == []

    # Non-logs statements and Deny statements are ignored.
    other = _document(
        _allow("s3:GetObject", "arn:aws:s3:::bucket/*"),
        {"Effect": "Deny", "Action": "logs:*", "Resource": stream_star},
    )
    assert check_rule_a(other, "other") == []


def test_rule_b_rejects_old_pattern():
    # logs:DescribeLogGroups on a log group ARN alone.
    group_star = _document(
        _allow("logs:DescribeLogGroups", "arn:aws:logs:us-east-1:123456789012:log-group:*", sid="Describe")
    )
    findings = check_rule_b(group_star, "group-star")
    assert len(findings) == 1
    assert "Describe" in findings[0]
    assert "logs:DescribeLogGroups" in findings[0]

    # Realistic Fn::Sub form with other actions in the same statement.
    realistic = _document(
        _allow(
            ["logs:DescribeLogGroups", "logs:ListTagsForResource"],
            {"Fn::Sub": f"{_ARN_PREFIX}*"},
            sid="LogGroupsLimitedCRUDThisDeploymentOnly",
        )
    )
    assert len(check_rule_b(realistic, "realistic")) == 1

    # A "*" statement that does not name the action does not satisfy the rule.
    other_star = _document(
        _allow("logs:DescribeLogGroups", "arn:aws:logs:us-east-1:123456789012:log-group:*", sid="Describe"),
        _allow("logs:DescribeLogStreams", "*", sid="StreamsAll"),
    )
    assert len(check_rule_b(other_star, "other-star")) == 1

    # Matching is case-insensitive on the action name.
    lowered = _document(_allow("logs:describeloggroups", "arn:aws:logs:us-east-1:123456789012:log-group:/x"))
    assert len(check_rule_b(lowered, "lowered")) == 1


def test_rule_b_accepts_fixed_pattern():
    scoped = "arn:aws:logs:us-east-1:123456789012:log-group:*"

    # Adding a statement that grants the action on "*" fixes the old pattern.
    fixed = _document(
        _allow("logs:DescribeLogGroups", scoped, sid="Describe"),
        _allow("logs:DescribeLogGroups", "*", sid="LogGroupsDescribeAll"),
    )
    assert check_rule_b(fixed, "fixed") == []

    # Resource as a one-item list is equal to "*".
    list_star = _document(_allow(["logs:DescribeLogGroups"], ["*"], sid="LogGroupsDescribeAll"))
    assert check_rule_b(list_star, "list-star") == []

    # Realistic shape: the existing ARN statement plus the new "*" statement.
    realistic = _document(
        _allow(
            ["logs:DescribeLogGroups", "logs:ListTagsForResource"],
            {"Fn::Sub": f"{_ARN_PREFIX}*"},
            sid="LogGroupsLimitedCRUDThisDeploymentOnly",
        ),
        _allow(["logs:DescribeLogGroups"], "*", sid="LogGroupsDescribeAll"),
    )
    assert check_rule_b(realistic, "realistic-fixed") == []

    # D3: logs:* on a scoped group alone does not name the literal action.
    wildcard_action = _document(
        _allow(["logs:*"], {"Fn::Sub": f"{_ARN_PREFIX}{_REALISTIC_GROUP}"}, sid="AllowCodeBuildToManageItsLogGroup")
    )
    assert check_rule_b(wildcard_action, "logs-star") == []

    # A document that never names the action is out of scope, as is a Deny.
    assert check_rule_b(_document(_allow("s3:GetObject", "*")), "no-logs") == []
    deny = _document({"Effect": "Deny", "Action": "logs:DescribeLogGroups", "Resource": scoped})
    assert check_rule_b(deny, "deny") == []


# ---------------------------------------------------------------------------
# Existing statements stay unchanged (task 1.5, R2.5, R3.1, R3.3, R6.5).
#
# The snapshot constants below were copied from the modules at commit 4a4edb4
# (before this spec changed any module), as returned by ``load_template``. The
# new statements this spec adds (``Allow*ToManageItsLogGroup`` and
# ``LogGroupsDescribeAll``) have different Sids, so they never collide with the
# snapshots. If one of these tests fails, an existing statement was edited:
# restore it, unless the change is intended and the snapshot is updated with it.
# ---------------------------------------------------------------------------

_CODEBUILD_TYPE_LOG_STREAM_ARN = "arn:aws:logs:${{AWS::Region}}:${{AWS::AccountId}}:log-group:/aws/codebuild/${{Prefix}}-${{ProjectId}}-${{StageId}}-{suffix}:*"

SNAPSHOT_CODEBUILD_LOGS = {
    "Sid": "AllowCodeBuildToManageItsLogs",
    "Effect": "Allow",
    "Action": ["logs:*"],
    "Resource": {"Fn::Sub": _CODEBUILD_TYPE_LOG_STREAM_ARN.format(suffix="Build")},
}

SNAPSHOT_POSTDEPLOY_LOGS = {
    "Sid": "AllowPostDeployToManageItsLogs",
    "Effect": "Allow",
    "Action": ["logs:*"],
    "Resource": {"Fn::Sub": _CODEBUILD_TYPE_LOG_STREAM_ARN.format(suffix="PostDeploy")},
}

SNAPSHOT_PROMOTE_LOGS = {
    "Sid": "AllowPromoteToManageItsLogs",
    "Effect": "Allow",
    "Action": ["logs:*"],
    "Resource": {"Fn::Sub": _CODEBUILD_TYPE_LOG_STREAM_ARN.format(suffix="Promote")},
}

SNAPSHOT_MANAGE_LOGS_BY_RESOURCE_PREFIX = {
    "Sid": "ManageLogsByResourcePrefix",
    "Effect": "Allow",
    "Action": ["logs:*"],
    "Resource": {"Fn::Sub": "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/codebuild/${Prefix}-*"},
}

# Identical in storage-mgmt-role.yml and cloudformation-svc-role.yml.
SNAPSHOT_LOG_GROUPS_LIST_ALL = {
    "Sid": "LogGroupsListAll",
    "Action": ["logs:DescribeLogGroups", "logs:ListTagsLogGroup", "logs:ListTagsForResource"],
    "Effect": "Allow",
    "Resource": [{"Fn::Sub": "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:*"}],
}

SNAPSHOT_STORAGE_LOG_GROUPS_LIMITED_CRUD = {
    "Sid": "LogGroupsLimitedCRUDThisDeploymentOnly",
    "Action": [
        "logs:DeleteLogGroup",
        "logs:DeleteRetentionPolicy",
        "logs:PutRetentionPolicy",
        "logs:CreateLogGroup",
        "logs:TagLogGroup",
        "logs:UntagLogGroup",
        "logs:TagResource",
        "logs:UntagResource",
        "logs:ListTagsForResource",
        "logs:DescribeLogGroups",
    ],
    "Effect": "Allow",
    "Resource": [{"Fn::Sub": "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/lambda/${Prefix}-*"}],
}

SNAPSHOT_CFN_SVC_LOG_GROUPS_LIMITED_CRUD = {
    "Sid": "LogGroupsLimitedCRUDThisDeploymentOnly",
    "Action": [
        "logs:DeleteLogGroup",
        "logs:DeleteRetentionPolicy",
        "logs:PutRetentionPolicy",
        "logs:CreateLogGroup",
        "logs:TagLogGroup",
        "logs:UntagLogGroup",
        "logs:TagResource",
        "logs:UntagResource",
        "logs:ListTagsForResource",
        "logs:DescribeLogGroups",
        "logs:DescribeMetricFilters",
        "logs:PutMetricFilter",
        "logs:DeleteMetricFilter",
    ],
    "Effect": "Allow",
    "Resource": [
        {"Fn::Sub": "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/lambda/${Prefix}-${ProjectId}-${StageId}-*"},
        {"Fn::Sub": "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/apigateway/${Prefix}-${ProjectId}-${StageId}-*"},
        {"Fn::Sub": "arn:aws:logs:${AWS::Region}:${AWS::AccountId}:log-group:API-Gateway-Execution-Logs_*"},
    ],
}

# (module path relative to templates/v2, snapshot) for every statement in R3.1.
EXISTING_STATEMENT_SNAPSHOTS = [
    ("modules/pipeline/codebuild-service-role.yml", SNAPSHOT_CODEBUILD_LOGS),
    ("modules/pipeline/postdeploy-service-role.yml", SNAPSHOT_POSTDEPLOY_LOGS),
    ("modules/pipeline/promote-service-role.yml", SNAPSHOT_PROMOTE_LOGS),
    ("modules/management-roles/pipeline-mgmt-role.yml", SNAPSHOT_MANAGE_LOGS_BY_RESOURCE_PREFIX),
    ("modules/management-roles/storage-mgmt-role.yml", SNAPSHOT_LOG_GROUPS_LIST_ALL),
    ("modules/pipeline/cloudformation-svc-role.yml", SNAPSHOT_LOG_GROUPS_LIST_ALL),
    ("modules/management-roles/storage-mgmt-role.yml", SNAPSHOT_STORAGE_LOG_GROUPS_LIMITED_CRUD),
    ("modules/pipeline/cloudformation-svc-role.yml", SNAPSHOT_CFN_SVC_LOG_GROUPS_LIMITED_CRUD),
]

# The current actions of ManageEventRulesByResourcePrefix in pipeline-mgmt-role.yml (R2.5).
SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS = [
    "events:PutTargets",
    "events:RemoveTargets",
    "events:PutRule",
    "events:DeleteRule",
    "events:DescribeRule",
    "events:TagResource",
    "events:UntagResource",
]

# The Sids of statements with a logs: action in the modules this spec must not
# touch (R3.3), per PLAN.md Section 3. apigw-cloudwatch-role.yml also appears in
# the PLAN.md inventory, but it grants through an AWS managed policy and has no
# statement of its own (checked below).
UNCHANGED_MODULE_LOGS_SIDS = {
    "modules/account-wide/bedrock-cloudwatch-role.yml": ["PutBedrockModelInvocationLogs"],
    "modules/pipeline-policies/codebuild-crud.yml": ["LogGroupCRUDForCodeBuild"],
}
UNCHANGED_MODULE_DIRS = ("modules/account-wide", "modules/pipeline-policies")


def _module_statements(relative_path):
    """Return every statement (all identity policy documents) of one module file."""
    path = TEMPLATES_DIR / relative_path
    data = load_template(path)
    return [
        statement
        for _label, document in iter_identity_policy_documents(path, data)
        for statement in iter_statements(document)
    ]


@pytest.mark.parametrize(
    "relative_path, snapshot",
    EXISTING_STATEMENT_SNAPSHOTS,
    ids=lambda v: v if isinstance(v, str) else v["Sid"],
)
def test_existing_statements_unchanged(relative_path, snapshot):
    """Each pre-existing logs statement still equals its snapshot, exactly once (R3.1, R6.5)."""
    matches = [s for s in _module_statements(relative_path) if s.get("Sid") == snapshot["Sid"]]
    assert len(matches) == 1, (
        f"{relative_path}: expected exactly one statement with Sid {snapshot['Sid']}, found {len(matches)}"
    )
    assert matches[0] == snapshot, (
        f"{relative_path}: statement {snapshot['Sid']} changed. "
        f"Sid, Effect, Action, Resource, and Condition of existing statements must stay unchanged (R3.1)."
    )


def test_pipeline_mgmt_role_no_new_events_actions():
    """pipeline-mgmt-role.yml gains no events: action in this spec (R2.5)."""
    statements = _module_statements("modules/management-roles/pipeline-mgmt-role.yml")

    rules = [s for s in statements if s.get("Sid") == "ManageEventRulesByResourcePrefix"]
    assert len(rules) == 1
    assert rules[0]["Action"] == SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS

    events_actions = {
        a
        for s in statements
        for a in _actions(s)
        if a.lower().startswith("events:") or a == "*"
    }
    assert events_actions == set(SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS), (
        f"events: actions in pipeline-mgmt-role.yml changed: "
        f"{sorted(events_actions ^ set(SNAPSHOT_PIPELINE_MGMT_EVENTS_ACTIONS))}"
    )


def _logs_sids_by_module(directory):
    """Map module path to the Sids of statements that have a logs: action."""
    result = {}
    for path in sorted((TEMPLATES_DIR / directory).glob("*.yml")):
        relative = path.relative_to(TEMPLATES_DIR).as_posix()
        sids = [
            s.get("Sid", "<no Sid>")
            for s in _module_statements(relative)
            if any(a.lower().startswith("logs:") for a in _actions(s))
        ]
        if sids:
            result[relative] = sids
    return result


def _has_logs_text(path):
    """True when a non-comment line of the file mentions a logs: action."""
    return any(
        "logs:" in line
        for line in path.read_text(encoding="utf-8").splitlines()
        if not line.lstrip().startswith("#")
    )


def test_unchanged_modules_have_no_new_logs_statements():
    """The account-wide and pipeline-policies modules keep the PLAN.md Section 3 logs inventory (R3.3)."""
    actual = {}
    for directory in UNCHANGED_MODULE_DIRS:
        actual.update(_logs_sids_by_module(directory))
    assert actual == UNCHANGED_MODULE_LOGS_SIDS

    # No logs: text outside the statements the helpers parsed (for example in a form
    # iter_statements does not see).
    with_logs_text = {
        path.relative_to(TEMPLATES_DIR).as_posix()
        for directory in UNCHANGED_MODULE_DIRS
        for path in (TEMPLATES_DIR / directory).glob("*.yml")
        if _has_logs_text(path)
    }
    assert with_logs_text == set(UNCHANGED_MODULE_LOGS_SIDS)

    # apigw-cloudwatch-role.yml (PLAN.md inventory) grants through an AWS managed policy only.
    apigw = TEMPLATES_DIR / "modules" / "account-wide" / "apigw-cloudwatch-role.yml"
    properties = load_template(apigw)["Properties"]
    assert properties["ManagedPolicyArns"] == [
        "arn:aws:iam::aws:policy/service-role/AmazonAPIGatewayPushToCloudWatchLogs"
    ]
    assert "Policies" not in properties


# ---------------------------------------------------------------------------
# Log group statement of the CodeBuild-type roles (task 2.4, R1.1 to R1.6, R6.4).
# ---------------------------------------------------------------------------

_LOG_GROUP_ARN_TEMPLATE = (
    "arn:aws:logs:${{AWS::Region}}:${{AWS::AccountId}}:log-group:"
    "/aws/codebuild/${{Prefix}}-${{ProjectId}}-${{StageId}}-{suffix}"
)

# (service role module, existing stream-ARN Sid, new log group Sid, log group module, name suffix)
CODEBUILD_TYPE_LOG_GROUP_CASES = [
    pytest.param(
        "modules/pipeline/codebuild-service-role.yml",
        "AllowCodeBuildToManageItsLogs",
        "AllowCodeBuildToManageItsLogGroup",
        "modules/pipeline/codebuild-log-group.yml",
        "Build",
        id="codebuild",
    ),
    pytest.param(
        "modules/pipeline/postdeploy-service-role.yml",
        "AllowPostDeployToManageItsLogs",
        "AllowPostDeployToManageItsLogGroup",
        "modules/pipeline/postdeploy-log-group.yml",
        "PostDeploy",
        id="postdeploy",
    ),
    pytest.param(
        "modules/pipeline/promote-service-role.yml",
        "AllowPromoteToManageItsLogs",
        "AllowPromoteToManageItsLogGroup",
        "modules/pipeline/promote-log-group.yml",
        "Promote",
        id="promote",
    ),
]

# Phrases R1.6 requires in the comment: both ARN forms are needed, log group actions
# require the log group ARN from April 26, 2027, and the log stream statement remains
# for the stream actions. Compared after collapsing whitespace.
LOG_GROUP_COMMENT_PHRASES = [
    "two ARN forms",
    "Log Stream ARN",
    "log stream actions",
    "plain Log Group ARN",
    "From April 26, 2027",
    "Keep both statements",
]


def _comment_block_above(relative_path, sid):
    """Return the comment text directly above the ``- Sid: <sid>`` line of a module file.

    Reads the raw file text (comments are not visible after YAML parsing). Collects the
    contiguous ``#`` lines that end on the line immediately above the Sid line, joined
    with single spaces. Returns an empty string when the line above is not a comment.
    """
    lines = (TEMPLATES_DIR / relative_path).read_text(encoding="utf-8").splitlines()
    sid_lines = [i for i, line in enumerate(lines) if re.match(rf'^\s*-\s*Sid:\s*"?{re.escape(sid)}"?\s*$', line)]
    assert len(sid_lines) == 1, f"{relative_path}: expected one Sid line for {sid}, found {len(sid_lines)}"

    comment = []
    i = sid_lines[0] - 1
    while i >= 0 and lines[i].lstrip().startswith("#"):
        comment.append(lines[i].lstrip()[1:].strip())
        i -= 1
    return " ".join(" ".join(reversed(comment)).split())


@pytest.mark.parametrize(
    "role_path, stream_sid, group_sid, log_group_path, suffix",
    CODEBUILD_TYPE_LOG_GROUP_CASES,
)
def test_codebuild_type_log_group_statement(role_path, stream_sid, group_sid, log_group_path, suffix):
    """Each CodeBuild-type role has the exact log group statement, placed after its stream statement."""
    statements = _module_statements(role_path)

    # R1.1 to R1.3: exactly one statement with the Sid, with the exact content.
    matches = [s for s in statements if s.get("Sid") == group_sid]
    assert len(matches) == 1, f"{role_path}: expected exactly one {group_sid}, found {len(matches)}"
    statement = matches[0]
    expected_resource = _LOG_GROUP_ARN_TEMPLATE.format(suffix=suffix)
    assert statement == {
        "Sid": group_sid,
        "Effect": "Allow",
        "Action": ["logs:*"],
        "Resource": {"Fn::Sub": expected_resource},
    }, f"{role_path}: {group_sid} does not match the required statement"
    assert statement["Effect"] == "Allow"
    assert statement["Action"] == ["logs:*"]

    # R1.4: directly after the existing Allow*ToManageItsLogs statement.
    sids = [s.get("Sid") for s in statements]
    assert sids.count(stream_sid) == 1
    assert sids.index(group_sid) == sids.index(stream_sid) + 1, (
        f"{role_path}: {group_sid} must directly follow {stream_sid}; Sid order is {sids}"
    )

    # R1.5: a single log group ARN, no wildcard, no trailing :*.
    resource = statement["Resource"]["Fn::Sub"]
    assert "*" not in resource, f"{role_path}: log group ARN must not contain a wildcard"
    assert not resource.endswith(":*")
    assert not STREAM_STAR.match(normalize(resource)) and not STREAM_NAMED.match(normalize(resource))

    # R1.5: the log group name equals the LogGroupName of the matching log group module.
    log_group_name = load_template(TEMPLATES_DIR / log_group_path)["Properties"]["LogGroupName"]["Fn::Sub"]
    arn_log_group_name = resource.split(":log-group:", 1)[1]
    assert arn_log_group_name == log_group_name, (
        f"{role_path}: log group name {arn_log_group_name} != LogGroupName {log_group_name} in {log_group_path}"
    )

    # R1.6: the comment sits directly above the Sid in the raw file and explains why.
    comment = _comment_block_above(role_path, group_sid)
    assert comment, f"{role_path}: no comment directly above Sid {group_sid}"
    for phrase in LOG_GROUP_COMMENT_PHRASES:
        assert phrase in comment, f"{role_path}: comment above {group_sid} is missing '{phrase}'"


# ---------------------------------------------------------------------------
# DescribeLogGroups statement of the Describe roles (task 3.4, R2.1 to R2.4, R6.4).
# ---------------------------------------------------------------------------

DESCRIBE_ALL_SID = "LogGroupsDescribeAll"

# (module, Sid of the statement that must directly precede LogGroupsDescribeAll)
DESCRIBE_ALL_CASES = [
    pytest.param(
        "modules/management-roles/storage-mgmt-role.yml",
        "LogGroupsListAll",
        id="storage-mgmt-role",
    ),
    pytest.param(
        "modules/management-roles/pipeline-mgmt-role.yml",
        "ManageLogsByResourcePrefix",
        id="pipeline-mgmt-role",
    ),
    pytest.param(
        "modules/pipeline/cloudformation-svc-role.yml",
        "LogGroupsListAll",
        id="cloudformation-svc-role",
    ),
]

# Phrases R2.4 requires in the comment: the action has no resource type in the Service
# Authorization Reference, so "*" is required, and the action is list-only. Compared
# after collapsing whitespace.
DESCRIBE_ALL_COMMENT_PHRASES = [
    "logs:DescribeLogGroups has no resource type in the Service Authorization Reference",
    'must be granted on "*"',
    "list-only action",
]


@pytest.mark.parametrize("module_path, preceding_sid", DESCRIBE_ALL_CASES)
def test_describe_all_statement(module_path, preceding_sid):
    """Each Describe role has the exact LogGroupsDescribeAll statement, placed and commented as required."""
    statements = _module_statements(module_path)

    # R2.1: exactly one statement with the Sid, with the exact content.
    matches = [s for s in statements if s.get("Sid") == DESCRIBE_ALL_SID]
    assert len(matches) == 1, f"{module_path}: expected exactly one {DESCRIBE_ALL_SID}, found {len(matches)}"
    statement = matches[0]
    assert statement["Effect"] == "Allow"
    assert statement["Action"] == ["logs:DescribeLogGroups"]
    assert statement["Resource"] == "*"
    assert statement == {
        "Sid": DESCRIBE_ALL_SID,
        "Action": ["logs:DescribeLogGroups"],
        "Effect": "Allow",
        "Resource": "*",
    }, f"{module_path}: {DESCRIBE_ALL_SID} has an unexpected key or value"

    # R2.2 and R2.3: directly after LogGroupsListAll or ManageLogsByResourcePrefix.
    sids = [s.get("Sid") for s in statements]
    assert sids.count(preceding_sid) == 1, f"{module_path}: expected exactly one {preceding_sid}"
    assert sids.index(DESCRIBE_ALL_SID) == sids.index(preceding_sid) + 1, (
        f"{module_path}: {DESCRIBE_ALL_SID} must directly follow {preceding_sid}; Sid order is {sids}"
    )

    # R2.4: the comment sits directly above the Sid in the raw file and explains why "*" is needed.
    comment = _comment_block_above(module_path, DESCRIBE_ALL_SID)
    assert comment, f"{module_path}: no comment directly above Sid {DESCRIBE_ALL_SID}"
    for phrase in DESCRIBE_ALL_COMMENT_PHRASES:
        assert phrase in comment, f"{module_path}: comment above {DESCRIBE_ALL_SID} is missing '{phrase}'"


# ---------------------------------------------------------------------------
# Inline policy size of the changed roles (task 4.1, R4.2, design "Size").
#
# The existing ``render`` in test_pipeline_cfn_svc_role_secrets_unit.py replaces
# only ``Fn::Sub`` and gives an unlisted variable such as ``PrefixUpper`` a
# length of 20. These modules also use ``Fn::If``, ``Fn::Join``, ``Fn::Select``,
# ``Fn::Split``, ``Fn::ImportValue``, and ``Ref``, so ``render_worst_case`` below
# extends the same approach: it reuses the worst-case lengths and the limit from
# that file, adds ``PrefixUpper`` (8), and keeps the larger branch of every
# ``Fn::If``. cloudformation-svc-role.yml is covered by that file's own test.
# ---------------------------------------------------------------------------

from tests.test_pipeline_cfn_svc_role_secrets_unit import (
    DEFAULT_VARIABLE_LENGTH,
    INLINE_POLICY_LIMIT,
    VARIABLE_LENGTHS,
)

WORST_CASE_LENGTHS = {**VARIABLE_LENGTHS, "PrefixUpper": 8}
# Fn::Select over Fn::Split of an S3 path parameter (BuildSpec); length is an assumption.
WORST_CASE_SPLIT_LENGTH = 100

_REMOVED = object()  # Ref AWS::NoValue


def _json_size(value):
    """Characters of the compact JSON of ``value`` with whitespace removed (how IAM counts)."""
    if value is _REMOVED:
        return 0
    return len(re.sub(r"\s+", "", json.dumps(value, separators=(",", ":"))))


def _render_sub_worst_case(value):
    if isinstance(value, str):
        template, variables = value, {}
    else:
        template = value[0]
        variables = {k: render_worst_case(v) for k, v in (value[1] if len(value) > 1 else {}).items()}

    def replace(match):
        name = match.group(1)
        if name in variables:
            return str(variables[name])
        return "x" * WORST_CASE_LENGTHS.get(name, DEFAULT_VARIABLE_LENGTH)

    return re.sub(r"\$\{([^}]+)\}", replace, template)


def render_worst_case(node):
    """Resolve intrinsic functions to their longest plausible rendered form.

    ``Fn::If`` keeps the larger branch, ``Ref AWS::NoValue`` removes its key or
    list item, and ``Fn::Select``/``Fn::Split`` become a fixed-length string.
    """
    if isinstance(node, dict):
        if len(node) == 1:
            key, value = next(iter(node.items()))
            if key == "Fn::Sub":
                return _render_sub_worst_case(value)
            if key == "Ref":
                if value == "AWS::NoValue":
                    return _REMOVED
                return "x" * WORST_CASE_LENGTHS.get(value, DEFAULT_VARIABLE_LENGTH)
            if key == "Fn::If":
                branches = [render_worst_case(b) for b in value[1:]]
                return max(branches, key=_json_size)
            if key == "Fn::Join":
                parts = [p for p in render_worst_case(value[1]) if p is not _REMOVED]
                return str(value[0]).join(str(p) for p in parts)
            if key == "Fn::ImportValue":
                return render_worst_case(value)
            if key in ("Fn::Select", "Fn::Split"):
                return "x" * WORST_CASE_SPLIT_LENGTH
        rendered = {k: render_worst_case(v) for k, v in node.items()}
        return {k: v for k, v in rendered.items() if v is not _REMOVED}
    if isinstance(node, list):
        rendered = [render_worst_case(item) for item in node]
        return [item for item in rendered if item is not _REMOVED]
    return node


INLINE_POLICY_SIZE_MODULES = [
    pytest.param("modules/pipeline/codebuild-service-role.yml", id="codebuild-service-role"),
    pytest.param("modules/pipeline/postdeploy-service-role.yml", id="postdeploy-service-role"),
    pytest.param("modules/pipeline/promote-service-role.yml", id="promote-service-role"),
    pytest.param("modules/management-roles/storage-mgmt-role.yml", id="storage-mgmt-role"),
    pytest.param("modules/management-roles/pipeline-mgmt-role.yml", id="pipeline-mgmt-role"),
]


@pytest.mark.parametrize("module_path", INLINE_POLICY_SIZE_MODULES)
def test_inline_policy_size(module_path):
    """The rendered inline policies of each changed role stay under the IAM limit (10,240)."""
    path = TEMPLATES_DIR / module_path
    policies = load_template(path)["Properties"]["Policies"]
    assert policies, f"{module_path}: role has no inline policies"

    sizes = {}
    for policy in policies:
        document = render_worst_case(policy["PolicyDocument"])
        assert "Fn::" not in json.dumps(document) and "${" not in json.dumps(document), (
            f"{module_path}: render_worst_case left an unresolved intrinsic function or placeholder"
        )
        sizes[str(render_worst_case(policy["PolicyName"]))] = _json_size(document)

    # The IAM limit applies to the total of a role's inline policies.
    total = sum(sizes.values())
    assert total < INLINE_POLICY_LIMIT, (
        f"{module_path}: inline policies render to {total} characters with worst-case values "
        f"(Prefix 8, ProjectId 26, StageId 8, PrefixUpper 8); per policy {sizes}; "
        f"the IAM inline policy limit is {INLINE_POLICY_LIMIT}"
    )


# ---------------------------------------------------------------------------
# Consuming template versions (task 5.3, R5.1).
#
# Each template that consumes a changed module takes a PATCH bump. Only the
# ``# Version: vX.Y.Z/`` prefix is checked so the date is not pinned.
# ---------------------------------------------------------------------------

CONSUMING_TEMPLATE_VERSIONS = [
    pytest.param("pipeline/template-pipeline.yml", "v2.0.25", id="template-pipeline"),
    pytest.param("pipeline/template-pipeline-github.yml", "v2.0.7", id="template-pipeline-github"),
    pytest.param("pipeline/template-pipeline-s3-source.yml", "v2.0.2", id="template-pipeline-s3-source"),
    pytest.param("pipeline/template-pipeline-build-only.yml", "v2.0.8", id="template-pipeline-build-only"),
    pytest.param("account/prefix-based-infrastructure.yml", "v2.0.3", id="prefix-based-infrastructure"),
    pytest.param("service-role/template-service-role-pipeline.yml", "v0.0.20", id="template-service-role-pipeline"),
    pytest.param("service-role/template-service-role-storage.yml", "v0.0.5", id="template-service-role-storage"),
]


@pytest.mark.parametrize("template_path,expected_version", CONSUMING_TEMPLATE_VERSIONS)
def test_consuming_template_versions(template_path, expected_version):
    """Each consuming template's ``# Version:`` header carries the expected version."""
    lines = (TEMPLATES_DIR / template_path).read_text(encoding="utf-8").splitlines()
    headers = [line for line in lines if line.startswith("# Version:")]
    assert len(headers) == 1, f"{template_path}: expected one '# Version:' header line, found {headers}"
    assert re.match(rf"^# Version: {re.escape(expected_version)}/", headers[0]), (
        f"{template_path}: expected a header starting '# Version: {expected_version}/', found '{headers[0]}'"
    )
