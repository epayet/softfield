---
id: f490-01-starred-said-once
milestone: f490-on-planning-a-starred-card-says
difficulty: 3
depends_on: []
files:
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_blocked.py
  - tests/factory_dashboard/test_coming.py
---

### Goal
A starred row on the Planning desk no longer writes "★ Starred" above its title: the heading over the starred rows and the star button already say it.

### Context
The picture to build is Proposed in `.softfield/cards/f490-mockup/starred-once.html`.
- In `factory_dashboard/templates/planning.html`, remove the one line that draws `<span class="star-stamp">`. In `factory_dashboard/static/dashboard.css`, remove the `.desk-group .star-stamp` rule. Nothing else in either file changes.
- The style sheet already puts a row with only a title and its words on one line from 700 px (the comment "F440 D4"). The stamp kept starred rows out of it, so they join it with no new rule.
- **These tests assert the stamp. Search for `star-stamp` and `★ Starred f86`; don't read the files whole:**
  - `tests/factory_dashboard/test_planning.py`: `test_an_open_star_request_shows_dashed`, `test_an_open_star_on_moves_the_row_into_starred_partition_with_stamp_and_rose` and `test_starred_rows_have_rose_left_edge_and_wash`. Each asserts `ripe.count("★ Starred") == 1` in place of its `star-stamp` line, and its name and docstring stop naming a stamp.
  - `tests/factory_dashboard/test_blocked.py`: `test_the_left_side_colour_is_fail_token`, and `tests/factory_dashboard/test_coming.py`: `test_the_row_being_written_is_framed_as_the_queues_work`. Each asserts that "Starred" is not in the row's `text_content()` (`inner_text()` gives capitals).
  - `tests/factory_dashboard/test_coming.py`: `test_a_starred_threads_reply_is_first_in_the_line_the_desk_shows` expects `"f86 next, after f1-04-live"`.
- For the one line, give `test_a_desk_row_with_only_a_title_and_words_is_one_line_when_wide` a starred case, with `_starred(db_path, planning, ["m4"])`.

### Done when
- with one card starred, "★ Starred" is in its desk group once, as the heading over the starred rows
- from 700 px, a starred row with only a title and its words is one line; on a phone the words stay under the title
- a starred row keeps its pressed star button, its pink side and its pink tint
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
