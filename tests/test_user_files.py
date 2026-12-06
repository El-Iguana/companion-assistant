"""Imported models and added dance clips live in the user's folder (USER_DATA_ROOT_PLAN.md S-1).

    .venv/bin/python -m pytest -q tests/test_user_files.py
"""
from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from starlette.datastructures import UploadFile

import main
from models.schema import CharacterCard
from services import dance, userdata

BASELINE = Path(__file__).resolve().parents[1] / "data" / "vrm" / "baseline.vrm"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def root(tmp_path, monkeypatch):
    r = tmp_path / "jp"
    monkeypatch.setenv("JOTUNHEIM_USER_ROOT", str(r))
    return r


@pytest.fixture
def user():
    import os

    from models.schema import User
    from services import auth

    salt = auth.new_salt()
    u = User(username=f"t{os.urandom(4).hex()}", role="user", salt=salt,
             password_hash=auth.hash_password("x", salt))
    main._save_user(u)
    return u


def _clip(name="X", bpm=100.0):
    return {"format": "cantinero-dance/1", "name": name, "bpm": bpm, "energy": 0.5, "fps": 30,
            "frames": 2, "loop": [0, 1], "license": "local",
            "bones": {"hips": [0, 0, 0, 1, 0, 0, 0, 1]}, "hips": [0] * 6}


# --- where -------------------------------------------------------------------------------
def test_variable_wins(root):
    assert userdata.models_dir() == root / "companion-assistant" / "models"
    assert userdata.dance_dir() == root / "companion-assistant" / "dance"


def test_host_default_is_home(monkeypatch, tmp_path):
    monkeypatch.delenv("JOTUNHEIM_USER_ROOT", raising=False)
    monkeypatch.setattr(userdata, "_in_container", lambda: False)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert userdata.models_dir() == tmp_path / "jotunheimPress" / "companion-assistant" / "models"


def test_container_without_root_keeps_data(monkeypatch):
    monkeypatch.delenv("JOTUNHEIM_USER_ROOT", raising=False)
    monkeypatch.setattr(userdata, "_in_container", lambda: True)
    assert userdata.models_dir() is None and userdata.dance_dir() is None
    assert main._vrm_dirs() == [main._vrm_dir()]
    assert dance.folders() == [dance.folder()]


# --- models ------------------------------------------------------------------------------
def test_listing_creates_nothing_and_shows_bundled(root):
    names = [m["name"] for m in run(main.list_vrm(None))]
    assert "baseline.vrm" in names and "pix.vrm" in names
    assert not root.exists()


def test_upload_lands_in_the_user_folder(root):
    data = BASELINE.read_bytes()
    r = run(main.upload_vrm(UploadFile(file=io.BytesIO(data), filename="Mine.vrm"), None))
    assert r["name"] == "Mine.vrm"
    assert (root / "companion-assistant" / "models" / "Mine.vrm").read_bytes() == data
    assert not (main._vrm_dir() / "Mine.vrm").exists()
    names = [m["name"] for m in run(main.list_vrm(None))]
    assert names.count("Mine.vrm") == 1 and "baseline.vrm" in names
    assert main._vrm_path("Mine.vrm").parent == (root / "companion-assistant" / "models").resolve()


def test_an_upload_never_hides_a_bundled_model(root):
    r = run(main.upload_vrm(UploadFile(file=io.BytesIO(BASELINE.read_bytes()),
                                       filename="baseline.vrm"), None))
    assert r["name"] == "baseline-1.vrm"


def test_listing_names_each_model_once_and_the_users_copy_wins(root):
    mine = root / "companion-assistant" / "models"
    mine.mkdir(parents=True)
    (mine / "pix.vrm").write_bytes(BASELINE.read_bytes())
    names = [m["name"] for m in run(main.list_vrm(None))]
    assert names.count("pix.vrm") == 1
    assert main._vrm_path("pix.vrm") == (mine / "pix.vrm").resolve()


def test_names_cannot_leave_a_models_folder(root):
    (root / "companion-assistant").mkdir(parents=True)
    (root / "companion-assistant" / "secret.vrm").write_bytes(b"x")
    (root / "companion-assistant" / "models").mkdir()
    for bad in ("../secret.vrm", "../../secret.vrm", "/etc/passwd", ""):
        with pytest.raises(HTTPException):
            main._vrm_path(bad)
    assert main._vrm_path("../models/../../../../pix.vrm").name == "pix.vrm"   # basename only


def test_delete_from_the_user_folder_keeps_the_in_use_check(root, user):
    cur = main._ctx_for(user)
    mine = root / "companion-assistant" / "models"
    mine.mkdir(parents=True)
    (mine / "Used.vrm").write_bytes(b"x")
    (mine / "Free.vrm").write_bytes(b"x")
    main._save(CharacterCard(name="Uses it", vrm="Used.vrm"), cur.cards)
    with pytest.raises(HTTPException) as e:
        run(main.delete_vrm("Used.vrm", cur=cur))
    assert e.value.status_code == 409 and (mine / "Used.vrm").exists()
    assert run(main.delete_vrm("Free.vrm", cur=cur)) == {"deleted": "Free.vrm"}
    assert not (mine / "Free.vrm").exists()


# --- dance -------------------------------------------------------------------------------
def test_clips_merge_and_the_users_copy_wins(root, tmp_path, monkeypatch):
    data = tmp_path / "data-dance"
    data.mkdir()
    monkeypatch.setattr(dance, "folder", lambda: data)
    (data / "lambada.json").write_text(json.dumps(_clip("Lambada", 72)))
    (data / "the-twist.json").write_text(json.dumps(_clip("The Twist", 90)))
    assert [c["id"] for c in dance.clips()] == ["lambada", "the-twist"]
    assert not root.exists()
    mine = root / "companion-assistant" / "dance"
    mine.mkdir(parents=True)
    (mine / "hip-hop.json").write_text(json.dumps(_clip("Hip Hop", 110)))
    (mine / "lambada.json").write_text(json.dumps(_clip("My Lambada", 80)))
    got = {c["id"]: c["name"] for c in dance.clips()}
    assert got == {"hip-hop": "Hip Hop", "lambada": "My Lambada", "the-twist": "The Twist"}
    assert dance.path_of("lambada") == mine / "lambada.json"
    assert dance.path_of("the-twist") == data / "the-twist.json"
    assert dance.path_of("../the-twist") is None


def test_convert_writes_to_the_users_folder_by_default(root):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "convert", Path(__file__).resolve().parents[1] / "scripts" / "dance" / "convert.py")
    convert = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(convert)
    assert convert._default_out() == root / "companion-assistant" / "dance"
