# Guardrails

How each rule is enforced, every known way around it, and what catches that. Every catch was seen to work during setup unless marked *untested*; rows marked **gap** have no automated catch, so your review is the only one.

The gate is `uv run python check.py`. It runs every tool with an explicit config file (`--config`, `--config-file`, `--rcfile`, `-c`) and drops `PYTEST_*`, `COVERAGE_*`, `RUFF_*` and `MYPY*` from the environment. Each tool's config lives in its own file; `tests/test_config.py` pins all four and checks that `pyproject.toml` has no `[tool.*]` table.

## Code rules

| Rule | Enforced by | Bypass | Caught by |
|---|---|---|---|
| Lint: ruff `ALL` minus the listed ignores | `ruff check` in `check.py` | `# noqa: X`, `# ruff: noqa`, `# isort: skip` | comment checker (NC001) |
| | | blanket `# noqa` | ruff PGH004, comment checker |
| | | add to `ignore` or `per-file-ignores` | `test_config.py` pin; PR `flag` and `checks` |
| | | nested `ruff.toml` or root `.ruff.toml` | `--config ruff.toml` overrides both |
| | | `--ignore`, `--exit-zero`, `RUFF_*` | `check.py` owns the invocation and strips the env |
| | | file force-added despite `.gitignore` | `check.py` ignored-file check |
| | | Python script without `.py` | `check.py` shebang check |
| Formatting | `ruff format --check` | `# fmt: off`, `# fmt: skip` | comment checker |
| | | `[format] exclude` | `test_config.py` pin |
| Types: mypy strict plus `disallow_any_explicit/expr/decorated/unimported` | `mypy --config-file mypy.ini` | `# type: ignore`, `# mypy: ignore-errors` | comment checker |
| | | `[mypy-pkg]` section with `ignore_errors` | `test_config.py` pin |
| | | `Any` alias (`type Row = Any`) | mypy `explicit-any` |
| | | `json.loads(...)` used directly | mypy `Expression has type "Any"` |
| | | `--ignore-missing-imports` | mypy `no-any-unimported` |
| | | `@typing.no_type_check`, `if not TYPE_CHECKING:` | ruff TID251 |
| | | `getattr(x, "name")` | ruff B009 |
| | | `getattr(x, name)` with a variable | **gap** |
| Lint targets Python 3.14 syntax | `target-version = "py314"` in `ruff.toml` | remove or lower it | `test_config.py` pin; `old_syntax.py` sample |
| No comments or docstrings | `tools/no_comments.py` (NC001, NC002) | comments in `.toml`, `.ini`, `.yml`, `.sh` | **gap**, allowed by design |
| Python files only in `src/`, `tests/`, `tools/` | `check.py` layout check | file elsewhere, which mypy and coverage would skip | layout check |

## Test rules

| Rule | Enforced by | Bypass | Caught by |
|---|---|---|---|
| Warnings are errors, markers and config keys spelled right | `pytest.ini` | `PYTEST_ADDOPTS="-o filterwarnings=ignore"` | `check.py` strips the env |
| | | edit `pytest.ini` | `test_config.py` pin; fixture tests |
| 100% branch coverage | `.coveragerc` | `# pragma: no cover` | comment checker |
| | | `exclude_also`, `omit` | `test_config.py` pin |
| | | `COVERAGE_RCFILE` | `check.py` strips the env |
| Guard tests run honestly | `test_samples.py` and `test_config.py` in their own pytest process | `conftest.py` deselecting tests | `check.py` conftest ban |
| | | pytest plugin from a new dependency | `--disable-plugin-autoload` (*untested*) |
| | | test module patching `subprocess.run` at import | isolated guard run never imports it |
| Every test runs; none is skipped or xfailed | `tools/no_skips.py`, loaded with `-p` by `check.py`, turns skipped, xfailed and xpassed results into failures, at test and module level | `pytest.skip`, `pytest.mark.skip`/`skipif`/`xfail`, `pytest.xfail`, `pytest.importorskip`, `unittest.SkipTest` | `no_skips` plugin; `test_skips.py` and `test_module_skip.py` samples |
| | | run pytest without `-p tools.no_skips` | `check.py` owns the invocation; `test_samples.py` cases fail without it |
| | | early `return` in a test body, or `-m`/`-k` deselection | **gap**: review; `check.py` passes no `-m` or `-k` |
| Project tests and coverage run honestly | the main pytest run | test module sabotaging pytest or coverage in-process | **gap**: review |

## Workflow rules

| Rule | Enforced by | Bypass | Caught by |
|---|---|---|---|
| Agents leave guardrails alone | `tools/protect.py` via `.claude/hooks/protect.sh` (PreToolUse; Grok Build imports it as preToolUse): blocks Edit and Write on `PROTECTED` paths | writes through Bash or Shell | Stop hook, PR `flag` and `checks`, review |
| | | `disableAllHooks` in settings or `--settings` | pre-commit, CI |
| | | Grok Build's "Include Third-Party Plugins, Skills, and Other Configs" switched off | **gap**: pre-commit, CI |
| | | hook in `~/.cursor/hooks.json` or `~/.claude/settings.json`, outside the repo | **gap**: pre-commit, CI |
| | | Grok Build hook command ending in `\|\| exit 2` or a `#` comment: Grok appends the stdin redirect to the command, so the script reads nothing | each hook entry calls one script and nothing after it |
| Agent turns end green | Stop hook (`.claude/hooks/check-if-changed.sh`) answers `{"decision": "block"}` | agent stops after one retry (`stop_hook_active` in Claude, `loop_count` in Grok Build), still red | you get a warning; pre-commit, CI |
| | | edits made outside Claude | pre-commit, CI |
| Commits are green | `.githooks/pre-commit` | `--no-verify` | CI |
| | | cherry-pick, merge, rebase | CI |
| | | clone without core.hooksPath | SessionStart hook (Claude) and the prompt snapshot hook (Claude and Grok Build) set it; CI |
| | | hook not executable | committed as `100755`; CI |
| | | staged content differs from the working tree | hook refuses the commit |
| | | cloud environment's own Stop hook says "commit and push" | pre-commit (active via SessionStart), PR checks |
| Main is green | `check.yml` on push, `uv sync --locked` | stale `uv.lock` | `--locked` fails |
| | | merging red (GitHub Free has no branch protection) | **gap**: you never merge red |
| Pull requests are judged by main's rules | `guardrails.yml` (`pull_request_target`) | PR edits a guardrail or the workflow | `flag` fails; `checks` uses main's copies |
| | | PR changes `pyproject.toml` or `uv.lock` (e.g. downgrades ruff) | **gap**: review |
| | | main changed a guardrail after the PR branched | `flag` reports it; rebase the PR |

## Changing a guardrail

Guardrail changes are yours. Push them straight to main, where `check.yml` judges them by the new rules. A config change takes two edits, the config file and its pin in `tests/test_config.py`, so a relaxation shows up twice in the diff.
