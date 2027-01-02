---
id: f486-02-disk-tests-share-their-folders
milestone: f486-clean-ups-from-reviews-22
agent: developer
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/runner/test_look.py
tests:
  - tests/runner/test_look.py
---

### Goal
The tests of `softfield look disk` name only the folders they are about; one helper fills in the made-up rest.

### Context
D3 in `.softfield/cards/f486-clean-ups-from-reviews-22.md`. The nine calls of `look.disk(` in `tests/runner/test_look.py` are between lines 827 and 1028; don't read the rest of the file.
- Add `_disk(tmp_path: Path, **places: Any) -> str` under the `docker_df` fixture. It calls `look.disk` with these, each replaced by the same name in `places` when given: `db` is `tmp_path / "m"`, `bench` is `tmp_path / "b"`, `runs` is `tmp_path / "r"`, `tmp` is `tmp_path / "t"`, `proc` is `tmp_path / "noproc"`, `uid` is 1, `user` is "sam". Import `Any` from `typing`.
- Each of the nine calls becomes a `_disk(tmp_path, …)` call that passes only what its test is about:
  - a folder or file the test made (`proc=proc`, `block=block`, `tmp=tmp`, `shm=…`, `db=db`, `bench=…`, `runs=…`)
  - the `uid` when it isn't 1: 1000 in the two tests with a `tmp` folder of their own, `proc.stat().st_uid` in the three tests of deleted files
- A folder that was only there to be missing ("none.sqlite", "nobench", "noruns") takes the helper's.
- `test_disk_writes_nothing` passes no `proc` today, so it reads the machine's own `/proc`; through the helper it no longer does, which is right.
- The `# fmt: skip` after each of these calls goes with it.

### Done when
- `look.disk(` is in `_disk` only, in `tests/runner/test_look.py`
- no call of `_disk` passes a value the helper already gives
- no test is removed, and every assertion stays word for word
- the listed `tests:` pass, before and after the change, with no change outside `tests/`
- all gates pass (see `docs/workflow.md`)
