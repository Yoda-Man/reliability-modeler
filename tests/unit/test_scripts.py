"""Backup and restore scripts, run against a stand-in for Docker that maps volumes to folders."""
import os
import shutil
import subprocess
import sys

import pytest

from conftest import REPO_ROOT

FAKE_DOCKER = f"""#!{sys.executable}
import os, subprocess, sys
root, args = os.environ["FAKE_ROOT"], sys.argv[1:]
vol = lambda name: name if name.startswith("/") else f"{{root}}/volumes/{{name}}"
if args[:2] == ["volume", "inspect"]:
    sys.exit(not os.path.isdir(vol(args[2])))
if args[:2] == ["volume", "create"]:
    os.makedirs(vol(args[2]), exist_ok=True)
elif args[0] == "ps":
    print(os.environ.get("FAKE_RUNNING", ""), end="")
elif args[0] == "run":
    script = args[-1]
    for i, a in enumerate(args):
        if a == "-v":
            host, target = args[i + 1].split(":")[:2]
            if target != "/backup":
                os.makedirs(f"{{root}}/data", exist_ok=True)
                link = root + target
                if os.path.islink(link): os.unlink(link)
                os.symlink(vol(host), link)
                script = script.replace(target + "/", link + "/").replace(target + " ", link + "/ ")
            else:
                script = script.replace("/backup/", host + "/")
    script = (script.replace("-C /data", f"-C {{root}}/data").replace("/stage", f"{{root}}/stage")
              .replace("/tmp/listing", f"{{root}}/listing").replace("tar czf", "tar chzf").replace("chown", ": chown"))
    sys.exit(subprocess.run(["sh", "-euc", script]).returncode)
"""


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    repo = tmp_path / "my-repo"
    shutil.copytree(REPO_ROOT / "scripts", repo / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    fake = tmp_path / "bin" / "docker"
    fake.parent.mkdir()
    fake.write_text(FAKE_DOCKER)
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_ROOT", str(tmp_path))
    monkeypatch.delenv("COMPOSE_PROJECT_NAME", raising=False)

    def volumes(project, text="v1"):
        for name in ("output", "config"):
            d = tmp_path / "volumes" / f"{project}_{name}_data"
            d.mkdir(parents=True, exist_ok=True)
            (d / "file").write_text(text)
        return tmp_path / "volumes" / f"{project}_output_data" / "file"

    def run(script, *args):
        shutil.rmtree(tmp_path / "stage", ignore_errors=True)
        return subprocess.run(["bash", str(repo / "scripts" / script), *args], capture_output=True, text=True, timeout=30)

    return repo, volumes, run


# spec: data-protection/Project name in the environment file
def test_backup_and_restore_use_the_project_in_env_file(deployment):
    repo, volumes, run = deployment
    (repo / ".env").write_text('UI_PASSWORD=x\nCOMPOSE_PROJECT_NAME="prod-rm"\n')
    data = volumes("prod-rm")
    result = run("backup.sh")
    assert result.returncode == 0, result.stderr
    archive = next((repo / "backups").glob("reliability-modeler-prod-rm-*.tar.gz"))
    assert archive.stat().st_mode & 0o777 == 0o600
    data.write_text("v2")
    result = run("restore.sh", str(archive), "-y")
    assert result.returncode == 0, result.stderr
    assert data.read_text() == "v1"


# spec: data-protection/Deployment not found
def test_backup_names_the_missing_volume(deployment):
    _, _, run = deployment
    result = run("backup.sh")
    assert result.returncode == 1 and "my-repo_output_data not found" in result.stderr


# spec: data-protection/System is running
def test_restore_refused_while_running(deployment, monkeypatch):
    repo, volumes, run = deployment
    data = volumes("my-repo")
    assert run("backup.sh").returncode == 0
    data.write_text("v2")
    monkeypatch.setenv("FAKE_RUNNING", "abc123")
    result = run("restore.sh", str(next((repo / "backups").glob("*.gz"))), "-y")
    assert result.returncode == 1 and "docker compose stop" in result.stderr
    assert data.read_text() == "v2"


# spec: data-protection/Damaged archive
def test_truncated_archive_refused(deployment):
    repo, volumes, run = deployment
    data = volumes("my-repo", os.urandom(20000).hex())
    assert run("backup.sh").returncode == 0
    archive = next((repo / "backups").glob("*.gz"))
    archive.write_bytes(archive.read_bytes()[:10000])
    data.write_text("v2")
    result = run("restore.sh", str(archive), "-y")
    assert result.returncode == 1 and "Nothing was changed" in result.stderr
    assert data.read_text() == "v2"
