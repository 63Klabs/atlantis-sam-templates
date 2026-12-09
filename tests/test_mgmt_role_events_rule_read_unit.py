"""
Unit tests for spec 0-0-48-pipeline-mgmt-role-missing-events.

Sections:
  1. Events statement in both management role modules (Req 1, 2, 4.2, 4.3)
  2. Comment above the Events statement (Req 1.3, 1.4, 4.4)
  3. Consuming template versions (Req 3.1, 4.5)

The pipeline and storage management role modules must grant
events:ListTargetsByRule and events:ListTagsForResource in the existing
ManageEventRulesByResourcePrefix statement, on rule/${Prefix}-* only, and no
other statement may grant events: actions.

Shared constants sit at the top of the file. Helpers are local to this file and
are not imported from other test modules (design D1).

The tests are fast example-based unit tests. No property-based tests are used.

Validates: Requirements 1.1-1.4, 2.2, 3.1, 4.1-4.5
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

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates" / "v2"

MODULES = [
    pytest.param("modules/management-roles/pipeline-mgmt-role.yml", id="pipeline-mgmt-role"),
    pytest.param("modules/management-roles/storage-mgmt-role.yml", id="storage-mgmt-role"),
]

EVENTS_SID = "ManageEventRulesByResourcePrefix"

EXPECTED_EVENTS_ACTIONS = [
    "events:PutTargets",
    "events:RemoveTargets",
    "events:PutRule",
    "events:DeleteRule",
    "events:DescribeRule",
    "events:TagResource",
    "events:UntagResource",
    "events:ListTargetsByRule",
    "events:ListTagsForResource",
]

EXPECTED_RULE_RESOURCE = [
    {"Fn::Sub": "arn:aws:events:${AWS::Region}:${AWS::AccountId}:rule/${Prefix}-*"}
]

REQUIRED_COMMENT_PHRASES = [
    "events:ListTargetsByRule",
    "events:ListTagsForResource",
    "Early Validation",
    "#13",
]
FORBIDDEN_COMMENT_WORDS = ["fail", "denied"]  # Requirement 1.4: describe uses, not failures

CONSUMING_TEMPLATE_VERSIONS = [
    pytest.param("account/prefix-based-infrastructure.yml", "v2.0.4", id="prefix-based-infrastructure"),
    pytest.param("service-role/template-service-role-pipeline.yml", "v0.0.21", id="template-service-role-pipeline"),
    pytest.param("service-role/template-service-role-storage.yml", "v0.0.6", id="template-service-role-storage"),
]

# ---------------------------------------------------------------------------
# Helpers (local to this file, design D1 and D2)
# ---------------------------------------------------------------------------

NO_VALUE = {"Ref": "AWS::NoValue"}


def _flatten(items):
    """Yield statements from a list, expanding Fn::If into both branch values.

    A list item that is a dict with the single key ``Fn::If`` yields its second
    and third elements (the true and false branches). A branch that is
    ``{"Ref": "AWS::NoValue"}`` is skipped. Branches are expanded recursively,
    so a nested Fn::If is handled the same way. Any other item is yielded as is.
    """
    for item in items:
        if isinstance(item, dict) and list(item.keys()) == ["Fn::If"]:
            _condition, when_true, when_false = item["Fn::If"]
            for branch in (when_true, when_false):
                if branch == NO_VALUE:
                    continue
                yield from _flatten([branch])
        else:
            yield item


def _statements(relative_path):
    """Return every policy statement of the module at ``relative_path``.

    ``relative_path`` is relative to ``templates/v2``. The statements of every
    entry in ``Properties.Policies`` are returned, with Fn::If items flattened.
    """
    template = load_template(TEMPLATES_DIR / relative_path)
    statements = []
    for policy in template["Properties"]["Policies"]:
        statements.extend(_flatten(policy["PolicyDocument"]["Statement"]))
    return statements


def _actions(statement):
    """Return the ``Action`` of a statement as a list (a string becomes one item)."""
    action = statement.get("Action", [])
    if isinstance(action, str):
        return [action]
    return list(action)


def _comment_above(relative_path, sid):
    """Return the comment block directly above the statement with ``sid``.

    Reads the raw file, finds the single ``- Sid: <sid>`` line (asserts there is
    exactly one), and collects the contiguous ``#`` lines that end on the line
    directly above it. The comment text is returned with the leading ``#``
    removed and the lines joined by single spaces. An empty string is returned
    when the line above the Sid is not a comment.
    """
    lines = (TEMPLATES_DIR / relative_path).read_text(encoding="utf-8").splitlines()
    sid_line = re.compile(r'^\s*-\s*Sid:\s*"?' + re.escape(sid) + r'"?\s*$')
    matches = [i for i, line in enumerate(lines) if sid_line.match(line)]
    assert len(matches) == 1, (
        f"{relative_path}: expected exactly one Sid line for {sid}, found {len(matches)}"
    )

    comment_lines = []
    index = matches[0] - 1
    while index >= 0 and lines[index].lstrip().startswith("#"):
        comment_lines.append(lines[index].lstrip().lstrip("#").strip())
        index -= 1
    comment_lines.reverse()
    return " ".join(comment_lines)


# ---------------------------------------------------------------------------
# 1. Events statement in both management role modules (Req 1, 2, 4.2, 4.3)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("module_path", MODULES)
def test_events_statement_exact(module_path):
    """Exactly one Events statement, with the nine actions in order, on the rule resource only.

    Validates: Requirements 1.1, 1.2, 4.2
    """
    matches = [s for s in _statements(module_path) if s.get("Sid") == EVENTS_SID]
    assert len(matches) == 1, (
        f"{module_path}: expected exactly one statement with Sid {EVENTS_SID}, found {len(matches)}"
    )
    statement = matches[0]

    assert statement.get("Effect") == "Allow", f"{module_path}: Effect must be Allow"
    assert statement.get("Action") == EXPECTED_EVENTS_ACTIONS, (
        f"{module_path}: Action must equal the nine expected actions in order, "
        f"got {statement.get('Action')}"
    )
    assert statement.get("Resource") == EXPECTED_RULE_RESOURCE, (
        f"{module_path}: Resource must be only the rule/${{Prefix}}-* ARN, "
        f"got {statement.get('Resource')}"
    )
    for forbidden_key in ("Condition", "NotAction", "NotResource"):
        assert forbidden_key not in statement, (
            f"{module_path}: the Events statement must not have {forbidden_key}"
        )


@pytest.mark.parametrize("module_path", MODULES)
def test_no_other_events_grant(module_path):
    """No statement other than the Events statement grants an events: action or *.

    Validates: Requirements 2.2, 4.3
    """
    for statement in _statements(module_path):
        if statement.get("Sid") == EVENTS_SID:
            continue
        for action in _actions(statement):
            assert not action.lower().startswith("events:"), (
                f"{module_path}: statement {statement.get('Sid')} grants {action}"
            )
            assert action != "*", (
                f"{module_path}: statement {statement.get('Sid')} grants the action *"
            )


# ---------------------------------------------------------------------------
# 2. Comment above the Events statement (Req 1.3, 1.4, 4.4)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("module_path", MODULES)
def test_events_statement_comment(module_path):
    """The comment directly above the Events statement names the actions and the use, and says nothing failed.

    Validates: Requirements 1.3, 1.4, 4.4
    """
    comment = _comment_above(module_path, EVENTS_SID)
    assert comment, (
        f"{module_path}: no comment directly above the {EVENTS_SID} statement"
    )
    for phrase in REQUIRED_COMMENT_PHRASES:
        assert phrase in comment, (
            f"{module_path}: comment above {EVENTS_SID} must contain '{phrase}', got: {comment}"
        )
    lowered = comment.lower()
    for word in FORBIDDEN_COMMENT_WORDS:
        assert word not in lowered, (
            f"{module_path}: comment above {EVENTS_SID} must not contain '{word}', got: {comment}"
        )


# ---------------------------------------------------------------------------
# 3. Consuming template versions (Req 3.1, 4.5)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("template_path,version", CONSUMING_TEMPLATE_VERSIONS)
def test_consuming_template_versions(template_path, version):
    """Each consuming template has exactly one '# Version:' line, at the expected version.

    The date after the version is not pinned.

    Validates: Requirements 3.1, 4.5
    """
    lines = (TEMPLATES_DIR / template_path).read_text(encoding="utf-8").splitlines()
    version_lines = [line for line in lines if line.startswith("# Version:")]
    assert len(version_lines) == 1, (
        f"{template_path}: expected exactly one '# Version:' line, found {len(version_lines)}"
    )
    assert re.match(r"^# Version: " + re.escape(version) + r"/", version_lines[0]), (
        f"{template_path}: expected '# Version: {version}/...', got '{version_lines[0]}'"
    )
