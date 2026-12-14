#!/usr/bin/env python3
"""Have the other vendor's model review a change, and write the findings to a file.

    python review_change.py --producer <claude|codex> --base <ref> --head <ref>
        --rubric <file> --out <findings file> [--repo <path>] [--reviewer-model <name>]
        [--timeout <seconds>] [--log <file>]

The producer is the vendor whose tool wrote the change. The reviewer is always the other one:
producer claude means reviewer codex, producer codex means reviewer claude. There is no option
to name the reviewer and no path on which the producer's own vendor reviews.

The reviewer gets, on standard input: the rubric, the list of changed files, the output of
git diff <base>...<head> and the answer form. Nothing else (no summary from the producer).

Exit codes: 0 PASS and 1 FAIL (a completed review), 2 SKIP (the review did not complete; the
reason is in the findings file), 3 a bad command, input or target, or a git error (checked
before the reviewer starts; one error line, no file is written).

The reply is read in one way only, the answer form, exactly (see read_answer). A reply in any
other form, any error signal of the tool, or an envelope field of the wrong type or value is a
SKIP with the reason, never a PASS.

Standard library only. Python 3.10 or later (the test suite was run on Python 3.13.0).
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import unicodedata
from collections import namedtuple
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------------------------
# Reviewer commands: one entry per vendor. Adjust here if your tool's options differ.
# The prompt always goes in on standard input. "model_option" is added with the name given by
# --reviewer-model; without that option the tool's own default model is used.
# Read from the tools' help on 2026-12-09.
REVIEWER_COMMANDS = {
    # Claude Code, non-interactive. --tools "" gives the reviewer no tools: it reads the prompt
    # only. The reply is one JSON object: the review in "result", the model(s) in "modelUsage".
    "claude": {
        "command": ["claude", "-p", "--output-format", "json", "--no-session-persistence",
                    "--tools", ""],
        "model_option": "--model",
    },
    # Codex CLI, non-interactive; "-" reads the prompt from standard input. It prints a banner
    # with a "model:" line, then the review.
    "codex": {
        "command": ["codex", "exec", "-"],
        "model_option": "-m",
    },
}
# ---------------------------------------------------------------------------------------------

OTHER_VENDOR = {"claude": "codex", "codex": "claude"}
DIFF_LIMIT = 400_000  # characters; a longer diff is a SKIP, never a partial review
DEFAULT_TIMEOUT = 600  # seconds
MAX_TIMEOUT = 86_400  # seconds (one day)
TEST_HOOK = "CVR_REVIEWER_COMMAND"  # tests only: a JSON list that replaces the whole command
NOT_REPORTED = "not reported by the tool"
BLOCKING = ("CRITICAL", "SERIOUS")

EXIT_PASS, EXIT_FAIL, EXIT_SKIP, EXIT_ERROR = 0, 1, 2, 3
MIN_PYTHON = (3, 10)

# The answer form, read exactly (read_answer). A word of the form anywhere in a line (finding or
# verdict in any case; CRITICAL, SERIOUS, MINOR, PASS or FAIL in capitals, after compatibility
# normalisation, so full-width letters count) makes the line one the runner must read in full.
FORM_WORD_RE = re.compile(r"(?<![A-Za-z])(?:(?i:findings?|verdicts?)|CRITICAL|SERIOUS|MINOR|"
                          r"PASS(?:ED|ES)?|FAIL(?:ED|S)?)(?![A-Za-z])")
FINDING_PREFIX = "FINDING:"
FINDING_HEAD_RE = re.compile(r"FINDING: (CRITICAL|SERIOUS|MINOR) (.*)")
# What follows "<file>:": a line number from 1 (no leading zero, at most 9 digits) or a range of
# two, then a space and the sentence.
LOCATION_RE = re.compile(r"([1-9][0-9]{0,8})(?:-([1-9][0-9]{0,8}))?(?: (.*))?")
VERDICT_LINES = {"VERDICT: PASS": "PASS", "VERDICT: FAIL": "FAIL"}
# An error line: ERROR, FATAL or PANIC in capitals, or error:, fatal:, panic: in any case, at the
# start of a line, after an optional [time stamp].
ERROR_LINE_RE = re.compile(r"(?:\[[^\]\n]*\]\s*)?(?:(?:ERROR|FATAL|PANIC)(?![A-Za-z])|"
                           r"(?i:error|fatal|panic)\s*:)")
# Characters that are never read: controls (tab and line feed aside), invisible format
# characters, and line or paragraph separators.
ODD_CATEGORIES = ("Cc", "Cf", "Zl", "Zp")
MODEL_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@+\[\]-]{0,199}")
DASH_LINE_RE = re.compile(r"-{4,}")
BANNER_SETTING_RE = re.compile(r"[A-Za-z][A-Za-z ]*:(?: .*)?")
# Claude Code's JSON object of a successful run: these fields must have exactly these values
# (and types), and these optional fields, when present, one of the listed values.
CLAUDE_SUCCESS = {"type": "result", "subtype": "success", "is_error": False}
CLAUDE_SUCCESS_IF_PRESENT = {"terminal_reason": ("completed",), "stop_reason": ("end_turn",),
                             "error": (None,), "errors": (None, []),
                             "api_error_status": (None,)}

ANSWER_FORM = """\
Answer in this form, and only this form is read:

- One line per finding, at the start of the line, in the form  FINDING: <severity> <file>:<line> <one sentence>
  where <severity> is one of the words CRITICAL, SERIOUS or MINOR, <file> is the path as the
  diff shows it, and <line> is the line number in the new version of that file.
- No FINDING line when you find nothing.
- Last, one line on its own: the word VERDICT, a colon, a space, and then PASS or FAIL.
  FAIL when there is any CRITICAL or SERIOUS finding.
"""


class RunError(Exception):
    """A bad command, input or target, or a git error: exit 3, no findings file written."""

    def __init__(self, message, about_out=False):
        super().__init__(message)
        self.about_out = about_out  # the findings file's path is itself the problem


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Reported by main() like every other exit-3 cause: one line, the older-file warning.
        raise RunError(f"{message} (the options: --help)")


def parse_args(argv):
    parser = Parser(prog="review_change.py", allow_abbrev=False,
                    description="Have the other vendor's model review a change.")
    parser.add_argument("--producer", required=True, choices=sorted(OTHER_VENDOR),
                        help="the vendor whose tool wrote the change")
    parser.add_argument("--base", required=True, help="the ref the change is compared with")
    parser.add_argument("--head", required=True, help="the ref of the change")
    parser.add_argument("--rubric", required=True, help="the filled rubric file")
    parser.add_argument("--out", required=True, help="the findings file to write")
    parser.add_argument("--repo", default=".", help="the repository (default: current folder)")
    parser.add_argument("--reviewer-model", help="a model name passed to the reviewer's tool")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                        help=f"seconds before the review is given up (default {DEFAULT_TIMEOUT})")
    parser.add_argument("--log", help="the run log (default: the findings file with .log)")
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= MAX_TIMEOUT:
        parser.error(f"--timeout must be a whole number of seconds from 1 to {MAX_TIMEOUT}")
    for option, value in (("--base", args.base), ("--head", args.head)):
        if not value.strip() or value.startswith("-"):
            parser.error(f"{option} must name a ref; it is empty or starts with '-': {value!r}")
    if args.reviewer_model is not None and not MODEL_NAME_RE.fullmatch(args.reviewer_model):
        parser.error("--reviewer-model must be a model name (letters, digits and ._:/@+-, no "
                     f"space, not starting with '-'): {args.reviewer_model!r}")
    return args


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def show_command(command):
    """The command as a readable line: empty or spaced arguments in double quotes."""
    return " ".join(f'"{a}"' if a == "" or any(c.isspace() for c in a) else a for a in command)


# --- git ---------------------------------------------------------------------------------------

def git(repo, *args, raw=False):
    exe = shutil.which("git")
    if exe is None:
        raise RunError("git was not found on PATH")
    done = subprocess.run([exe, "-C", str(repo), "-c", "core.quotepath=false", *args],
                          capture_output=True)
    if done.returncode != 0:
        detail = done.stderr.decode("utf-8", "replace").strip()
        raise RunError(f"git {' '.join(args)} failed: {detail}")
    return done.stdout if raw else done.stdout.decode("utf-8", "replace")


def read_change(repo, base, head):
    """Return (top folder, base hash, head hash, changed files bytes, diff bytes)."""
    try:
        top = git(repo, "rev-parse", "--show-toplevel").strip()
    except RunError as error:
        raise RunError(f"{repo} is not a git repository ({error})") from error
    hashes = []
    for ref in (base, head):
        try:
            hashes.append(git(top, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").strip())
        except RunError as error:
            raise RunError(f"unknown ref: {ref} (no commit of that name in {top})") from error
    span = f"{hashes[0]}...{hashes[1]}"
    files = git(top, "diff", "--name-only", span, "--", raw=True)
    diff = git(top, "diff", "--no-color", "--no-ext-diff", span, "--", raw=True)
    return top, hashes[0], hashes[1], files, diff


# --- prompt and reviewer -----------------------------------------------------------------------

def build_prompt(rubric, base, head, files, diff):
    listed = "\n".join(f"- {name}" for name in files)
    return (
        "You review a code change before it is merged. Another tool wrote it. Review only the "
        "change below, against the rubric. Do not change any file.\n\n"
        f"## Rubric\n\n{rubric.strip()}\n\n"
        f"## Changed files\n\n{listed}\n\n"
        f"## Diff (git diff {base}...{head})\n\n{diff}\n"
        f"## How to answer\n\n{ANSWER_FORM}"
    )


def read_hook():
    """The test hook's command, or None when it is not set. A bad value is exit 3."""
    hook = os.environ.get(TEST_HOOK)
    if not hook:
        return None
    try:
        command = json.loads(hook)
    except ValueError as error:
        raise RunError(f"{TEST_HOOK} is not a JSON list of strings ({error})") from error
    if not (isinstance(command, list) and command and all(isinstance(a, str) for a in command)
            and command[0].strip()):
        raise RunError(f"{TEST_HOOK} is not a JSON list of strings with a program first")
    print(f"warning: {TEST_HOOK} is set; the test hook replaces the reviewer's tool. "
          "A run with it is not a cross-vendor review.", file=sys.stderr)
    return command


def reviewer_command(reviewer, model, hook):
    """Return (command, test hook used). The command's first item is a name or a path."""
    if hook:
        return list(hook), True
    entry = REVIEWER_COMMANDS[reviewer]
    command = list(entry["command"])
    if model:
        command += [entry["model_option"], model]
    return command, False


def system_folder():
    """The Windows system folder as the system reports it (SystemRoot in the environment can be
    wrong or missing)."""
    import ctypes
    buffer = ctypes.create_unicode_buffer(1024)
    length = ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer))
    if not 0 < length < len(buffer):
        raise OSError("the Windows system folder could not be read")
    return buffer.value


def stop_tree(pid):
    """Stop the process pid and every process it started; raise OSError when that fails."""
    if os.name == "nt":
        system = system_folder()
        root = os.path.dirname(system)  # taskkill needs a right SystemRoot to load its modules
        done = subprocess.run([os.path.join(system, "taskkill.exe"), "/F", "/T", "/PID", str(pid)],
                              capture_output=True, timeout=60,
                              env=dict(os.environ, SystemRoot=root, windir=root))
        if done.returncode != 0:
            detail = first_line(done.stderr.decode("utf-8", "replace"),
                                done.stdout.decode("utf-8", "replace"))
            raise OSError(f"taskkill exited with code {done.returncode}: {detail}")
    else:
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass  # the group is gone already


def kill_tree(proc):
    """Stop the tool and every process it started (a Windows .cmd shim starts node). Return None,
    or why the processes the tool started may still run."""
    problem = None
    try:
        stop_tree(proc.pid)
    except (OSError, subprocess.SubprocessError) as error:
        problem = str(error) or type(error).__name__
    try:
        proc.kill()
    except OSError:
        pass
    return problem


def run_tool(command, prompt, timeout, cwd):
    """Start the tool once. Return (outcome, exit code, stdout bytes, stderr bytes); outcome is
    'done', 'not started: <reason>', or 'timeout' followed by why the processes the tool
    started may still run, if they could not be stopped."""
    extra = {} if os.name == "nt" else {"start_new_session": True}
    try:
        proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, cwd=cwd, **extra)
    except OSError as error:
        return f"not started: the tool could not be started ({error})", None, b"", b""
    try:
        out, err = proc.communicate(prompt.encode("utf-8"), timeout=timeout)
        outcome = "done"
    except subprocess.TimeoutExpired:
        problem = kill_tree(proc)
        try:
            out, err = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            out, err = b"", b""
        outcome = "timeout" + (f"; the processes it started could not be stopped ({problem}) "
                               "and may still run" if problem else "")
    return outcome, proc.returncode, out or b"", err or b""


# --- reading the reply -------------------------------------------------------------------------

def quoted(line):
    line = line.strip()
    return f"'{line[:200]}...'" if len(line) > 200 else f"'{line}'"


def has_form_word(text):
    return FORM_WORD_RE.search(unicodedata.normalize("NFKC", text)) is not None


def odd_character(text):
    """The first character that is never read, or None."""
    return next((c for c in text
                 if c not in "\n\t" and unicodedata.category(c) in ODD_CATEGORIES), None)


def without_echo(text, prompt):
    """Remove the prompt where the tool echoes it whole, so that the rubric and the answer form
    are never read as the reviewer's answer. Line ends are made line feeds first."""
    text, prompt = text.replace("\r\n", "\n"), prompt.replace("\r\n", "\n")
    for echo in (prompt, prompt.strip()):
        if echo and echo in text:
            text = text.replace(echo, "")
    return text


def read_finding(line, files):
    """Return (finding, None) or (None, why the FINDING line cannot be read). The file must be
    one of the changed files exactly as the prompt lists them, and only one."""
    head = FINDING_HEAD_RE.fullmatch(line)
    if not head:
        return None, "it does not go on with a severity (CRITICAL, SERIOUS or MINOR) and a space"
    severity, rest = head.groups()
    names = [name for name in files if rest.startswith(name + ":")]
    if not names:
        return None, "its file is not one of the changed files as the prompt lists them"
    if len(names) > 1:
        return None, "its location fits more than one of the changed files"
    name = names[0]
    where = LOCATION_RE.fullmatch(rest[len(name) + 1:])
    if not where:
        return None, ("its line is not a line number from 1 to 999999999, or a range of two, "
                      "followed by a space")
    first, last, sentence = where.groups()
    if last is not None and int(last) < int(first):
        return None, "its range ends before it starts"
    sentence = (sentence or "").strip()
    if not sentence:
        return None, "it has no sentence after the location"
    if has_form_word(sentence):
        return None, "its sentence holds a word of the answer form"
    return (severity, name, first + (f"-{last}" if last else ""), sentence), None


def read_answer(text, prompt, files):
    """Return (findings, verdict, problem). problem is None, or why the reply cannot be read as a
    review; then the review is a SKIP.

    Every line of the answer (spaces around it aside) is one of:
      FINDING: <CRITICAL|SERIOUS|MINOR> <file>:<line> <sentence>   (read_finding)
      VERDICT: PASS  or  VERDICT: FAIL   (exactly one, after every FINDING line)
      a line without a word of the form and without an error mark, which is not read.
    Anything else is refused here, by this one rule, with the line quoted."""
    text = without_echo(text, prompt)
    odd = odd_character(text)
    if odd is not None:
        return [], None, (f"the reply holds a control or invisible character (U+{ord(odd):04X}); "
                          "it is not read")
    prompt_lines = {line.strip() for line in prompt.replace("\r\n", "\n").split("\n")
                    if line.strip()}
    findings, verdicts = [], []
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue
        if ERROR_LINE_RE.match(line):
            return [], None, f"the reply has an error line: {quoted(line)}"
        verdict = VERDICT_LINES.get(line)
        is_finding = line.startswith(FINDING_PREFIX)
        if not (verdict or is_finding or has_form_word(line)):
            continue
        if line in prompt_lines:
            return [], None, (f"the reply repeats a line of the prompt: {quoted(line)}; the tool "
                              "echoed the prompt in part, so the answer cannot be told from the echo")
        if verdict:
            verdicts.append(verdict)
            continue
        if not is_finding:
            return [], None, f"the reply has a line that is not in the answer form: {quoted(line)}"
        if verdicts:
            return [], None, f"the reply has a FINDING line after its VERDICT line: {quoted(line)}"
        finding, why = read_finding(line, files)
        if why:
            return [], None, (f"the reply has a FINDING line that cannot be read ({why}): "
                              f"{quoted(line)}")
        findings.append(finding)
    if not verdicts:
        return findings, None, "the reply has no VERDICT line"
    if len(verdicts) > 1:
        return findings, None, "the reply has more than one VERDICT line"
    return findings, verdicts[0], None


def error_line(stderr, prompt):
    """The first error line on standard error outside a whole echo of the prompt, or None."""
    for raw in without_echo(stderr, prompt).split("\n"):
        if ERROR_LINE_RE.match(raw.strip()):
            return raw.strip()
    return None


def strict_json(text):
    """json.loads that refuses a duplicate key at any depth and the constants NaN and
    Infinity."""
    def pairs(items):
        seen = set()
        for key, _ in items:
            if key in seen:
                raise ValueError(f"duplicate key {key!r}")
            seen.add(key)
        return dict(items)

    def constant(name):
        raise ValueError(f"{name} is not a JSON value")

    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)


def same(value, wanted):
    return type(value) is type(wanted) and value == wanted


def read_claude(stdout):
    """Return (answer text, model, problem) from Claude Code's reply: standard output must be
    exactly one JSON object of --output-format json, without duplicate keys, that says the run
    succeeded (CLAUDE_SUCCESS, CLAUDE_SUCCESS_IF_PRESENT) and holds a result text."""
    try:
        data, why = strict_json(stdout), "not an object"
    except (ValueError, RecursionError) as error:
        data, why = None, str(error)[:200]
    if not isinstance(data, dict):
        return "", NOT_REPORTED, ("the reply of claude is not the JSON object of --output-format "
                                  f"json ({why})")
    model = NOT_REPORTED
    if "modelUsage" in data:
        usage = data["modelUsage"]
        if not isinstance(usage, dict):
            return "", NOT_REPORTED, ("the JSON reply of claude has a modelUsage that is not an "
                                      "object")
        if usage and all(MODEL_NAME_RE.fullmatch(name) for name in usage):
            model = ", ".join(usage)
    checks = [(key, (wanted,), True) for key, wanted in CLAUDE_SUCCESS.items()]
    checks += [(key, allowed, False) for key, allowed in CLAUDE_SUCCESS_IF_PRESENT.items()]
    for key, allowed, required in checks:
        if (key in data or required) and not any(same(data.get(key, ...), a) for a in allowed):
            shown = repr(data[key])[:100] if key in data else "missing"
            details = [data.get(k) for k in ("error", "message", "result")]
            detail = next((d.strip().splitlines()[0][:200] for d in details
                           if isinstance(d, str) and d.strip()), None)
            return "", model, (f"the reply of claude does not say the run succeeded ({key}: "
                               f"{shown})" + (f": {detail}" if detail else ""))
    text = data.get("result")
    if not isinstance(text, str):
        return "", model, "the JSON reply of claude has no result text"
    return text, model, None


def codex_banner_model(stderr):
    """The model from Codex CLI's banner, or NOT_REPORTED. The banner is recognised only in this
    form, at the start of standard error: a line starting "OpenAI Codex", a line of dashes,
    lines "<setting>: <value>", a line of dashes. It must hold exactly one "model:" line with a
    plain model name. Answer text and the echo are never read for the model."""
    lines = [line.strip() for line in stderr.replace("\r\n", "\n").split("\n") if line.strip()]
    if len(lines) < 3 or not lines[0].startswith("OpenAI Codex") or \
            not DASH_LINE_RE.fullmatch(lines[1]):
        return NOT_REPORTED
    end = next((i for i in range(2, len(lines)) if DASH_LINE_RE.fullmatch(lines[i])), None)
    if end is None:
        return NOT_REPORTED
    block = lines[2:end]
    if not all(BANNER_SETTING_RE.fullmatch(line) for line in block):
        return NOT_REPORTED
    models = [line[len("model:"):].strip() for line in block if line.startswith("model:")]
    if len(models) != 1 or not MODEL_NAME_RE.fullmatch(models[0]):
        return NOT_REPORTED
    return models[0]


Reply = namedtuple("Reply", "text findings verdict model problem")


def read_reply(reviewer, out_bytes, err_bytes, prompt, files):
    """Read the output of a tool that exited 0. problem is None only when every check passed:
    standard output is UTF-8, no error line on standard error, the envelope (claude) says the
    run succeeded, and the answer is in the answer form."""
    stderr = err_bytes.decode("utf-8", "replace")
    try:
        stdout = out_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        model = codex_banner_model(stderr) if reviewer == "codex" else NOT_REPORTED
        return Reply(out_bytes.decode("utf-8", "replace"), [], None, model,
                     f"the reply on standard output is not UTF-8 text (byte {error.start})")
    if reviewer == "claude":
        text, model, problem = read_claude(stdout)
    else:
        text, model, problem = stdout, codex_banner_model(stderr), None
    line = error_line(stderr, prompt)
    if line is not None:
        problem = f"the reviewer's tool printed an error line on standard error: {quoted(line)}"
    findings, verdict = [], None
    if problem is None:
        findings, verdict, problem = read_answer(text, prompt, files)
    if problem == "the reply has no VERDICT line" and reviewer == "codex":
        last = [line.strip() for line in stderr.splitlines() if line.strip()]
        if last:
            problem += f" (last line of standard error: {quoted(last[-1])})"
    return Reply(text, findings, verdict, model, problem)


def first_line(*texts):
    for text in texts:
        for line in text.splitlines():
            if line.strip():
                return line.strip()[:200]
    return "no message"


# --- the findings file and the log -------------------------------------------------------------

def fenced(text):
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}\n{text.rstrip()}\n{fence}"


def write_findings(path, info, status, reason, findings, reply_blocks):
    info = {key: " ".join(str(value).split()) for key, value in info.items()}
    reason = " ".join(str(reason).split())
    lines = [
        "# Cross-vendor review",
        "",
        f"Producer: {info['producer']}",
        f"Reviewer: {info['reviewer']}",
        f"Model: {info['model']}",
        f"Base: {info['base']}",
        f"Head: {info['head']}",
        f"Status: {status}",
    ]
    if status == "SKIP":
        lines.append(f"Reason: {reason}")
    lines += [f"Reviewed at: {info['at']}", f"Command: {info['command']}", "", "## Findings", ""]
    if findings:
        lines += [f"- {sev} {name}:{number} {sentence}".rstrip()
                  for sev, name, number, sentence in findings]
    elif status == "SKIP":
        lines.append("None: the review did not complete.")
    else:
        lines.append("None.")
    lines += ["", "## Reviewer's reply", ""]
    blocks = [(title, text) for title, text in reply_blocks if text.strip()]
    if not blocks:
        lines.append("No reply.")
    for title, text in blocks:
        if title:
            lines += [f"### {title}", ""]
        lines += [fenced(text), ""]
    Path(path).write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")


def write_log(path, entries):
    text = "".join("\t".join(entry) + "\n" for entry in entries)
    Path(path).write_text(text, encoding="utf-8", newline="\n")


# --- checks before the run --------------------------------------------------------------------

def read_rubric(name):
    path = Path(name)
    if not path.exists():
        raise RunError(f"rubric file not found: {name}")
    if path.is_dir():
        raise RunError(f"the rubric is a folder, not a file: {name}")
    try:
        data = path.read_bytes()
    except OSError as error:
        raise RunError(f"the rubric cannot be read: {error}") from error
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise RunError(f"the rubric is not UTF-8 text (byte {error.start}): {name}") from error
    if not text.strip():
        raise RunError(f"the rubric is empty: {name}")
    return text.replace("\r\n", "\n")


def raw_paths(log):
    """The files that keep the reviewer tool's standard output and standard error."""
    return log.with_name(log.stem + ".stdout.txt"), log.with_name(log.stem + ".stderr.txt")


def same_file(a, b):
    key = lambda p: os.path.normcase(os.path.realpath(p))
    if key(a) == key(b):
        return True
    try:
        return a.exists() and b.exists() and os.path.samefile(a, b)
    except OSError:
        return False


def check_targets(rubric, targets):
    """Every file the run writes must be writable and differ from the rubric and each other,
    by any spelling (relative path, letter case on Windows, a link). Checked before the run."""
    for label, path in targets:
        about_out = label == "findings file"
        if path.is_dir():
            raise RunError(f"the {label} is a folder, not a file: {path}", about_out)
        if not path.parent.is_dir():
            raise RunError(f"the folder of the {label} does not exist: {path.parent}")
        if path.exists() and not path.is_file():
            raise RunError(f"the {label} is not a regular file: {path}", about_out)
        if (path.exists() and not os.access(path, os.W_OK)) or not os.access(path.parent, os.W_OK):
            raise RunError(f"the {label} cannot be written: {path}")
    named = [("rubric", rubric)] + targets
    for i, (label_a, a) in enumerate(named):
        for label_b, b in named[i + 1:]:
            if same_file(a, b):
                about_out = "findings file" in (label_a, label_b)
                raise RunError(f"the {label_a} and the {label_b} are the same file: {b}", about_out)


# --- the run -----------------------------------------------------------------------------------

def review(args, state):
    hook = read_hook()
    rubric = read_rubric(args.rubric)
    out = Path(args.out)
    log = Path(args.log) if args.log else out.with_suffix(".log")
    raw_out, raw_err = raw_paths(log)
    check_targets(Path(args.rubric), [("findings file", out), ("log", log),
                                      ("standard output file", raw_out),
                                      ("standard error file", raw_err)])

    top, base, head, files_bytes, diff_bytes = read_change(args.repo, args.base, args.head)
    reviewer = OTHER_VENDOR[args.producer]
    command, hooked = reviewer_command(reviewer, args.reviewer_model, hook)
    info = {"producer": args.producer, "reviewer": reviewer, "model": NOT_REPORTED,
            "base": base, "head": head, "at": utc_now(), "command": show_command(command)}

    def finish(status, reason, entries, findings=(), blocks=(), streams=(b"", b"")):
        # Every run that gets this far writes all four files, so none is left from an earlier
        # run; the two raw files are empty when the tool was not started.
        state["touched"] = True
        try:
            raw_out.write_bytes(streams[0])
            raw_err.write_bytes(streams[1])
            write_log(log, entries)
            write_findings(out, info, status, reason, findings, blocks)
        except OSError as error:
            raise RunError(f"the results could not be written: {error}") from error
        state["written"] = True
        return {"PASS": EXIT_PASS, "FAIL": EXIT_FAIL, "SKIP": EXIT_SKIP}[status]

    def skip(reason, entries, blocks=(), streams=(b"", b"")):
        return finish("SKIP", reason, entries, (), blocks, streams)

    try:
        files = [f for f in files_bytes.decode("utf-8").split("\n") if f]
        diff = diff_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        return skip(f"the diff is not UTF-8 text (byte {error.start}); the reviewer would not see "
                    "the change as it is", [])
    if not diff.strip():
        return skip(f"the diff is empty: {args.base} and {args.head} differ in nothing", [])
    if len(diff) > DIFF_LIMIT:
        return skip(f"the diff is {len(diff):,} characters, over the limit of {DIFF_LIMIT:,}", [])

    if not hooked:
        found = shutil.which(command[0])
        if found is None:
            reason = f"{command[0]} was not found on PATH"
            return skip(reason, [(utc_now(), info["command"], f"not started: {reason}")])
        command[0] = found
        info["command"] = show_command(command)

    prompt = build_prompt(rubric, args.base, args.head, files, diff)
    outcome, code, out_bytes, err_bytes = run_tool(command, prompt, args.timeout, top)
    if outcome.startswith("not started"):
        return skip(outcome[len("not started: "):], [(utc_now(), info["command"], outcome)])
    stdout = out_bytes.decode("utf-8", "replace")
    stderr = err_bytes.decode("utf-8", "replace")
    raw = [("Standard output", stdout), ("Standard error", stderr)]
    streams = (out_bytes, err_bytes)
    kept = (f"stdout {raw_out}", f"stderr {raw_err}")
    if outcome.startswith("timeout"):
        more = outcome[len("timeout"):]
        reason = f"the reviewer's tool timed out after {args.timeout} seconds{more}"
        return skip(reason, [(utc_now(), info["command"], f"timed out after {args.timeout} s{more}",
                              *kept)], raw, streams)
    entries = [(utc_now(), info["command"], f"exit {code}", *kept)]
    if code != 0:
        reason = f"the reviewer's tool exited with code {code}: {first_line(stderr, stdout)}"
        return skip(reason, entries, raw, streams)

    reply = read_reply(reviewer, out_bytes, err_bytes, prompt, files)
    info["model"] = reply.model
    if reply.problem:
        return skip(reply.problem, entries, raw, streams)
    blocking = any(severity in BLOCKING for severity, _, _, _ in reply.findings)
    status = "FAIL" if reply.verdict == "FAIL" or blocking else "PASS"
    return finish(status, None, entries, reply.findings, [("", reply.text)], streams)


def out_named(argv):
    """The findings file named on the command line, read without the parser (for an error
    found by the parser itself)."""
    out = None
    for i, arg in enumerate(argv):
        if arg == "--out" and i + 1 < len(argv):
            out = argv[i + 1]
        elif arg.startswith("--out="):
            out = arg[len("--out="):]
    return out


def main(argv=None):
    if sys.version_info < MIN_PYTHON:
        found = ".".join(str(part) for part in sys.version_info[:3])
        print(f"error: this runner needs Python 3.10 or later; this is Python {found}",
              file=sys.stderr)
        return EXIT_ERROR
    argv = list(sys.argv[1:] if argv is None else argv)
    state = {"touched": False, "written": False}
    out = out_named(argv)
    try:
        args = parse_args(argv)
        out = args.out
        code = review(args, state)
    except Exception as error:  # every exit-3 cause is one line here, never a traceback
        message = str(error) if isinstance(error, RunError) else (
            f"internal error ({type(error).__name__}: {error})")
        if state["touched"]:
            message += "; the files of this run may be incomplete"
        elif out and Path(out).is_file() and not getattr(error, "about_out", False):
            message += f"; the existing file {out} is from an earlier run and was not updated"
        print(f"error: {message}", file=sys.stderr)
        return EXIT_ERROR
    status = {EXIT_PASS: "PASS", EXIT_FAIL: "FAIL", EXIT_SKIP: "SKIP"}[code]
    print(f"{status}: findings written to {args.out}")
    return code


if __name__ == "__main__":
    sys.exit(main())
