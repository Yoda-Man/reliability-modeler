"""
Every scenario in openspec/ has a test, and every test tag names a real scenario.

Tag a test with a comment above it:   # spec: <capability>/<scenario name>
"""
import re
from collections import defaultdict

from conftest import REPO_ROOT

SPECS = REPO_ROOT / "openspec" / "specs"
CHANGES = REPO_ROOT / "openspec" / "changes"
TESTS = [REPO_ROOT / "tests", REPO_ROOT / "mcp_server", REPO_ROOT / "web" / "ui" / "tests"]
TAG = re.compile(r"^\s*(?:#|//) spec: ([a-z-]+)/(.+?)\s*$", re.M)


def _scenarios():
    active = [p for p in CHANGES.glob("*/specs/*/spec.md") if p.parts[-4] != "archive"]
    return {(p.parent.name, name.strip()) for p in [*SPECS.glob("*/spec.md"), *active]
            for name in re.findall(r"^#### Scenario: (.+)$", p.read_text(encoding="utf-8"), re.M)}


def _tags():
    found = defaultdict(list)
    for root in TESTS:
        for path in [*root.glob("**/test_*.py"), *root.glob("*.test.ts*")]:
            if ".venv" not in path.parts and path.name != "test_spec_coverage.py":
                for tag in TAG.findall(path.read_text(encoding="utf-8")):
                    found[tag].append(path.name)
    return found


def test_every_scenario_has_a_test():
    missing = sorted(_scenarios() - set(_tags()))
    assert not missing, "Scenarios without a test:\n" + "\n".join(f"  {c}/{s}" for c, s in missing)


def test_every_tag_names_a_scenario():
    unknown = sorted(set(_tags()) - _scenarios())
    assert not unknown, "Tags without a scenario:\n" + "\n".join(f"  {c}/{s}" for c, s in unknown)
