# Rules for agents in this repository

These rules are for coding agents and the people who work with them. Codex CLI reads this file
by itself; Claude Code reads it through CLAUDE.md.

## What this repository is

recipe-box is a small web application, written in JavaScript for Node.js, that stores and shows
recipes. The server is in `src/` and the tests are in `test/`.

## Build, test, run

| Task | Command | Where the command was found |
|---|---|---|
| Install | `npm ci` | CI step; `package-lock.json` |
| Lint | `npm run lint` | `package.json`, script lint; CI step |
| Test | `npm test` | `package.json`, script test; CI step |
| Build | `npm run build` | `package.json`, script build; CI step |
| Run locally | `npm run dev` | `package.json`, script dev |
| Format | `npm run format` | `package.json`, script format |

Run every command from the repository root.

## Protected areas

Change these only in a change made for that purpose, never in passing:

- `AGENTS.md` and `CLAUDE.md`: these rules.
- `.github/workflows/ci.yml`: the CI workflow.
- `package-lock.json`: change it only through npm, in a change that is about dependencies.
- `.eslintrc.json` and `.prettierrc`: the lint and format settings.
- Files that hold secrets or their configuration, such as environment files. There are none in
  the repository; keep it so.

## Local conventions

- Run `npm run format` before a commit; the settings are in `.prettierrc`.
- Tests use the test runner built into Node.js; one test file per module under `test/`.
- The build script is `scripts/build.js`.

## Done when

Work is done when these pass, in this order:

- `npm run lint`
- `npm test`
- `npm run build`

## Starting a session

1. Read this file and `README.md`.
2. Run `npm ci`, then `npm test`, and note any test that fails before you change anything.
3. Keep each change to one purpose.

## Where the rest lives

- `README.md`: what the application is for.
- `package.json`: the scripts and the dependencies.
