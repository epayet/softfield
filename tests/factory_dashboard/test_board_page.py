"""Tests for ``factory_dashboard.board_page``: what one GET of ``/board`` builds and counts
(F324 D6)."""

import re
from typing import Any

from tests.factory_dashboard.test_board import _page


def test_one_get_builds_one_board_and_one_desk(board_db, board_client, monkeypatch):
    """F324 D6: one GET of /board builds one board and one desk: the page passes its
    planning_count to render, so top_bar builds no second desk."""
    from factory_dashboard.board import board as board_func
    from factory_dashboard.planning import desk as desk_func

    board_calls: list[int] = []

    def counting_board(*args: Any, **kwargs: Any) -> Any:
        board_calls.append(1)
        return board_func(*args, **kwargs)

    monkeypatch.setattr("factory_dashboard.board.board", counting_board)

    desk_calls: list[int] = []

    def counting_desk(*args: Any, **kwargs: Any) -> Any:
        desk_calls.append(1)
        return desk_func(*args, **kwargs)

    monkeypatch.setattr("factory_dashboard.planning.desk", counting_desk)

    board_client.get("/board")
    assert len(board_calls) == 1
    assert len(desk_calls) == 1


def test_a_narrowed_board_keeps_the_planning_tabs_count(board_client):
    """F324 D6: the tab counts the whole desk, sign-offs too, whatever the search leaves out."""

    def tab(query: str) -> str:
        found = re.search(r'id="planning-tab">([^<]*)</a>', _page(board_client, query))
        assert found, "no Planning tab"
        return found[1]

    assert re.fullmatch(r"Planning · \d+", tab(""))
    assert tab("?q=no-such-card") == tab("?kind=bug") == tab("")
