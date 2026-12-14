# Rules for agents in this repository

These rules are for coding agents and the people who work with them. Codex CLI reads this file
by itself; Claude Code reads it through CLAUDE.md.

## What this repository is

<One or two sentences: what the project does, its main language, where the code and the tests
live. Take them from the README and the folders, not from guesses.>

## Build, test, run

| Task | Command | Where the command was found |
|---|---|---|
| <Install> | `<command>` | <file, and the script, target or CI step> |
| <Test> | `<command>` | <file, and the script, target or CI step> |

Run every command from the repository root.

<Only commands found in the repository stand in this table. Leave a task out when no command for
it was found, and say so under "Done when".>

## Protected areas

Change these only in a change made for that purpose, never in passing:

- `AGENTS.md` and `CLAUDE.md`: these rules.
- <the CI workflow files>
- <the code owners file>
- <the lockfiles: change them only through the package manager, in a change about dependencies>
- <the lint, format and test settings>
- Files that hold secrets or their configuration, such as environment files.

## Local conventions

- <A rule this repository follows that an agent would not guess: where new code goes, how tests
  are named, the language version, the style settings.>

## Done when

Work is done when these pass, in this order:

- `<command>`

## Starting a session

1. Read this file and `<the README>`.
2. Run `<the install command>`, then `<the test command>`, and note any test that fails before you
   change anything.
3. Keep each change to one purpose.

## Where the rest lives

- `<file or folder>`: <what it holds>.
