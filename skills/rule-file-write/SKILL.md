---
name: rule-file-write
description: Write or update the rule file for coding agents in a repository, AGENTS.md at the root, with CLAUDE.md as a one-line pointer to it, so that Claude Code and Codex CLI follow the same rules. Every build, test and run command in it is taken from the repository itself (package.json scripts, Makefile targets, CI steps), never invented. An existing rule file is never overwritten; the skill proposes the changes and keeps the owner's rules word for word. Use it when someone asks to write, create, set up, generate, update or refresh AGENTS.md or CLAUDE.md, "agent rules", "rules for Claude or Codex", "instructions for the coding agent", or to move rules from CLAUDE.md into AGENTS.md. Not for a README or other documentation, not for enforcing rules in CI, and not for writing Cursor or Copilot rule files.
---

# rule-file-write

Made for and used in building [Radarnik](https://radarnik.news), an AI news app written almost entirely by coding agents.

Writes AGENTS.md, the one rule file that both Claude Code and Codex CLI follow, from evidence the
repository holds. Codex CLI reads AGENTS.md by itself; Claude Code reads CLAUDE.md, so CLAUDE.md
holds one sentence and the import line `@AGENTS.md`, which makes Claude Code read AGENTS.md too.

## Before you run a command

This skill works from any folder; its scripts are called by their path. The usual places are
`.claude/skills/rule-file-write` (in the repository) or `~/.claude/skills/rule-file-write` for
Claude Code, and `.agents/skills/rule-file-write` or `~/.agents/skills/rule-file-write` for Codex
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
| Python 3.9 or later (both scripts) | `python --version` | Say: "I need Python 3.9 or later to scan the repository and check the rule file. Please install it; until then I can only draft the file by hand." If you go on, write only commands you can quote from a file you opened, and report **scan not run, check not run**. Never call the file checked. |
| The two scripts | `python "<skill folder>/scripts/scan_repo.py" --help` and `python "<skill folder>/scripts/check_rule_file.py" --help` each print a usage line | If either does not, say: "The rule-file-write folder is incomplete. Please copy the whole folder again." Report **scan not run** or **check not run**, whichever script is missing. |
| Claude Code or Codex CLI, signed in | Nothing to check: you are running in one | Never run a sign-in command and never ask for a credential. |

## Steps

1. **Scan.** From the repository root:

   ```
   python "<skill folder>/scripts/scan_repo.py" --repo .
   ```

   It prints one JSON document: manifests (package.json scripts, Makefile targets, other
   manifests by name), CI files and the run lines in them, test folders, lint and format
   settings, lockfiles, code owners files, and the rule files already there with their sizes.
   It reads files only. If `files_skipped` is above 0, say that the repository was larger than
   the scan reads and that some evidence may be missing.

2. **Look for existing rules.** If `rule_files` lists AGENTS.md or CLAUDE.md, go to "When a rule
   file exists" below. Rule files of other tools (`.cursorrules`, `.cursor/rules/`,
   `.github/copilot-instructions.md`, files under `.claude/`) are named in your answer; you do not
   write, change or delete them. With the person's yes, rules from them can be copied into
   AGENTS.md word for word.

3. **Write AGENTS.md** from `assets/AGENTS.template.md`, part by part. The three filled examples
   in `assets/examples/` show the result for a Python service, a Node web application and a
   repository with two packages.
   - **What this repository is**: one or two sentences from the README and the folders.
   - **Build, test, run**: a table of task, command, where the command was found. Take each
     command from the scan: a package.json script as `npm run NAME` (`npm test` for `test`), a
     Makefile target as `make NAME`, a CI run line as it stands. The third column names the file
     and the script, target or step. **No invented command**: if the scan shows no test command,
     leave the row out and write under "Done when" that no test command was found. Do not add
     `pytest`, `npm test` or anything else because the language usually has it.
   - **Protected areas**: AGENTS.md and CLAUDE.md themselves, the CI workflow files, the code
     owners file, the lockfiles, the lint and test settings, and files that hold secrets or their
     configuration. Name only paths the scan found; describe the rest in words.
   - **Local conventions**: only what the repository shows (folders, the language version in a
     manifest, the style settings). Leave the part with one line if there is nothing to say.
   - **Done when**: the commands from the table that must pass before work is called done.
   - **Starting a session**: read this file and the README, run the install and test commands,
     note failures that were there before.
   - **Where the rest lives**: the README and the main settings files.
   Paths in code marks must exist in the repository, with the same case. Never write a secret,
   a token, a password or an absolute path of one machine.

4. **Write CLAUDE.md** as `assets/CLAUDE.pointer.md` holds it: one sentence saying the rules are
   in AGENTS.md, and the line `@AGENTS.md` on its own. Nothing else goes into CLAUDE.md.

5. **Check** and fix until the check exits 0:

   ```
   python "<skill folder>/scripts/check_rule_file.py" --repo .
   ```

   Exit 0 is clean, 1 lists findings (`KIND FILE:LINE DETAIL`), 2 is a usage error. Lines that
   start with `note:` (a command the check cannot read, a file above 32 KB) do not change the
   exit code; report them. Report the exit code and the last line as they are.

## When a rule file exists

Never overwrite it. Run the scan and the check, then show the person what you would change and
why, part by part: the parts you would add, the commands you would add with where each was found,
and any finding of the check. Give each part its own reason in one sentence: what an agent gets
wrong without it. A list of what each part contains is not a reason. Keep every rule the owner wrote word for word: you may move a rule
under a heading, never reword or drop it. Write only after the person says yes, then run the
check again.

When CLAUDE.md holds rules of its own (and AGENTS.md is missing or shorter), propose to move
those rules into AGENTS.md word for word and to make CLAUDE.md the pointer. Until the person
agrees, change neither file.

## What this skill does not do

- It does not run any command of the repository, and makes no network call.
- It does not enforce the rules: nothing stops an agent from breaking them. Enforcement in CI is
  a separate piece of work.
- It writes no rule file for other tools (Cursor, Copilot); it only names them.
- It writes one rule file at the root. A monorepo with a rule file per package is not covered.
- A command it lists is backed by a file in the repository; that does not prove the command
  works. The scripts never run it.

## More from Radarnik

A note for the reader, not a step of this skill. Paid companion skills on Agensi:

- [Test Integrity Gate](https://www.agensi.io/skills/test-integrity-gate-catch-skipped-or-deleted-tests): catches an agent that gets a pass by deleting, skipping or emptying tests.
- [Backlog Readiness Gate](https://www.agensi.io/skills/backlog-readiness-gate-ticket-check-for-coding-agents): rates a ticket before a coding agent builds from it.
- [Guard Change Gate](https://www.agensi.io/skills/guard-change-gate-pr-check-for-ai-agent-rules-and-ci-files): shows which guard files a pull request changes and who approved it.
- [Agent Sandbox Policy](https://www.agensi.io/skills/agent-sandbox-policy-dev-container-check-for-ai-agents): a check and templates for a dev container in which a coding agent runs unattended.

All listings: [agensi.io/creators/radarnik](https://www.agensi.io/creators/radarnik).
