# Rules for agents in this repository

These rules are for coding agents and the people who work with them. Codex CLI reads this file
by itself; Claude Code reads it through CLAUDE.md.

## What this repository is

tide-gauge is a small HTTP service, written in Python, that serves tide readings for invented
harbours. The code is in `src/tidegauge/` and the tests are in `tests/`.

## Build, test, run

| Task | Command | Where the command was found |
|---|---|---|
| Install | `make install` | `Makefile`, target install; CI step |
| Lint | `make lint` | `Makefile`, target lint; CI step |
| Test | `make test` | `Makefile`, target test; CI step |
| Run locally | `make run` | `Makefile`, target run |

Run every command from the repository root.

## Protected areas

Change these only in a change made for that purpose, never in passing:

- `AGENTS.md` and `CLAUDE.md`: these rules.
- `.github/workflows/ci.yml`: the CI workflow.
- `.github/CODEOWNERS`: who reviews what.
- `ruff.toml`: the lint settings.
- Files that hold secrets or their configuration, such as environment files. There are none in
  the repository; keep it so.

## Local conventions

- Code lives under `src/tidegauge/`; one test file per module under `tests/`.
- Line length is 100, as `ruff.toml` sets it.
- Python 3.9 or later, as `pyproject.toml` says.

## Done when

Work is done when these pass, in this order:

- `make lint`
- `make test`

## Starting a session

1. Read this file and `README.md`.
2. Run `make install`, then `make test`, and note any test that fails before you change anything.
3. Keep each change to one purpose.

## Where the rest lives

- `README.md`: what the service is for.
- `pyproject.toml`: the package and its test settings.
