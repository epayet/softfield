"""Tests for ``factory_dashboard.projects_page``: the names Start it can't use (bug-68). What
the pages show is in ``test_projects.py``."""

import json

from factory_dashboard.projects_page import taken_names
from runner import metrics
from tests.factory_dashboard.conftest import NOW, PROJECT


def test_taken_names_are_the_roots_folders_the_live_projects_and_those_on_their_way(
    db_path, tmp_path
):
    """bug-68: what Start it refuses before it is pressed (`_free_folder` in runner/setup.py
    would quietly make ``name-2``)."""
    root = tmp_path / "root"
    (root / "old-thing").mkdir(parents=True)
    (root / ".hidden").mkdir()
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        value = json.dumps({"name": "Bird Log", "idea": "Birds.", "built_with": "", "app": True})
        metrics.add_request(conn, project, "new_project", None, value, NOW.isoformat())
        taken = taken_names(conn, root)
    finally:
        conn.close()
    assert "old-thing" in taken and "bird-log" in taken
    assert PROJECT in taken
    assert ".hidden" not in taken and "Bird Log" not in taken
