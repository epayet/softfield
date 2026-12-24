---
id: f204-01-any-local-model
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 4
depends_on: []
files:
  - runner/local_model.py
  - tests/runner/test_local_model.py
tests:
  - tests/runner/test_local_model.py
---

### Goal
A machine can use any local model: OpenCode is told the model names and the address the machine's own settings give, not only the author's.

### Context
Read D6 in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`, then `opencode_config` and `run_opencode` in `runner/local_model.py`, `load_config` in `runner/config.py`, and the base settings in `runner/templates/opencode.json`.
- An OpenCode agent's `model` is `<provider>/<name>` (`lmstudio/qwen/qwen3.6-35b-a3b`): the provider is what comes before the first `/`.
- The base settings declare the author's models by name. A model they don't list isn't known to OpenCode.
- `[local_model] base_url` has no `/v1`; the provider's `baseURL` does.
- The project's own `.softfield/opencode.json` keeps the last word, as today.

### Done when
- every agent of the machine whose harness is `opencode` has its model declared under its provider, with `tool_call` true; a model the base settings already list keeps its entry unchanged
- the `lmstudio` provider's `baseURL` is `[local_model] base_url` followed by `/v1`
- with this repo's example machine file (`tests/fixtures/softfield-machine.toml`), the settings are the same as today
- a project's own `.softfield/opencode.json` still wins over both
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
