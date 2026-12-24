# Python: how to write and test it

What every Python project shares. The project's own rules (`.softfield/project.md`) come after
this page and win over it.

## Tools
- **uv** for everything: `uv run …` to run, `pyproject.toml` and `uv.lock` for dependencies. No
  `pip install`, no virtual environment made by hand.
- **ruff** lints and formats, at 100 columns (`line-length = 100` under `[tool.ruff]`). Fix the
  code; don't add an ignore to quiet a rule.
- **mypy** checks the types: type-hint every argument and return.
- **pytest** for the tests.

## Code
- Keep rules as plain functions: time, paths and random numbers come in as arguments. Files,
  databases, subprocesses and HTTP stay at the edges.
- A subprocess takes a list of words, never a shell line. SQL takes its values as parameters.

## Tests
- **One test file per module:** `<package>/prices.py` → `tests/test_prices.py`, or the same
  folders under `tests/`. Add to the file that's there; never start a second one.
- A test makes what it reads: its own repo, database and files under `tmp_path`. Never the real
  ones, and never the network.
- A new test fails without your change and passes with it.

## A worked example
`shop/prices.py`:
```python
from datetime import date


def price(base_cents: int, today: date) -> int:
    """Half price on Mondays."""
    return base_cents // 2 if today.weekday() == 0 else base_cents
```
`tests/test_prices.py`:
```python
from datetime import date

from shop.prices import price


def test_monday_is_half_price() -> None:
    assert price(500, date(2026, 1, 5)) == 250  # a Monday
    assert price(500, date(2026, 1, 6)) == 500
```

## Traps
- `date.today()` or `datetime.now()` inside a rule: its test passes on some days only. Pass the
  time in.
- A mutable default (`def f(items=[])`) is shared by every call. Use `None`, or a tuple.
- `except Exception:` hides the bug. Name the errors you expect.
- A path written from the folder the tests run in breaks elsewhere: start from `__file__` or an
  argument.
- A test that reads the machine's own settings passes there only: set them with `monkeypatch`.

## The `[checks]` a Python project starts from
For `.softfield/project.toml`. They are the defaults; write them out to change one. Then set
`mypy` to the folders it checks, `dependency_files` to `["pyproject.toml", "uv.lock"]` and
`test_dirs` to the test folders.

```toml
[checks]
lint = [["uv", "run", "ruff", "check", "."], ["uv", "run", "ruff", "format", "--check", "."]]
fix = [["uv", "run", "ruff", "check", "--fix", "--force-exclude"], ["uv", "run", "ruff", "format", "--force-exclude"]]
test = ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider"]
fix_suffixes = [".py"]
test_files = ["tests/**/test_*.py"]
fails_on_main = [1, 2]
skip_patterns = ['pytest\.mark\.(skip|skipif|xfail)\b|pytest\.(skip|xfail|importorskip)\(|\.(skip|fixme)\(']
```
