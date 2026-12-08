"""
Unit tests that keep the YAML 1.2 ``\\/`` escape out of templates/v2.

YAML 1.2 defines ``\\/`` as an escape for ``/`` inside double-quoted scalars.
PyYAML, cfn-lint, and the SAM CLI accept it, but CloudFormation's own YAML
parser does not, and rejects the raw template with
``Template format error: YAML not well-formed``. Loading templates through
PyYAML (``load_template``) hides the difference, so these tests scan the raw
text of every ``templates/v2/**/*.yml`` file (including ``modules/``).

A line satisfies the bug condition when it contains a ``/`` preceded by an
odd-length run of backslashes. An even-length run (for example ``\\\\/``, an
escaped backslash followed by ``/``) is a valid YAML 1.1 escape and is allowed.

Spec: .kiro/specs/0-0-48-network-template-allowedpattern-yaml-escape/

Validates: Requirements 1.1, 1.2, 2.1, 2.2
"""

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
NETWORK_TEMPLATE = (
    TEMPLATES_DIR / "network" / "template-network-route53-cloudfront-s3-apigw.yml"
)

ORIGIN_PATH_PARAMETERS = ["StaticOriginPath", "ApiOriginPath"]
ACCEPTED_ORIGIN_PATHS = ["", "/", "/static", "/v1/content", "/app/public"]
REJECTED_ORIGIN_PATHS = ["/static/", "static", "/{StageId}"]

# A "/" preceded by an odd-length run of backslashes (a bare "\/" escape).
BUG_CONDITION_PATTERN = re.compile(r"(?<!\\)(?:\\\\)*\\/")


def is_bug_condition(line: str) -> bool:
    """Return True when the raw line contains a bare ``\\/`` escape."""
    return BUG_CONDITION_PATTERN.search(line) is not None


def find_bare_slash_escapes(templates_dir: Path = TEMPLATES_DIR) -> list:
    """Return ``path:line`` for every raw template line that matches the bug condition."""
    matches = []
    for path in sorted(templates_dir.rglob("*.yml")):
        text = path.read_text(encoding="utf-8")
        for line_number, line in enumerate(text.splitlines(), start=1):
            if is_bug_condition(line):
                relative = path.relative_to(REPO_ROOT).as_posix()
                matches.append(f"{relative}:{line_number}: {line.strip()}")
    return matches


class TestBugConditionDetector:
    """Self-check that the detector separates bare and escaped backslashes."""

    @pytest.mark.parametrize(
        "line, expected",
        [
            (r'AllowedPattern: "^\/$"', True),     # \/  -> bare escape
            (r'AllowedPattern: "^\\/$"', False),   # \\/ -> escaped backslash, then /
            (r'AllowedPattern: "^\\\/$"', True),   # \\\/ -> escaped backslash, then \/
            ('AllowedPattern: "^/$"', False),      # plain /
        ],
    )
    def test_is_bug_condition(self, line, expected):
        assert is_bug_condition(line) is expected, (
            f"is_bug_condition({line!r}) should be {expected}"
        )


class TestNoBareSlashEscapeInTemplates:
    """Property 1: no raw line of any templates/v2/**/*.yml file contains ``\\/``."""

    def test_templates_directory_has_yml_files(self):
        assert any(TEMPLATES_DIR.rglob("*.yml")), f"No .yml files found under {TEMPLATES_DIR}"

    def test_no_bare_slash_escape(self):
        matches = find_bare_slash_escapes()
        assert matches == [], (
            "Found the YAML 1.2 '\\/' escape, which CloudFormation's YAML parser "
            "rejects. Use a plain '/' (or '\\\\/' if a literal backslash is "
            "intended):\n  " + "\n  ".join(matches)
        )


@pytest.fixture(scope="module")
def network_parameters():
    """Decoded Parameters section of the network template (loaded once)."""
    return load_template(NETWORK_TEMPLATE)["Parameters"]


class TestOriginPathPatternPreservation:
    """
    Property 2: the decoded StaticOriginPath and ApiOriginPath patterns accept
    and reject the same origin paths before and after the fix.

    Validates: Requirements 3.1, 3.2, 3.3
    """

    @pytest.mark.parametrize("parameter", ORIGIN_PATH_PARAMETERS)
    @pytest.mark.parametrize("origin_path", ACCEPTED_ORIGIN_PATHS)
    def test_accepts_valid_origin_path(self, network_parameters, parameter, origin_path):
        pattern = network_parameters[parameter]["AllowedPattern"]
        assert re.fullmatch(pattern, origin_path) is not None, (
            f"{parameter} AllowedPattern {pattern!r} should accept {origin_path!r}"
        )

    @pytest.mark.parametrize("parameter", ORIGIN_PATH_PARAMETERS)
    @pytest.mark.parametrize("origin_path", REJECTED_ORIGIN_PATHS)
    def test_rejects_invalid_origin_path(self, network_parameters, parameter, origin_path):
        pattern = network_parameters[parameter]["AllowedPattern"]
        assert re.fullmatch(pattern, origin_path) is None, (
            f"{parameter} AllowedPattern {pattern!r} should reject {origin_path!r}"
        )
