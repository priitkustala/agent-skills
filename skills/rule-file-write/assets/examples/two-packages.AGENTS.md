# Rules for agents in this repository

These rules are for coding agents and the people who work with them. Codex CLI reads this file
by itself; Claude Code reads it through CLAUDE.md.

## What this repository is

meter-hub holds two packages: `packages/api/`, a Python service that stores meter readings, and
`packages/web/`, a JavaScript page that shows them. The `Makefile` at the root runs both.

## Build, test, run

| Task | Command | Where the command was found |
|---|---|---|
| Test both packages | `make test` | `Makefile`, target test; CI step |
| Test the API | `make test-api` | `Makefile`, target test-api |
| Test the web page | `make test-web` | `Makefile`, target test-web |
| Lint the API | `make lint` | `Makefile`, target lint |
| Install the web page | `cd packages/web && npm ci` | `packages/web/package-lock.json` |
| Build the web page | `cd packages/web && npm run build` | `packages/web/package.json`, script build |

Run every command from the repository root.

## Protected areas

Change these only in a change made for that purpose, never in passing:

- `AGENTS.md` and `CLAUDE.md`: these rules.
- `.github/workflows/ci.yml`: the CI workflow.
- `CODEOWNERS`: who reviews what.
- `packages/web/package-lock.json`: change it only through npm, in a change that is about
  dependencies.
- `packages/api/ruff.toml`: the lint settings of the API.
- Files that hold secrets or their configuration, such as environment files. There are none in
  the repository; keep it so.

## Local conventions

- Each package keeps its own tests: `packages/api/tests/` and `packages/web/test/`.
- A change touches one package unless it is about how the two work together.
- The API needs Python 3.9 or later, as `packages/api/pyproject.toml` says.

## Done when

Work is done when these pass, in this order:

- `make lint`
- `make test`
- `cd packages/web && npm run build`

## Starting a session

1. Read this file and `README.md`.
2. Run `make test` and note any test that fails before you change anything.
3. Say which package a change is for before you start it.

## Where the rest lives

- `README.md`: what the repository is for.
- `packages/api/pyproject.toml` and `packages/web/package.json`: each package's settings.
