"""The shipped configuration and the documents say what the code does."""
import json
import re

from conftest import REPO_ROOT
from modeler import __version__

DOCS = {n: (REPO_ROOT / n).read_text(encoding="utf-8") for n in (
    "README.md", "RUNBOOK.md", "SUPPORT.md", "USER_MANUAL.md", "CHANGELOG.md", "docs/dockerhub.md", "mcp_server/README.md")}
README = DOCS["README.md"]
COMPOSE = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
ENV_EXAMPLE = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
DOCKERFILES = [(REPO_ROOT / "web" / d / "Dockerfile").read_text(encoding="utf-8") for d in ("api", "ui")]


def _service(name):
    return re.search(rf"^  {name}:\n(.*?)(?=^  \w|^\w)", COMPOSE[COMPOSE.index("\nservices:"):], re.M | re.S)[1]


# spec: deployment/Published ports
def test_only_the_ui_is_published():
    assert "ports:" in _service("ui") and "ports:" not in _service("api")
    assert COMPOSE.count("ports:") == 1


# spec: deployment/Least privilege
def test_least_privilege():
    hardening = COMPOSE[COMPOSE.index("x-hardening:"):COMPOSE.index("\nservices:")]
    assert "no-new-privileges:true" in hardening and re.search(r"cap_drop:\n\s+- ALL", hardening)
    assert all("<<: *hardening" in _service(s) for s in ("api", "ui"))
    assert [re.findall(r"^USER (\S+)", d, re.M) for d in DOCKERFILES] == [["appuser"], ["nextjs"]]


# spec: deployment/Secrets are required
def test_secrets_are_required():
    for name, services in {"RELIABILITY_API_KEY": ("api", "ui"), "UI_PASSWORD": ("ui",)}.items():
        for service in services:
            assert f"${{{name}:?set {name} in .env}}" in _service(service)


# spec: deployment/Image labels
def test_images_identify_themselves():
    for dockerfile in DOCKERFILES:
        for label in ("title", "description", "licenses", "source", "documentation"):
            assert re.search(rf'org\.opencontainers\.image\.{label}="[^"]+"', dockerfile), label


# spec: deployment/Version in all places
def test_one_version_everywhere():
    package = json.loads((REPO_ROOT / "web/ui/package.json").read_text())["version"]
    lock = json.loads((REPO_ROOT / "web/ui/package-lock.json").read_text())
    stated = {"package.json": [package], "package-lock.json": [lock["version"], lock["packages"][""]["version"]],
              "changelog": re.findall(r"^## \[?v?(\d+\.\d+\.\d+)", DOCS["CHANGELOG.md"], re.M)[:1]}
    for name, text, pattern in (
            ("badge", README, r"badge/version-([\d.]+)-"), ("README tag", README, r"IMAGE_TAG=([\d.]+)`"),
            ("RUNBOOK", DOCS["RUNBOOK.md"], r'pin IMAGE_TAG=([\d.]+)|"version":"([\d.]+)"'),
            ("SUPPORT", DOCS["SUPPORT.md"], r'version \*\*([\d.]+)\*\*|"version": "([\d.]+)"'),
            ("USER_MANUAL", DOCS["USER_MANUAL.md"], r"^Version ([\d.]+)$"),
            ("Docker Hub", DOCS["docs/dockerhub.md"], r"such as `([\d.]+)`"),
            (".env.example", ENV_EXAMPLE, r"\(e\.g\. ([\d.]+)\)")):
        stated[name] = ["".join(m.groups(default="")) for m in re.finditer(pattern, text, re.M)]
    assert {k: v for k, v in stated.items() if not v or set(v) != {__version__}} == {}


# spec: documentation/Settings
def test_settings_are_documented_with_their_defaults():
    documented = {}
    section = README[README.index("## Configuration"):README.index("## API reference")]
    for names, defaults in re.findall(r"^\| (`[A-Z_`/ ]+`) \| ([^|]+) \|", section, re.M):
        values = re.findall(r"`([^`]*)`", defaults) or [""]
        for name, value in zip(re.findall(r"`([A-Z_]+)`", names), values):
            documented.setdefault(name, value)
    used = dict(re.findall(r"\$\{([A-Z_]+):-([^}]*)\}", COMPOSE)) | dict.fromkeys(re.findall(r"\$\{([A-Z_]+):\?", COMPOSE), "")
    assert {k: documented.get(k, "missing") for k in used} == used
    template = dict(re.findall(r"^(?:# )?([A-Z_]+)=(\S*)$", ENV_EXAMPLE, re.M))
    assert {k: template.get(k, "missing") for k in used} == used


# spec: documentation/Routes
def test_routes_are_documented(api_module):
    def shape(path):
        return re.sub(r"\{\w+\}", "{}", path.split("?")[0])
    table = README[README.index("## API reference"):README.index("### GraphQL")]
    listed = {(method, shape(path)) for method, cell in re.findall(r"^\| (GET|POST) \| ([^|]+) \|", table, re.M)
              for path in re.findall(r"`([^`]+)`", cell)}
    offered = {(m, shape(r.path)) for r in api_module.app.routes for m in r.methods - {"HEAD"}
               if r.path != "/docs/oauth2-redirect"}
    assert listed == offered


# spec: documentation/Agent tools
def test_agent_tools_are_documented():
    source = (REPO_ROOT / "mcp_server/server.py").read_text(encoding="utf-8")
    offered = set(re.findall(r"^@mcp\.tool\(\)\ndef (\w+)", source, re.M))
    page = (REPO_ROOT / "web/ui/src/components/AgentsView.tsx").read_text(encoding="utf-8")
    for text in (README[README.index("## AI agents (MCP)"):], DOCS["mcp_server/README.md"]):
        assert set(re.findall(r"^\| `(\w+)\(", text, re.M)) == offered
    assert set(re.findall(r"^\s+\['(\w+)',", page, re.M)) == offered
    assert len(offered) == 11 and "eleven tools" in README and "Eleven tools" in page


# spec: documentation/Commands
def test_documented_make_targets_exist():
    targets = set(re.findall(r"^([a-z][a-z-]*):", (REPO_ROOT / "Makefile").read_text(), re.M))
    named = {(doc, t) for doc, text in DOCS.items() if doc != "CHANGELOG.md"
             for t in re.findall(r"(?:^|`|&& )make ([a-z][a-z-]*)", text, re.M)}
    assert named and not {(d, t) for d, t in named if t not in targets}


def _anchors(text):
    return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.+?)\s*$", text, re.M)}


# spec: documentation/Links
def test_links_lead_somewhere():
    broken = []
    for doc, text in DOCS.items():
        base = (REPO_ROOT / doc).parent
        for link in re.findall(r"\]\(([^)\s]+)\)|(?:src|href)=\"([^\"]+)\"", text):
            link = link[0] or link[1]
            own = re.match(r"https://(?:raw\.githubusercontent\.com/Yoda-Man/reliability-modeler/main"
                           r"|github\.com/Yoda-Man/reliability-modeler/blob/main)/(.+)", link)
            if re.match(r"\w+:", link) and not own:
                continue
            path, _, anchor = (own[1] if own else link).partition("#")
            target = ((REPO_ROOT if own else base) / path) if path else REPO_ROOT / doc
            if not target.exists() or (anchor and anchor not in _anchors(target.read_text(encoding="utf-8"))):
                broken.append((doc, link))
    assert not broken


# spec: deployment/Interrupted release
def test_latest_moves_only_after_both_images_are_published():
    release = REPO_ROOT / ".github" / "workflows" / "release.yml"
    for source in ((REPO_ROOT / "Makefile").read_text(), release.read_text()):
        last_build = max(source.rfind("--push ./web/ui"), source.rfind("tags: ${{ steps.tags.outputs.ui }}"))
        moves = [m.start() for m in re.finditer(r"-t \S+:latest", source)]
        assert last_build > 0 and moves
        assert min(moves) > last_build
