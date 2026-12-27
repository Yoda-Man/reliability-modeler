#!/usr/bin/env python3
"""Publish docs/dockerhub.md and the short descriptions to both Docker Hub repositories.

    make hub-docs        (or: python3 scripts/dockerhub_docs.py [--check])

Asks for a Docker Hub access token with Read, Write & Delete scope (hub.docker.com ->
Account settings -> Personal access tokens). The token is used once and never stored;
DOCKERHUB_TOKEN is read instead when set. --check validates the page without signing in.
"""
import getpass
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

HUB = "https://hub.docker.com/v2"
NAMESPACE = os.environ.get("DOCKERHUB_USERNAME", "trustaldo")
PAGE = Path(__file__).resolve().parent.parent / "docs" / "dockerhub.md"
SHORT = {  # Docker Hub allows 100 characters
    "reliability-modeler-ui": "Web dashboard for Reliability Modeler: Sentry errors to reliability forecasts and top bugs to fix.",
    "reliability-modeler-api": "Analysis engine and API for Reliability Modeler: reliability growth models from your Sentry errors.",
}


def call(method: str, url: str, body=None, token: str = "") -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, method=method, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def problems(page: str) -> list:
    """Everything that would make the published page look broken."""
    found = [f"{repo}: short description is {len(text)} characters (max 100)"
             for repo, text in SHORT.items() if len(text) > 100]
    if len(page.encode()) > 25000:
        found.append(f"{PAGE.name} is over Docker Hub's 25,000 byte limit")
    for url in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", page):
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30).close()
        except (urllib.error.URLError, ValueError) as e:
            found.append(f"image not public yet: {url} ({e})")
    return found


def main() -> int:
    page = PAGE.read_text(encoding="utf-8")
    found = problems(page)
    if found:
        print("Not published:\n  - " + "\n  - ".join(found), file=sys.stderr)
        return 1
    if "--check" in sys.argv:
        print("Page is ready to publish.")
        return 0
    secret = os.environ.get("DOCKERHUB_TOKEN") or getpass.getpass(f"Docker Hub access token for {NAMESPACE}: ")
    token = ""
    try:
        token = call("POST", f"{HUB}/auth/token", {"identifier": NAMESPACE, "secret": secret.strip()})["access_token"]
        for repo, short in SHORT.items():
            url = f"{HUB}/repositories/{NAMESPACE}/{repo}/"
            call("PATCH", url, {"description": short, "full_description": page}, token)
            live = call("GET", url)
            if live.get("description") != short or not live.get("full_description"):
                print(f"{repo}: Docker Hub accepted the update but does not show it yet", file=sys.stderr)
                return 1
            print(f"Updated https://hub.docker.com/r/{NAMESPACE}/{repo}")
    except urllib.error.HTTPError as e:
        hint = ""
        if e.code in (401, 403):
            hint = (" (signed in, but the token needs Read, Write & Delete scope)" if token else
                    f" (sign-in failed: the token is wrong, expired or not from the {NAMESPACE} account)")
        print(f"Docker Hub refused the request: HTTP {e.code}{hint}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
