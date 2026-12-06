"""run-podman.sh mounts the user data root and moves old imports once (USER_DATA_ROOT_PLAN.md S-2).

Runs the real script from a copy, with a fake `podman` on PATH that records `podman run`.
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

FAKE_PODMAN = """#!/usr/bin/env bash
case "$1 $2" in
  "image exists") exit 0 ;;
  "container exists") exit 1 ;;
  "network exists") exit 0 ;;
esac
if [ "$1" = run ]; then printf '%s\\n' "$@" > "$FAKE_LOG"; fi
exit 0
"""


@pytest.fixture
def env(tmp_path):
    app = tmp_path / "companion-assistant"
    (app / "seed" / "dance").mkdir(parents=True)
    shutil.copy(REPO / "run-podman.sh", app / "run-podman.sh")
    (app / "seed" / "dance" / "lambada.json").write_text("{}")
    vrm = app / "data" / "vrm"
    dance = app / "data" / "dance"
    vrm.mkdir(parents=True)
    dance.mkdir(parents=True)
    for n in ("baseline.vrm", "pix.vrm"):                       # bundled
        (vrm / n).write_bytes(b"bundled")
    (vrm / ".baseline-seeded").touch()
    (vrm / ".seeded-pix.vrm").touch()
    (dance / "lambada.json").write_text("{}")                   # bundled, seeded
    (dance / ".seeded-lambada.json").touch()
    (dance / "old-bundled.json").write_text("{}")               # seeded, since dropped
    (dance / ".seeded-old-bundled.json").touch()
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    fake = bin_ / "podman"
    fake.write_text(FAKE_PODMAN)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    root = tmp_path / "jp"
    e = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "HOME": str(tmp_path / "home"),
         "JOTUNHEIM_USER_ROOT": str(root), "FAKE_LOG": str(tmp_path / "run.args"),
         "HTTPS_PORT": "0", "TZ": "UTC"}
    return app, root, e, tmp_path / "run.args"


def run(app, e):
    return subprocess.run(["bash", str(app / "run-podman.sh")], env=e, capture_output=True,
                          text=True, timeout=60)


def test_mounts_the_root_and_passes_the_variable(env):
    app, root, e, log = env
    r = run(app, e)
    assert r.returncode == 0, r.stderr
    args = log.read_text().splitlines()
    assert f"{root}:/root/jotunheimPress:z" in args
    assert "JOTUNHEIM_USER_ROOT=/root/jotunheimPress" in args
    assert f"{app}/data:/app/data:z" in args
    assert root.is_dir()
    assert not (root / "companion-assistant").exists()     # nothing of the user's to move


def test_default_root_is_home(env):
    app, root, e, log = env
    del e["JOTUNHEIM_USER_ROOT"]
    assert run(app, e).returncode == 0
    home_root = Path(e["HOME"]) / "jotunheimPress"
    assert f"{home_root}:/root/jotunheimPress:z" in log.read_text().splitlines()


def test_imports_move_once_and_bundled_stay(env):
    app, root, e, _ = env
    vrm, dance = app / "data" / "vrm", app / "data" / "dance"
    (vrm / "Nikki.vrm").write_bytes(b"n")
    (vrm / "pix_1.vrm").write_bytes(b"p")
    (dance / "hip-hop.json").write_text("{}")
    r = run(app, e)
    assert r.returncode == 0, r.stderr
    mine = root / "companion-assistant"
    assert sorted(p.name for p in (mine / "models").iterdir()) == ["Nikki.vrm", "pix_1.vrm"]
    assert sorted(p.name for p in (mine / "dance").iterdir()) == ["hip-hop.json"]
    assert sorted(p.name for p in vrm.glob("[!.]*.vrm")) == ["baseline.vrm", "pix.vrm"]
    assert sorted(p.name for p in dance.glob("[!.]*.json")) == ["lambada.json", "old-bundled.json"]
    assert "Moved 2 file(s) from data/vrm" in r.stdout
    assert "Moved 1 file(s) from data/dance" in r.stdout
    r2 = run(app, e)
    assert "Moved" not in r2.stdout


def test_a_clash_stays_and_is_named(env):
    app, root, e, _ = env
    models = root / "companion-assistant" / "models"
    models.mkdir(parents=True)
    (models / "Nikki.vrm").write_bytes(b"new")
    (app / "data" / "vrm" / "Nikki.vrm").write_bytes(b"old")
    r = run(app, e)
    assert r.returncode == 0, r.stderr
    assert (models / "Nikki.vrm").read_bytes() == b"new"
    assert (app / "data" / "vrm" / "Nikki.vrm").read_bytes() == b"old"
    assert "data/vrm/Nikki.vrm not moved" in r.stderr
