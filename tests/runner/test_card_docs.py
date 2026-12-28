import pytest

from runner import card_docs, due_reviews
from runner.card_docs import (
    Card,
    card,
    footer_fields,
    milestone_after,
    milestone_doc,
    signoff_sections,
)
from runner.state import State
from runner.tasks import append_footer
from tests.runner.conftest import git, write_task
from tests.runner.test_milestone import (
    LIST_SHEET,
    MILESTONE_DOC,
    REVIEW_DOC,
    _round_report,
    milestone_ticket,
)


def test_footer_fields_reads_the_last_footer(tmp_path):
    path = write_task(tmp_path, "m1-01-a")
    append_footer(path, {"result": "escalated", "attempts": 3})
    append_footer(path, {"result": "done", "attempts": 1})
    assert footer_fields(path.read_text()) == {"result": "done", "attempts": "1"}


def test_the_milestone_doc_parts():
    assert milestone_doc(MILESTONE_DOC) == {
        "title": "Photos for Mum",
        "outcome": "- Mum sees photos.",
        "done_when": "- A photo shows.\n- Tests pass.",
    }
    assert milestone_doc("# Factory 1\n") == {"title": "Factory 1"}


CARD_DOC = """\
# Milestone F5: the board

> **Status: planned** (2026-10-02).
> **State:** needs sign-off · **Priority:** 2 · **Area:** product

## Outcome
- **State:** idea · **Priority:** 9 (a mention below the header doesn't count)
"""


def test_a_card_reads_its_header_line():
    """f5 D4: a milestone doc's header holds its card. A done card's old number reads as
    before and counts for nothing (ADR 45)."""
    assert card("f5-board", CARD_DOC) == Card("needs sign-off")
    building = "# F5\n\n> **State:** building · **Area:** factory\n"
    assert card("f5", building) == Card("building")
    done = "# F5\n\n> **State:** done · **Priority:** 2 · **Area:** factory\n"
    assert card("f5", done) == Card("done")
    assert not {"priority", "area"} & set(Card.__dataclass_fields__)


def test_a_card_without_its_line_is_derived():
    """No state: done once signed off, else building; an old Area line is passed over."""
    assert card("f2", "# F2\n\n> **Status: done.** Signed off.\n") == Card("done")
    assert card("m4", MILESTONE_DOC) == Card("building")
    assert card("f6", "# F6\n> **Priority:** 7\n") == Card("building")
    unknown = "# F7\n> **State:** someday · **Area:** garden\n"
    assert card("f7", unknown) == Card("building")


def test_a_card_marked_reserve_yes_may_use_the_reserve():
    """F172 D1: `**Reserve:** yes` after the Area; anything else, or no field, is no."""
    marked = "# F9\n\n> **State:** ready · **Area:** factory · **Reserve:** yes\n"
    assert card("f9", marked) == Card("ready", reserve=True)
    assert not card("f9", marked.replace("yes", "no")).reserve
    assert not card("f9", marked.replace(" · **Reserve:** yes", "")).reserve
    lane = marked.replace("**Reserve:**", "**Fast lane:**")  # the name in the card (F172 D10)
    assert card("f9", lane) == Card("ready", reserve=True)
    assert not card("f9", lane.replace("yes", "no")).reserve
    below = "# F9\n\n> **State:** ready\n\n## Outcome\n**Reserve:** yes\n"
    assert not card("f9", below).reserve  # only the header counts


def test_a_card_reads_where_its_idea_came_from():
    """F299 D1, D3: origin, From and Edited from the header; absent, the owner's."""
    head = "# F9\n\n> **State:** ready · **Area:** factory · **Fast lane:** yes"
    doc = f"{head} · **Origin:** review · **From:** F286 · **Edited:** yes\n"
    assert card("f9", doc) == Card(
        "ready", reserve=True, origin="review", origin_from="F286", edited=True
    )
    lead = card("f9", f"{head} · **Origin:** lead · **Edited:** no\n")
    assert (lead.origin, lead.origin_from, lead.edited) == ("lead", "", False)
    old = card("f9", f"{head}\n")
    assert (old.origin, old.origin_from, old.edited) == ("owner", "", False)
    assert card("f9", f"{head} · **Origin:** garden\n").origin == "owner"
    report = card("f9", f"{head} · **Origin:** report · **From:** 2026-12-14 · **Edited:** no\n")
    assert (report.origin, report.origin_from, report.edited) == ("report", "2026-12-14", False)


def test_a_cards_title_or_notes_never_set_its_origin():
    doc = "# Milestone F9: **Origin:** lead\n\n> **State:** idea · **Origin:** projects\n"
    assert card("f9", doc).origin == "projects"
    below = "# F9\n\n> **State:** idea\n\n## Notes\n**Origin:** lead\n"
    assert card("f9", below).origin == "owner"


def test_the_sign_off_sections_leave_a_missing_heading_out():
    assert signoff_sections(REVIEW_DOC) == {
        "changed": "Mum sees photos.",
        "how_to_test": "1. Send a photo.",
        "later": "- Albums.",
        "decisions": "None.",
        "lessons": "- 2026-09-30: 2 merged.",
    }
    with_next = REVIEW_DOC.replace("### 3. Left", "### 6. What next\nAn album page.\n\n### 3. Left")
    assert signoff_sections(with_next)["what_next"] == "An album page."
    assert signoff_sections("# nothing\n") == {}


def test_the_sign_off_sheet_is_read_as_a_numbered_list_too():
    """F26's and F12's reviews wrote the sheet as lead.md lays it out, a numbered list with
    bold titles: nothing was stored, so neither showed on the owner's desk for sign-off
    (2026-10-12). A sheet is never dropped for its form."""
    assert signoff_sections(LIST_SHEET) == {
        "changed": '- The two headings carry a number.\n- With nothing waiting, "Your desk" alone.',
        "how_to_test": "(on the phone)\n1. Open `/planning`.\n2. Plant an idea.",
        "later": "- The numbers change on a reload.",
        "decisions": "none.",
        "lessons": "- One ticket, first attempt.",
        "what_next": "- **Factory:** run F19 next.",
        "clogged": "- A two-line card waited two days.",
    }
    # a numbered step inside a section is no section, and headings win where both are there
    assert signoff_sections(REVIEW_DOC)["how_to_test"] == "1. Send a photo."
    both = REVIEW_DOC.replace("Mum sees photos.", "1. **What next**\n   Not this.")
    assert "what_next" not in signoff_sections(both)


def test_the_sign_off_sheet_has_what_clogged_the_factory_line():
    """Item 7 of lead.md's sheet (the owner, 2026-10-02)."""
    clogged = REVIEW_DOC.replace(
        "## What was built",
        "### 7. What clogged the factory line\n- 11 h waiting for Claude.\n\n## What was built",
    )
    assert signoff_sections(clogged)["clogged"] == "- 11 h waiting for Claude."


def test_the_new_sheet_has_done_check_and_decisions_along_the_way():
    """F216 D7: two new keys; a sheet without them parses as before."""
    sheet = (
        "### 1. What changed\n- A.\n\n"
        "### 3. Done when, as of now\n- **Met:** one.\n\n"
        "### 5. Decisions made along the way\n- **Chose X.** Why. *The review.*\n\n"
        "### 6. What next\nNothing.\n"
    )
    assert signoff_sections(sheet) == {
        "changed": "- A.",
        "done_check": "- **Met:** one.",
        "along_the_way": "- **Chose X.** Why. *The review.*",
        "what_next": "Nothing.",
    }
    old = signoff_sections(REVIEW_DOC)
    assert "done_check" not in old and "along_the_way" not in old


def test_the_sheet_opens_with_in_short():
    """F261 D1: its own key; a sheet without it parses as before."""
    sheet = "### In short\nPhotos show. As planned.\n\n### 1. What changed\n- A.\n"
    assert signoff_sections(sheet) == {"in_short": "Photos show. As planned.", "changed": "- A."}
    assert "in_short" not in signoff_sections(REVIEW_DOC)


def test_in_short_over_a_numbered_list_keeps_the_other_sections():
    """The one heading of a list-form sheet doesn't hide the list, nor take it in."""
    sheet = "### In short\nPhotos show. As planned.\n\n" + LIST_SHEET
    assert signoff_sections(sheet) == {
        "in_short": "Photos show. As planned.",
        **signoff_sections(LIST_SHEET),
    }


@pytest.mark.parametrize(
    "header",
    [
        "> **After:** f3-factory-line signed off",
        "> **Status: planned** (2026-10-02). **After:** f3-factory-line signed off.",
        "After: `f3-factory-line` signed off",
    ],
)
def test_milestone_after_reads_the_header(header):
    """ADR 17 item 4: in the header blockquote or under the title."""
    assert milestone_after(f"# Milestone F4: always on\n\n{header}\n\n## Outcome\n") == (
        "f3-factory-line"
    )


def test_milestone_after_is_none_without_the_line_or_below_the_header():
    assert milestone_after(MILESTONE_DOC) is None
    body = "# Milestone F4: x\n\n## Outcome\n- After: f3 signed off, the line runs.\n"
    assert milestone_after(body) is None


def test_a_milestone_waits_until_its_after_is_signed_off(repo):
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "f3-factory-line.md").write_text("# F3\n\n> **Status: in review** (2026-10-02).\n")
    (docs / "f4-always-on.md").write_text("# F4\n\n> **After:** f3 signed off\n")
    (docs / "f5.md").write_text("# F5\n\n> **Status: planned**\n")
    keys = ["f4-always-on", "f5"]
    assert card_docs.waits_for(repo, keys) == {"f4": "f3"}
    (docs / "f3-factory-line.md").write_text("# F3\n\n> **Status: done.** Signed off.\n")
    assert card_docs.waits_for(repo, keys) == {}


def test_another_milestones_short_done_tag_signs_nothing_off(repo):
    """F403: coucou's F1 looked signed off by the old factory's `f1-done`, so no review."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "f1-new-thing.md").write_text("# F1\n\n> **Status: planned**\n")
    milestone_ticket(repo, "done", "f1-01-a", "f1-new-thing")
    git(repo, "tag", "f1-done")
    assert not card_docs.signed_off(repo, "f1")
    assert not card_docs.signed_off(repo, "f1-new-thing")
    assert due_reviews.due_reviews(repo, State()) == ["f1-new-thing"]
    git(repo, "tag", "f1-new-thing-done")
    assert card_docs.signed_off(repo, "f1")
    assert due_reviews.due_reviews(repo, State()) == []


@pytest.mark.parametrize("doc", ["# F9\n\n> **Status: planned**\n", None])
def test_a_short_named_milestones_done_tag_still_signs_it_off(repo, doc):
    if doc:
        (repo / ".softfield" / "cards").mkdir(parents=True)
        (repo / ".softfield" / "cards" / "f9.md").write_text(doc)
    assert not card_docs.signed_off(repo, "f9")
    git(repo, "tag", "f9-done")
    assert card_docs.signed_off(repo, "f9")


def test_a_doc_saying_done_is_signed_off_with_no_tag(repo):
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "f1-new-thing.md").write_text("# F1\n\n> **Status: done.** Signed off.\n")
    assert card_docs.signed_off(repo, "f1")


def test_this_round_is_read_over_headings_and_over_a_numbered_list():
    headed = _round_report("1. **You asked:** bigger.\n   Done.")
    assert signoff_sections(headed) == {
        "round": "1. **You asked:** bigger.\n   Done.",
        "changed": "- Now.",
    }
    listed = "### This round\n- Bigger.\n\n" + LIST_SHEET
    assert signoff_sections(listed) == {"round": "- Bigger.", **signoff_sections(LIST_SHEET)}
