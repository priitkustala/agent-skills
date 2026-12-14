# Requirements: how to check each one, and what to do when one is missing

Read this before the first run in a session. Check each requirement with its one command. When
one is missing, do not guess and do not pass: take the step given, or say the sentence given to
the person and wait; when the review cannot run, report the result given.

`python` below means the system's Python 3 launcher: usually `python3` on macOS and Linux,
`python` or `py -3` on Windows. Try `python3 --version`, `python --version` and (Windows)
`py -3 --version` in that order and use the first that prints `Python 3.10` or later, in every
command of this skill.

## The skill itself

| Requirement | Check (one command) | Good answer | When it is missing |
|---|---|---|---|
| Python 3.10 or later | `python3 --version` (Windows: `py -3 --version`, then `python --version`) | `Python 3.10` or later | Say: "The cross-vendor review needs Python 3.10 or later. Install it (macOS: `brew install python`; Linux: your distribution's `python3` package; Windows: `winget install Python.Python.3.13`; or https://www.python.org/downloads/) and tell me when it is there." The review cannot run: report the result below. |
| git | `git --version` | `git version 2.` and a number | Say: "The cross-vendor review needs git. Install it (macOS: `xcode-select --install`; Linux: your distribution's `git` package; Windows: `winget install Git.Git`) and tell me when it is there." The review cannot run: report the result below. (The runner itself stops with exit 3, `git was not found on PATH`.) |
| The reviewer's tool: `codex` when the producer is `claude`, `claude` when the producer is `codex` | `codex --version` or `claude --version` | a version number | Say: "The cross-vendor review of this change needs <Codex CLI or Claude Code>, the other vendor's tool, installed and signed in. Install it (`npm install -g @openai/codex` or `npm install -g @anthropic-ai/claude-code`, which need Node.js 18 or later, or the tool's own install page) and sign in, then tell me." You may still run the runner: it ends with exit 2, `Status: SKIP`, and the reason, which is the result to report. |
| The reviewer's tool signed in | Codex CLI: `codex login status`. Claude Code: `claude -p "Reply with OK"` (one small request) | Codex: it says you are logged in. Claude Code: it prints `OK` | Say: "<Codex CLI or Claude Code> is installed but not signed in. Please run `codex login` (or run `claude` and type `/login`), then tell me." Do not sign in for the person. The runner, if run anyway, ends as SKIP with the tool's message. |
| A shell | none | | Any shell works: PowerShell, cmd, bash or zsh. Every command is one line. |

A good answer to a sign-in check shows a sign-in only, not remaining usage or that the review's
request will be answered; a failed request ends the run as SKIP.

Not needed: the producer's own tool (only the reviewer's tool runs), the GitHub command line, an
API key, a network service other than the reviewer's tool.

## The result to report when the review cannot run

"cross-vendor review SKIP: <what is missing>; the change is unreviewed by the other vendor."
Record it where the change is tracked, as an open risk, like every SKIP. Never replace it with a
review by the producer's own vendor or by yourself, and never report it as a pass.

## Where the skill is installed

The skill's folder is wherever it was copied, keeping the name `cross-vendor-review`:

- Claude Code: `.claude/skills/cross-vendor-review/` in the repository, or
  `~/.claude/skills/cross-vendor-review/`.
- Codex CLI: `.agents/skills/cross-vendor-review/` in the repository, or
  `~/.agents/skills/cross-vendor-review/`.
- Any other folder, when the script is called by its path.

The runner is `scripts/review_change.py` and the rubric template `assets/rubric-template.md`,
both inside that folder. Give the runner its full or relative path from the folder you run it in.
