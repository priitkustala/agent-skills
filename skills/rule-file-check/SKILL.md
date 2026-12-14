---
name: rule-file-check
description: Check a repository's rule file for coding agents (AGENTS.md, with CLAUDE.md as its pointer) against the repository, report each finding with file and line, and say what to repair. It finds a missing required part, a build or test command with no evidence in package.json, a Makefile or a script path, a path that does not exist, CLAUDE.md holding rules of its own, a secret-like string, an absolute path of one machine, a protected-areas part that does not name AGENTS.md. It changes nothing unless asked. Use it when someone asks to check, lint, validate, audit or review AGENTS.md or CLAUDE.md, asks whether the agent rules are out of date, stale or drifted from the repository, or whether the commands in AGENTS.md still exist. Not for code review, not for writing a new rule file from nothing, and not for enforcing rules in CI.
---

# rule-file-check

Made for and used in building [Radarnik](https://radarnik.news), an AI news app written almost entirely by coding agents.

Runs one check script on AGENTS.md and the CLAUDE.md beside it, reports what it finds and says
how to repair each finding. It changes no file unless the person asks for the repair.

## Before you run a command

This skill works from any folder; its scripts are called by their path. The usual places are
`.claude/skills/rule-file-check` (in the repository) or `~/.claude/skills/rule-file-check` for
Claude Code, and `.agents/skills/rule-file-check` or `~/.agents/skills/rule-file-check` for Codex
CLI. In the commands here, replace `<skill folder>` with the folder that holds this file (write a
home folder as `$HOME/...`, not `~/...`, which PowerShell does not expand for Python).

Where a skill loader serves this skill in place of a folder on disk, each script arrives as a file
of its own: save it unchanged and run it with the same options; it needs no other file of the
skill. Read the reference and asset files as they are handed over.

`python` means the Python 3 launcher of the system: `python3` on macOS and most Linux, `python`
or `py -3` on Windows. Use the first of `python3 --version`, `python --version`, `py -3 --version`
that prints `Python 3.9` or later. Install hints are in `references/requirements.md`.

| Needed | Check | If it is missing |
|---|---|---|
| Python 3.9 or later | `python --version` | Say: "I need Python 3.9 or later to run the rule file check. Please install it." Report **check not run**. Do not read the file and guess a result. |
| The check script | `python "<skill folder>/scripts/check_rule_file.py" --help` prints a usage line | Say: "The rule-file-check folder is incomplete. Please copy the whole folder again." Report **check not run**. |
| Claude Code or Codex CLI, signed in | Nothing to check: you are running in one | Never run a sign-in command and never ask for a credential. |

A check that did not run is never a pass.

## Run the check

From the repository root:

```
python "<skill folder>/scripts/check_rule_file.py" --repo .
```

Add `--file path/to/AGENTS.md` to check a rule file at another place; the path is read relative
to `--repo`, and paths named in the file are read relative to `--repo` too.

| Exit | Meaning |
|---|---|
| 0 | No findings. Notes may still be printed. |
| 1 | One line per finding: `KIND FILE:LINE DETAIL` (line 0 means the whole file). |
| 2 | Usage error: no such folder, no rule file, a file that is not UTF-8, an unknown option. The cause is on standard error. |

Report the exit code, every finding line as printed, and every `note:` line. Do not summarise
exit 1 as a pass. When a finding is `secret-like`, do not repeat the value; the script does not
print it either.

## What to repair, by kind

| Kind | Repair |
|---|---|
| `missing-part` | Add the part with a heading that holds its words: What this repository is; Build, test, run (with its commands table); Protected areas; Local conventions; Done when; Starting a session. |
| `command-no-evidence` | Correct the command to one the repository holds (a package.json script, a Makefile target, an existing script path), or remove the row. Never add a script or target only to make the check pass, unless the person asks for that change. |
| `path-missing` | Correct the path, or remove it if the file is gone. The case of each letter counts. |
| `claude-md-own-rules` | Move the line into AGENTS.md word for word, and keep CLAUDE.md to one sentence and `@AGENTS.md`. |
| `claude-md-no-import` | Add the line `@AGENTS.md` to CLAUDE.md on its own. |
| `secret-like` | Remove the value from the file and tell the person to replace (rotate) the secret, because it may be in the history already. |
| `absolute-path` | Write the path relative to the repository root, or describe it in words. |
| `protected-no-rule-file` | Add `AGENTS.md` (and CLAUDE.md) to the Protected areas part. |

Notes: `not checked` means the check has no rule for that command; say so and do not call the
command verified. A size note means the file is above 32 KB; suggest moving detail into the files
that "Where the rest lives" names.

## Repairing, when asked

Only when the person asks for the repair: make the smallest change for each finding, keep the
owner's own rules word for word, run the check again and report its new exit code and output.
A repair of the rule file is a change to a protected file: keep it in a change of its own.

## What this skill does not do

- It never runs a command of the repository; a command backed by a file is not proven to work.
- It checks the first commands table under the Build and Test heading only, and one rule file
  with the CLAUDE.md beside it, not every rule file of a monorepo.
- It makes no network call and enforces nothing; it is a report.

## More from Radarnik

A note for the reader, not a step of this skill. Paid companion skills on Agensi:

- [Test Integrity Gate](https://www.agensi.io/skills/test-integrity-gate-catch-skipped-or-deleted-tests): catches an agent that gets a pass by deleting, skipping or emptying tests.
- [Backlog Readiness Gate](https://www.agensi.io/skills/backlog-readiness-gate-ticket-check-for-coding-agents): rates a ticket before a coding agent builds from it.
- [Guard Change Gate](https://www.agensi.io/skills/guard-change-gate-pr-check-for-ai-agent-rules-and-ci-files): shows which guard files a pull request changes and who approved it.
- [Agent Sandbox Policy](https://www.agensi.io/skills/agent-sandbox-policy-dev-container-check-for-ai-agents): a check and templates for a dev container in which a coding agent runs unattended.

All listings: [agensi.io/creators/radarnik](https://www.agensi.io/creators/radarnik).
