# Requirements of the agent rule file skills: install, check, go on without

`python` in these commands means the Python 3 launcher of the system: `python3` on macOS and most
Linux, `python` or `py -3` on Windows. To find which one answers, run `python3 --version`,
`python --version` and `py -3 --version`, and use the first that prints `Python 3.9` or later.
On Windows a `python` or `python3` that only prints a hint about the Microsoft Store is not an
installed Python.

## Needed for the skill itself

| Tool | macOS | Linux | Windows | Check, and a good answer |
|---|---|---|---|---|
| Python 3.9 or later, standard library only | `brew install python` or the download page of python.org | `sudo apt install python3` (or your package manager) | `winget install Python.Python.3.13` | `python --version` prints `Python 3.9` or later |
| Claude Code or Codex CLI, signed in, to use the skill (the two scripts also run without either) | the tool's own install page | the tool's own install page | the tool's own install page | `claude --version` or `codex --version` prints a version, and the tool starts without asking you to sign in |

`brew` is Homebrew; without it, use the tool's own install page. Open a new terminal after an
install, so that the new command is found.

An agent that reads this skill is already running inside Claude Code or Codex CLI, signed in: it has
nothing to check and nothing to install for that row, it never runs a sign-in command and it never
asks for a credential. A person without either tool, or without a sign-in, can still run the two
scripts by themselves: `python "<skill folder>/scripts/scan_repo.py" --repo .` and
`python "<skill folder>/scripts/check_rule_file.py" --repo .`.

Without Python the scripts cannot run. The agent can still read the repository and write a rule
file by hand, but it must say that the scan and the check were not run, and it must not call the
file checked.

## Needed only for the examples or the proof

| Tool | macOS | Linux | Windows | Check, and a good answer |
|---|---|---|---|---|
| Python 3.9 or later | as above | as above | as above | as above |
| A POSIX shell, only to rerun the commands of `docs/proof-report.md` exactly as printed | included | included | Git Bash, which comes with Git for Windows (`winget install Git.Git`) | `bash --version` prints `GNU bash` |

The sample repositories are plain folders; nothing in them is installed or run.

## Needed only for the tests

Python 3.9 or later (check as above). No extra packages, no network, no other tool.
