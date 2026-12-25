from difflib import SequenceMatcher

from markupsafe import Markup, escape

from runner.memory import unmarked


def compare(old: str, new: str) -> tuple[Markup, Markup]:
    """The old and the new line as HTML, the changed words in ``<del>`` and ``<ins>``.

    ``**`` and backticks are dropped. Changes with fewer than four unchanged words between
    them make one run, and lines less than half alike are wholly struck and wholly new.
    """
    old_words, new_words = _words(old), _words(new)
    matcher = SequenceMatcher(a=old_words, b=new_words, autojunk=False)

    # Each run of changed words: where it starts and ends in the old line, then in the new.
    runs: list[tuple[int, int, int, int]] = []
    if matcher.ratio() < 0.5:
        runs.append((0, len(old_words), 0, len(new_words)))
    else:
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            if runs and i1 - runs[-1][1] < 4:
                i1, _, j1, _ = runs.pop()
            runs.append((i1, i2, j1, j2))

    return (
        _marked(old_words, [(i1, i2) for i1, i2, _, _ in runs], Markup("<del>{}</del>")),
        _marked(new_words, [(j1, j2) for _, _, j1, j2 in runs], Markup("<ins>{}</ins>")),
    )


def _words(line: str) -> list[str]:
    return unmarked(line).split()


def _marked(words: list[str], runs: list[tuple[int, int]], mark: Markup) -> Markup:
    """*words* escaped and joined, each run of them that isn't empty inside *mark*."""
    space = Markup(" ")
    parts: list[Markup] = []
    at = 0
    for start, end in runs:
        parts.extend(map(escape, words[at:start]))
        if start < end:
            parts.append(mark.format(space.join(map(escape, words[start:end]))))
        at = end
    parts.extend(map(escape, words[at:]))
    return space.join(parts)
