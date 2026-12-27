import hashlib
import os
import re

import pytest

from factory_dashboard import web as web_module
from factory_dashboard.web import agent_token
from tests.factory_dashboard.conftest import STATIC


def test_a_static_links_version_follows_the_files_content(tmp_path, monkeypatch, client):
    """F48 D4: the version is the content's hash, so a file rewritten while the server runs is
    a new URL and an unchanged one keeps its own; a path that isn't a file fails the render."""
    link = web_module.static("dashboard.css")
    assert re.fullmatch(r"/static/dashboard\.css\?v=[0-9a-f]{10}", link)
    assert client.get(link).content == (STATIC / "dashboard.css").read_bytes()
    monkeypatch.setattr(web_module, "HERE", tmp_path)
    monkeypatch.setattr(web_module, "_static_cache", {})
    (tmp_path / "static").mkdir()
    one, other = tmp_path / "static" / "one.css", tmp_path / "static" / "other.css"
    one.write_text("a")
    other.write_text("b")
    first = web_module.static("one.css")
    assert first == f"/static/one.css?v={hashlib.sha256(b'a').hexdigest()[:10]}"
    assert web_module.static("one.css") == first
    assert web_module.static("other.css").partition("?")[2] != first.partition("?")[2]
    one.write_text("changed")
    os.utime(one, (1, one.stat().st_mtime + 1))  # a later write, whatever the clock's grain
    assert web_module.static("one.css") == (
        f"/static/one.css?v={hashlib.sha256(b'changed').hexdigest()[:10]}"
    )
    with pytest.raises(FileNotFoundError):
        web_module.static("missing.css")


def test_an_agents_next_version_keeps_its_familys_colour():
    assert agent_token("local-qwen3.7-35b-a3b") == "--qwen"
    assert agent_token("ollama-nemotron-3-ultra") == "--nemo"
    assert agent_token("claude-opus") == "--opus"
    assert agent_token("ollama-gemma4-31b") == "--muted"
