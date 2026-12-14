# Agent skills by Radarnik

Free skills for Claude Code and Codex CLI, made while building [Radarnik](https://radarnik.news), an AI news app, almost entirely with coding
agents. Each skill is a folder with a `SKILL.md`; the scripts need Python 3.9 or later and no extra
packages.

| Skill | What it does |
|---|---|
| [`cross-vendor-review`](skills/cross-vendor-review) | Has the other vendor's model review a finished change before the merge: Codex CLI reviews what Claude Code wrote, Claude Code reviews what Codex CLI wrote. The findings go to a file marked PASS, FAIL or SKIP. |
| [`rule-file-write`](skills/rule-file-write) | Writes one `AGENTS.md` rule file that Claude Code and Codex CLI both follow, with every command taken from the repository, and `CLAUDE.md` as a one-line pointer to it. It never overwrites an existing rule file without your yes. |
| [`rule-file-check`](skills/rule-file-check) | Checks an existing rule file against the repository: missing parts, commands with no evidence, paths that do not exist, secret-like strings, machine paths. It changes nothing unless asked. |

## Install

With the skills command line tool:

```
npx skills add priitkustala/agent-skills
```

Or copy a skill folder by hand into your project's `.claude/skills/` (Claude Code) or
`.agents/skills/` (Codex CLI). Name the skill when you want it, for example: "Use the
cross-vendor-review skill on this branch."

Each skill's `references/requirements.md` says what it needs and how to go on without it.

## More from the same work

Four paid skills from the same project are on Agensi:

- [Test Integrity Gate](https://www.agensi.io/skills/test-integrity-gate-catch-skipped-or-deleted-tests): catches an agent that gets a pass by deleting, skipping or emptying tests.
- [Backlog Readiness Gate](https://www.agensi.io/skills/backlog-readiness-gate-ticket-check-for-coding-agents): rates a ticket before a coding agent builds from it, so thin tickets are held back.
- [Guard Change Gate](https://www.agensi.io/skills/guard-change-gate-pr-check-for-ai-agent-rules-and-ci-files): shows which guard files (agent rules, hooks, CI workflows) a pull request changes and whether someone other than its author approved it.
- [Agent Sandbox Policy](https://www.agensi.io/skills/agent-sandbox-policy-dev-container-check-for-ai-agents): a check and templates for a dev container in which a coding agent runs unattended.

All listings: [agensi.io/creators/radarnik](https://www.agensi.io/creators/radarnik).

## Licence

MIT, see [LICENSE](LICENSE).
