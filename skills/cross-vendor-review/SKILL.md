---
name: cross-vendor-review
description: Have a model of the OTHER vendor review a finished change (a branch against its base) before it is merged, and write the findings to a file with a PASS, FAIL or SKIP status. Producer Claude Code means reviewer Codex CLI; producer Codex CLI means reviewer Claude Code; the producer never reviews its own change. Use this whenever a change written by Claude Code or Codex is about to be merged, a pull request needs an independent or second-opinion review, someone asks for a cross-check, a cross-vendor or second-vendor review, a "have the other model look at it", or a review record before merge, even when the word vendor is never used. Not for a plain code question, explaining code, or reviewing while the change is still being written.
---

# cross-vendor-review

Made for and used in building [Radarnik](https://radarnik.news), an AI news app written almost entirely by coding agents.

Have the other vendor's model review a finished change, against a rubric, before the merge.
One command does it and writes a findings file whose header says who wrote the change, who
reviewed it, which model the reviewer's tool reported, the two commits, and the status.

## The rule: the producer never reviews its own change

The vendor whose tool wrote the change (the producer) never reviews it. A model reviewing its
own output tends to share the blind spots that produced it, and tends to accept its own
reasoning. A model of another vendor, trained differently, misses different things. So the
reviewer is always the other one:

| Producer (wrote the change) | Reviewer (reads it) |
|---|---|
| `claude` (Claude Code) | `codex` (Codex CLI) |
| `codex` (Codex CLI) | `claude` (Claude Code) |

The runner has no option to name the reviewer. You give the producer; it picks the other.

Who is the producer? The tool that wrote the change. If you are the agent that wrote it, it is
your own tool: in Claude Code, `--producer claude`; in Codex CLI, `--producer codex`. If you
did not write it, read the pull request, the commit trailers or ask the person; do not guess.

## When to run it

- After the producer has finished the change and pushed it: review the pushed head, not a
  working copy still being edited. A review of a moving target reviews nothing.
- Before the merge. Run it again after any new commit on the branch; the findings file names
  the head commit it reviewed.
- Not while the change is being written, and not for a question about code.

## What the reviewer gets, and what it never gets

The prompt holds the rubric, the list of changed files, `git diff <base>...<head>` and the
answer form, and asks the reviewer to change no file. It never holds the producer's own summary,
commit messages or pull request text: a reviewer handed the author's account of the change tends
to check the account, not the code. Do not add the producer's summary to the rubric.

That is what the runner sends; it does not isolate the reviewer's tool. The tool starts in the
repository's folder with its own configuration, instruction files and permissions, and those
decide what else it may read.

## Before the first run: check the requirements

`python` in the commands means the system's Python 3 launcher: usually `python3` on macOS and
Linux, `python` or `py -3` on Windows. Use the first of `python3 --version`, `python --version`,
`py -3 --version` that prints `Python 3.10` or later.

Check each, one command each:

- Python 3.10 or later: the version check above.
- git: `git --version` prints `git version 2.` and a number.
- The reviewer's tool (the other vendor's): `codex --version` or `claude --version` prints a
  version.
- Its sign-in: `codex login status` says logged in; for Claude Code, `claude -p "Reply with OK"`
  prints `OK`.

When one is missing, do not install or sign in for the person and do not guess: say the sentence
for it in `references/requirements.md` and wait. Without Python or git the review cannot run;
without the reviewer's tool or its sign-in the runner ends as SKIP. Either way, report
"cross-vendor review SKIP: <what is missing>; the change is unreviewed by the other vendor" as an
open risk (below), never a pass.

## Steps

1. Fill the rubric once per repository. Copy `assets/rubric-template.md` of this skill's folder
   into the repository (for example `docs/review-rubric.md`) and fill its last section with the
   project's own rules: language and version, error handling, tests, style, what is never
   allowed. Keep the severity section: CRITICAL and SERIOUS block the merge, MINOR does not.
2. Make sure the change is committed and pushed, and fetch it so that both refs exist locally.
3. Run the one command from the repository's folder (or give `--repo`):

   ```
   python <this skill's folder>/scripts/review_change.py --producer <claude or codex> --base <base ref, e.g. origin/main> --head <head ref, e.g. origin/my-branch> --rubric docs/review-rubric.md --out review/findings.md
   ```

   `<this skill's folder>` is where the skill is installed, for example
   `.claude/skills/cross-vendor-review` or `.agents/skills/cross-vendor-review` in the
   repository, or the same under the home folder (`references/requirements.md` lists them).
   Where a skill loader serves this skill in place of a folder on disk, each script arrives as a
   file of its own: save it unchanged and run it with the same options; it needs no other file of
   the skill. Read the reference and asset files as they are handed over, and copy the rubric
   template and the findings form from that text, not from a folder.

   Options: `--reviewer-model <name>` passes a model name to the reviewer's tool (without it,
   the tool's default model is used); `--timeout <seconds>` (default 600); `--log <file>`
   (default: the findings file with the ending `.log`). The folder of `--out` must exist (make it
   first, for example `mkdir review`). The run also keeps the tool's raw output beside the log,
   under the log's name with its ending (`.log` by default) replaced by `.stdout.txt` and
   `.stderr.txt`: `findings.stdout.txt` and `findings.stderr.txt` beside `findings.log`.
4. Read the exit code and the findings file (below), and report the status, the reviewer, the
   model and each CRITICAL or SERIOUS finding with its file and line.

## Reading the result

| Exit | Status | Meaning | What to do |
|---|---|---|---|
| 0 | PASS | Verdict PASS and no CRITICAL or SERIOUS finding. MINOR findings may be listed. | The review does not block the merge. |
| 1 | FAIL | Verdict FAIL, or any CRITICAL or SERIOUS finding, whatever the verdict line says. | Fix the findings (the producer may fix them), push, and run the review again on the new head. |
| 2 | SKIP | The review did not complete. The `Reason:` line says why: the reviewer's tool is not on PATH, it exited non-zero (not signed in, limit reached, any error) or timed out; it printed an error line or its reply does not say the run succeeded; its reply is not exactly in the answer form (a finding or verdict in another presentation, a FINDING line that cannot be read, no VERDICT line or more than one, or a line repeated from the prompt); the diff is empty, not UTF-8, or over 400,000 characters. | Record it as an open risk (below). Fix the cause and run again if you can. |
| 3 | (none) | A bad command, input or target, or a git error, found before the reviewer starts: a wrong option, an unknown ref, not a repository, a rubric that is missing, empty or not UTF-8, a findings file or log that is a folder or cannot be written, two of the files being the same file. No file is written; an older findings file at the path is left as it was, and the error line says so. A write that fails after the reviewer ran is exit 3 too. | Fix the command (or the cause the error line names). |

The `Model:` line is the model the reviewer's tool itself reported in its own metadata (the
Codex CLI banner on standard error, the `modelUsage` keys of Claude Code's JSON reply), never a
name in the answer text. When the tool did not report one it says `not reported by the tool`;
the runner never writes a name it was given or guessed.

## A SKIP is an open risk, never a pass

- Record a SKIP as an open risk on the change: "cross-vendor review SKIP: <reason>; the change
  is unreviewed by the other vendor". Put it where the change is tracked (the pull request,
  the ticket, the merge note).
- Never replace it with a review by the producer's own vendor, not by another model of the same
  vendor, not by "reviewing it yourself", not by any other stand-in. A same-vendor review is
  the thing this skill exists to avoid; calling it a cross-vendor review would be false.
- Never treat a SKIP as a PASS. Whether to merge with an open risk is the decision of the
  person who owns the merge, not of the agent.
- `CVR_REVIEWER_COMMAND` is a test hook that replaces the reviewer's tool with a stub. Never
  set it in a real review; a run with it is not a cross-vendor review (the runner warns, and
  the `Command:` line shows what ran).

## Where the reviewer runs

On your own machine, through the vendors' own command-line tools, under your own sign-ins: no
vendor web interface, no API key, no CI. The reviewer's tool must be installed, on PATH and
signed in (the producer's own tool is not started):

- Claude Code: install it, run `claude` once and sign in (`/login`). The runner starts
  `claude -p --output-format json --no-session-persistence --tools ""` with the prompt on
  standard input, asking for no tools.
- Codex CLI: install it and run `codex login`. The runner starts `codex exec -` with the prompt
  on standard input, in the repository's folder.

On Windows both tools are `.cmd` files; the runner finds them with the PATH and starts them by
full path. The exact commands are one block at the top of `scripts/review_change.py`; adjust
them there if your version's options differ. A tool that runs out of its usage limit exits
non-zero: that is a SKIP with the tool's message as the reason.

## Files

- `scripts/review_change.py`: the runner (Python 3.10 or later, standard library only; the
  test suite was run on Windows 11 with Python 3.13.0).
- `references/requirements.md`: how to check each requirement, what to say when one is
  missing, and where the skill can be installed.
- `assets/rubric-template.md`: the rubric to copy and fill.
- `assets/findings-form.md`: the form of the findings file and the status rules.

## More from Radarnik

A note for the reader, not a step of this skill. Paid companion skills on Agensi:

- [Test Integrity Gate](https://www.agensi.io/skills/test-integrity-gate-catch-skipped-or-deleted-tests): catches an agent that gets a pass by deleting, skipping or emptying tests.
- [Backlog Readiness Gate](https://www.agensi.io/skills/backlog-readiness-gate-ticket-check-for-coding-agents): rates a ticket before a coding agent builds from it.
- [Guard Change Gate](https://www.agensi.io/skills/guard-change-gate-pr-check-for-ai-agent-rules-and-ci-files): shows which guard files a pull request changes and who approved it.
- [Agent Sandbox Policy](https://www.agensi.io/skills/agent-sandbox-policy-dev-container-check-for-ai-agents): a check and templates for a dev container in which a coding agent runs unattended.

All listings: [agensi.io/creators/radarnik](https://www.agensi.io/creators/radarnik).
