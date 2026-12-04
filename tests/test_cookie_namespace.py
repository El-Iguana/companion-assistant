"""Cantinero's sign-in cookies have their own names: browsers share cookies across ports, so another app on the
same host with the same namespace signs this one out (2026-12-04).

    .venv/bin/python -m pytest -q tests/test_cookie_namespace.py
"""
import ast
from pathlib import Path


def test_the_cookie_namespace_is_cantineros_own():
    tree = ast.parse((Path(__file__).resolve().parent.parent / "service.py").read_text())
    names = [kw.value.value for node in ast.walk(tree) if isinstance(node, ast.Call)
             for kw in node.keywords if kw.arg == "cookie_namespace" and isinstance(kw.value, ast.Constant)]
    assert names == ["cantinero"]
