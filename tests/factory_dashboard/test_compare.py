import re

import pytest

from factory_dashboard.compare import compare


def test_one_word_replaced() -> None:
    old, new = compare("a b c d e f", "a b c d x f")
    assert old == "a b c d <del>e</del> f"
    assert new == "a b c d <ins>x</ins> f"


def test_words_only_added_leave_the_old_line_unmarked() -> None:
    old, new = compare("a b c", "a b c d e")
    assert old == "a b c"
    assert new == "a b c <ins>d e</ins>"


def test_words_only_removed_leave_the_new_line_unmarked() -> None:
    old, new = compare("a b c d e", "a b c")
    assert old == "a b c <del>d e</del>"
    assert new == "a b c"


def test_three_unchanged_words_between_changes_make_one_run() -> None:
    old, new = compare("s a b c d e t", "s x b c d y t")
    assert old == "s <del>a b c d e</del> t"
    assert new == "s <ins>x b c d y</ins> t"


def test_four_unchanged_words_between_changes_make_two_runs() -> None:
    old, new = compare("s a b c d e f t", "s x b c d e y t")
    assert old == "s <del>a</del> b c d e <del>f</del> t"
    assert new == "s <ins>x</ins> b c d e <ins>y</ins> t"


def test_close_changes_keep_joining_one_run() -> None:
    old, new = compare("a b c d e f g", "x b c y e f z")
    assert old == "<del>a b c d e f g</del>"
    assert new == "<ins>x b c y e f z</ins>"


def test_lines_with_little_in_common_are_wholly_struck_and_new() -> None:
    old, new = compare("the **quick** brown fox", "a  completely `different` line")
    assert old == "<del>the quick brown fox</del>"
    assert new == "<ins>a completely different line</ins>"


@pytest.mark.parametrize(("old_line", "new_line"), [("**bold** text", "`bold` text"), ("", "")])
def test_lines_differing_only_in_marks_have_no_tags(old_line: str, new_line: str) -> None:
    old, new = compare(old_line, new_line)
    assert old == new
    assert "<" not in old


def test_an_empty_side_has_no_tags() -> None:
    assert compare("a b c", "") == ("<del>a b c</del>", "")
    assert compare("", "a b c") == ("", "<ins>a b c</ins>")


@pytest.mark.parametrize("new_line", ["run <script> now & then", "something else entirely"])
def test_every_word_is_escaped(new_line: str) -> None:
    old, new = compare("run <script> now & here", new_line)
    assert "&lt;script&gt;" in old
    assert "&amp;" in old
    assert "<script>" not in old + new


def test_each_result_reads_as_its_line_without_the_tags() -> None:
    old_line, new_line = "a b c d e f g h", "a x c d e f y h i"
    old, new = compare(old_line, new_line)
    assert re.sub(r"</?(del|ins)>", "", old) == old_line
    assert re.sub(r"</?(del|ins)>", "", new) == new_line
