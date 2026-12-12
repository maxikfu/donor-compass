# Project

A Python package. Product code lives in a package under `src/`, tests in `tests/`, dev tooling in `tools/`.

## Done means green

Work is done when `uv run python check.py` exits 0. It runs ruff, the formatter check, mypy, the comment checker, the guard tests, and pytest with 100% branch coverage. Run it before you report back; the Stop hook runs it too.

## Writing code here

- Let names, types and tests carry the explanation. The comment checker rejects every `#` comment and every docstring (NC001, NC002).
- Describe MCP tools in code: the tool's description goes in `description=`, each parameter's in `Annotated[T, Field(description=...)]`.
- Give every value a concrete type. At a boundary such as JSON or a database row, parse into `object`, then narrow with `isinstance` or `cast` to a concrete type. mypy rejects `Any` in every form, including `Callable[..., T]`.
- Test every branch you add; coverage counts branches, not lines.
- Keep fixtures in the test module, or in a helper module the test imports by name. `check.py` rejects `conftest.py`.
- Put new Python files under `src/`, `tests/` or `tools/`.
- Keep data files (csv, parquet, ipynb) out of git.

## Guardrails

Guardrails are the paths in `PROTECTED` in `tools/protect.py`: the tool configs, `check.py`, `tools/`, `samples/`, the guard tests, the hooks, the workflows, and this file. Only the human changes them. When a check fails, fix the code it points at. When you believe a rule is wrong, stop and tell the human which rule, what it flagged and why, and offer the change as a patch for them to apply.

## Shipping

Work on a branch and open a pull request; the human merges. Pull requests are checked with main's guardrails, so a pull request that touches a guardrail fails the `flag` job.
