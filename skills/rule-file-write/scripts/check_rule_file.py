#!/usr/bin/env python3
"""Check a rule file for coding agents (AGENTS.md) against the repository it describes.

Usage: python check_rule_file.py --repo PATH [--file AGENTS.md]

--file is read relative to --repo (an absolute path also works). The CLAUDE.md beside the rule file
is checked too. Each finding is one line: KIND FILE:LINE DETAIL (line 0 means the whole file).
Notes (commands not checked, size, a missing CLAUDE.md) start with "note: " and do not change the
exit code. Exit 0 with no findings, 1 with findings, 2 on a usage error (the cause on standard error).

It reads files only, writes nothing, runs no command of the repository and makes no network call.
This file runs alone: it needs no other file of the skill.
"""

import argparse
import json
import math
import os
import posixpath
import re
import shlex
import sys

sys.dont_write_bytecode = True

# Folders that are never entered: version control, installed dependencies and build output.
SKIP_DIRS = (".git", "node_modules", ".venv", "venv", "dist", "build", "target")
# At most this many files are looked at; the rest are only counted, so a huge repository cannot hang the scan.
MAX_FILES = 20000
# A file larger than this (in bytes) is not read and is listed under "unreadable".
MAX_READ = 1000000

RULE_FILE = "AGENTS.md"
POINTER_FILE = "CLAUDE.md"
IMPORT_LINE = "@" + RULE_FILE
SIZE_LIMIT = 32768

# The required parts: (name, words that must all be in one heading of level 2 to 6, case ignored).
REQUIRED_PARTS = (
    ("What this repository is", ("repository",)),
    ("Build, test, run", ("build", "test")),
    ("Protected areas", ("protected",)),
    ("Local conventions", ("conventions",)),
    ("Done when", ("done when",)),
    ("Starting a session", ("session",)),
)
BUILD_PART = REQUIRED_PARTS[1][0]
PROTECTED_PART = REQUIRED_PARTS[2][0]

KINDS = ("missing-part", "command-no-evidence", "path-missing", "claude-md-own-rules", "claude-md-no-import",
         "secret-like", "absolute-path", "protected-no-rule-file")

# A plain program counts as backed when one of these files is in the repository (by file name, any folder).
PROGRAM_EVIDENCE = {
    "black": ("pyproject.toml",),
    "bundle": ("Gemfile",),
    "cargo": ("Cargo.toml",),
    "docker": ("Dockerfile", "compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml"),
    "eslint": (".eslintrc", ".eslintrc.cjs", ".eslintrc.js", ".eslintrc.json", ".eslintrc.yaml", ".eslintrc.yml",
               "eslint.config.cjs", "eslint.config.js", "eslint.config.mjs", "eslint.config.ts"),
    "flake8": (".flake8", "setup.cfg", "tox.ini"),
    "go": ("go.mod",),
    "gradle": ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"),
    "jest": ("jest.config.js", "jest.config.ts", "jest.config.mjs", "jest.config.cjs", "package.json"),
    "mvn": ("pom.xml",),
    "mypy": ("mypy.ini", ".mypy.ini", "pyproject.toml", "setup.cfg"),
    "npm": ("package.json",),
    "npx": ("package.json",),
    "pip": ("requirements.txt", "pyproject.toml", "setup.py"),
    "pnpm": ("package.json",),
    "poetry": ("pyproject.toml",),
    "prettier": (".prettierrc", ".prettierrc.json", ".prettierrc.yaml", ".prettierrc.yml", ".prettierrc.js",
                 "prettier.config.js", "package.json"),
    "pytest": ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini", "conftest.py"),
    "rake": ("Rakefile",),
    "ruff": ("ruff.toml", ".ruff.toml", "pyproject.toml"),
    "tox": ("tox.ini",),
    "tsc": ("tsconfig.json",),
    "uv": ("pyproject.toml",),
    "vitest": ("vitest.config.js", "vitest.config.ts", "vitest.config.mjs", "package.json"),
    "yarn": ("package.json",),
}
# Programs whose next word (after options) is a script path, and that take -m MODULE (python) or inline code.
INTERPRETERS = ("python", "python3", "py", "node", "sh", "bash", "zsh", "pwsh", "ruby", "perl")
# pnpm and yarn commands that are not script names.
PACKAGE_BUILTINS = ("add", "audit", "bin", "cache", "config", "create", "dedupe", "deploy", "dlx", "exec", "fetch",
                    "i", "import", "info", "init", "install", "link", "list", "ls", "outdated", "pack", "prune",
                    "publish", "rebuild", "remove", "rm", "root", "store", "unlink", "up", "update", "upgrade",
                    "why", "workspace", "workspaces")

SECRET_PREFIXES = (
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_\-]{20,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}")),
    ("Stripe key", re.compile(r"\b[rs]k_live_[A-Za-z0-9]{16,}")),
    ("secret key starting sk-", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)
SECRET_AFTER_WORD = re.compile(r"(?i)\b([A-Za-z0-9_\-]*(?:key|token|secret|password|passwd|pwd)[A-Za-z0-9_\-]*)"
                               r"[\"']?\s*[:=]\s*[\"'`]?([^\s\"'`<>]+)")
SECRET_MIN_LENGTH = 16
SECRET_MIN_ENTROPY = 3.5

ABSOLUTE_PATHS = (
    re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/][^\s`'\"|)]*"),
    re.compile(r"(?<![A-Za-z0-9_.~\-])/(?:Users|home)/[^/\s`'\"|)]+[^\s`'\"|)]*"),
)

PATH_TOKEN = re.compile(r"^[A-Za-z0-9_.\-/]+$")
PATH_EXTENSIONS = ("cfg", "cjs", "css", "go", "gradle", "html", "ini", "java", "js", "json", "jsx", "kt", "kts",
                   "lock", "md", "mdc", "mjs", "mod", "ps1", "py", "rb", "rs", "sh", "sql", "sum", "toml", "ts",
                   "tsx", "txt", "xml", "yaml", "yml")
PATH_NAMES = ("Makefile", "Dockerfile", "CODEOWNERS", "LICENSE", "Gemfile", "Rakefile", "Jenkinsfile", "Procfile",
              ".prettierrc", ".eslintrc", ".editorconfig", ".flake8", ".pylintrc", ".cursorrules", ".gitignore",
              ".gitattributes")

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
CODE_SPAN = re.compile(r"`([^`]+)`")
TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
PLACEHOLDER = re.compile(r"<[^<>]+>")


class UsageError(Exception):
    """A usage error: exit 2 with a plain message."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError("%s\n%s" % (message, self.format_usage().strip()))


def walk(repo, max_files):
    """(entries, seen, skipped): entries are (relative path, is folder) in a fixed order.

    Files after the first max_files are counted as skipped and not looked at; folders are then no
    longer recorded either. The folders of SKIP_DIRS are not entered at all.
    """
    seen = skipped = 0
    entries = []
    for top, dirs, files in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        rel_top = os.path.relpath(top, repo).replace(os.sep, "/")
        rel_top = "" if rel_top == "." else rel_top + "/"
        for name in sorted(files):
            if seen < max_files:
                seen += 1
                entries.append((rel_top + name, False))
            else:
                skipped += 1
        if seen < max_files:
            entries.extend((rel_top + name, True) for name in dirs)
    return entries, seen, skipped


def read_text(path):
    """The file's text, or None when it is too large, cannot be read or is not UTF-8."""
    try:
        if os.path.getsize(path) > MAX_READ:
            return None
        with open(path, "rb") as handle:
            data = handle.read()
        return data.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


def package_scripts(text):
    """The scripts of a package.json as a dict of name to command, or None when it is not valid JSON."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    scripts = data.get("scripts") if isinstance(data, dict) else None
    if not isinstance(scripts, dict):
        return {}
    return {k: v for k, v in scripts.items() if isinstance(k, str) and isinstance(v, str)}


TARGET_LINE = re.compile(r"^([^:=#\s][^:=#]*?)\s*::?(?![:=]|\s*=)")
NOT_A_RULE = ("export", "override", "define", "ifeq", "ifneq", "ifdef", "ifndef", "include", "-include", "vpath")


def makefile_targets(text):
    """The explicit targets of a Makefile, without special (.PHONY), pattern (%) or variable names."""
    targets = set()
    for line in text.splitlines():
        if not line or line[0] in "\t #":
            continue
        match = TARGET_LINE.match(line)
        if not match or line.split()[0] in NOT_A_RULE:
            continue
        for name in match.group(1).split():
            if not name.startswith(".") and "%" not in name and "$" not in name:
                targets.add(name)
    return sorted(targets)


class Evidence:
    """What the repository holds: file names, package.json scripts, Makefile targets."""

    def __init__(self, repo):
        self.repo = repo
        entries, _, self.skipped = walk(repo, MAX_FILES)
        self.names = set()
        self.scripts = set()
        self.package_jsons = 0
        self.targets = set()
        self.makefiles = 0
        for rel, is_folder in entries:
            if is_folder:
                continue
            name = rel.rsplit("/", 1)[-1]
            self.names.add(name)
            path = os.path.join(repo, *rel.split("/"))
            if name == "package.json":
                self.package_jsons += 1
                self.scripts.update((package_scripts(read_text(path) or "") or {}).keys())
            elif name in ("Makefile", "makefile", "GNUmakefile"):
                self.makefiles += 1
                self.targets.update(makefile_targets(read_text(path) or ""))

    def exists(self, rel):
        """True when rel names a file or folder in the repository, with the same case in every part."""
        folder = self.repo
        for part in [p for p in rel.split("/") if p and p != "."]:
            try:
                names = os.listdir(folder)
            except OSError:
                return False
            if part not in names:
                return False
            folder = os.path.join(folder, part)
        return True


# Command checks: each returns (status, detail), status "ok", "missing" or "unchecked".

def check_path(path, ev):
    path = path.replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    if path.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", path) or ".." in path.split("/"):
        return "missing", 'path outside the repository: "%s"' % path
    if ev.exists(path):
        return "ok", ""
    return "missing", 'no file or folder "%s" in the repository' % path


def check_program(name, ev):
    files = PROGRAM_EVIDENCE.get(name)
    if files is None:
        return "unchecked", 'no rule for "%s"' % name
    if any(f in ev.names for f in files):
        return "ok", ""
    return "missing", '"%s" needs one of %s in the repository; none is there' % (name, ", ".join(files))


def check_script(name, ev):
    if not ev.package_jsons:
        return "missing", "no package.json in the repository"
    if name in ev.scripts:
        return "ok", ""
    return "missing", 'no script "%s" in any package.json' % name


def check_words(words, ev):
    """Check one simple command, given as its words."""
    while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
        words = words[1:]
    if not words:
        return "unchecked", "no command"
    word, rest = words[0].replace("\\", "/"), words[1:]
    if word == "cd":
        return check_path(rest[0], ev) if rest else ("unchecked", "cd without a folder")
    if "/" in word:
        return check_path(word, ev)
    if word in INTERPRETERS:
        i = 0
        while i < len(rest) and rest[i].startswith("-"):
            if rest[i] == "-m":
                return check_program(rest[i + 1], ev) if i + 1 < len(rest) else ("unchecked", "-m without a module")
            if rest[i] in ("-c", "-e", "--eval"):
                return "unchecked", "inline code is not checked"
            i += 1
        return check_path(rest[i], ev) if i < len(rest) else ("unchecked", "no script named")
    if word == "make":
        if not ev.makefiles:
            return "missing", "no Makefile in the repository"
        if any(r.startswith("-") for r in rest):
            return "unchecked", "make options are not checked"
        for name in [r for r in rest if "=" not in r]:
            if name not in ev.targets:
                return "missing", 'no target "%s" in any Makefile' % name
        return "ok", ""
    if word in ("npm", "pnpm", "yarn"):
        if not rest:
            return check_program(word, ev)
        if rest[0].startswith("-"):
            return "unchecked", "options before the %s command are not checked" % word
        if rest[0] in ("run", "run-script"):
            if len(rest) < 2 or rest[1].startswith("-"):
                return "unchecked", "%s run without a script name" % word
            return check_script(rest[1], ev)
        if word == "npm" or rest[0] in PACKAGE_BUILTINS:
            return check_program(word, ev)
        return check_script(rest[0], ev)
    return check_program(word, ev)


def check_command(command, ev):
    """Check a command from the commands table; parts joined with && are each checked."""
    if PLACEHOLDER.search(command):
        return "unchecked", "holds a placeholder"
    if re.search(r"[|;<>`]|\$\(", command.replace("&&", "")):
        return "unchecked", "shell operators other than && are not checked"
    results = []
    for part in command.split("&&"):
        try:
            words = shlex.split(part)
        except ValueError:
            return "unchecked", "cannot be split into words"
        results.append(check_words(words, ev))
    for status in ("missing", "unchecked"):
        for result in results:
            if result[0] == status:
                return result
    return "ok", ""


def path_like(token):
    """True when a code span looks like a relative path in the repository."""
    if not PATH_TOKEN.match(token) or token.startswith(("/", "-")):
        return False
    parts = token.split("/")
    if ".." in parts or "..." in parts or token in (".", "./"):
        return False
    if "/" in token:
        return True
    if token in PATH_NAMES:
        return True
    return "." in token.strip(".") and token.rsplit(".", 1)[1].lower() in PATH_EXTENSIONS


def secret_value(value):
    value = value.rstrip(".,;:)")
    if len(value) < SECRET_MIN_LENGTH or value[0] in "$%{" or re.fullmatch(r"[A-Z0-9_]+", value):
        return False
    if not (re.search(r"[0-9]", value) and re.search(r"[A-Za-z]", value)):
        return False
    counts = {c: value.count(c) for c in set(value)}
    entropy = -sum(n / len(value) * math.log2(n / len(value)) for n in counts.values())
    return entropy >= SECRET_MIN_ENTROPY


def split_cells(line):
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


class RuleFile:
    """The lines of a rule file, its headings and its parts."""

    def __init__(self, text):
        self.lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        self.in_fence = []
        self.headings = []  # (line number, level, text)
        fence = False
        for number, line in enumerate(self.lines, 1):
            if FENCE.match(line):
                fence = not fence
                self.in_fence.append(True)
                continue
            self.in_fence.append(fence)
            match = None if fence else HEADING.match(line)
            if match:
                self.headings.append((number, len(match.group(1)), match.group(2)))

    def part(self, words):
        """(heading line, last line) of the first heading of level 2 to 6 holding every word, or None."""
        for i, (number, level, text) in enumerate(self.headings):
            if level >= 2 and all(w in text.lower() for w in words):
                end = len(self.lines)
                for later, later_level, _ in self.headings[i + 1:]:
                    if later_level <= level:
                        end = later - 1
                        break
                return number, end
        return None

    def table(self, start, end):
        """The first table between two line numbers: (command column or None, [(line, cells)]), or None."""
        for number in range(start, end):
            line = self.lines[number - 1]
            if self.in_fence[number - 1] or not line.lstrip().startswith("|"):
                continue
            if number >= end or not TABLE_SEPARATOR.match(self.lines[number]):
                continue
            header = [c.lower() for c in split_cells(line)]
            column = next((i for i, c in enumerate(header) if "command" in c), None)
            rows = []
            row = number + 2
            while row <= end and self.lines[row - 1].lstrip().startswith("|"):
                rows.append((row, split_cells(self.lines[row - 1])))
                row += 1
            return column, rows
        return None


def check(repo, given):
    """(findings, notes, header) for the rule file `given` (relative to repo, or absolute)."""
    display = given.replace("\\", "/")
    path = given if os.path.isabs(given) else os.path.join(repo, given)
    if not os.path.isfile(path):
        raise UsageError("no rule file at %s" % display)
    with open(path, "rb") as handle:
        data = handle.read()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise UsageError("%s is not UTF-8 (%s)" % (display, error))
    ev = Evidence(repo)
    doc = RuleFile(text)
    findings, notes = [], []

    def add(kind, line, detail, where=display):
        findings.append((where, line, kind, detail))

    parts_found = 0
    for name, words in REQUIRED_PARTS:
        if doc.part(words):
            parts_found += 1
        else:
            add("missing-part", 0, 'no part "%s": no heading of level 2 to 6 holds the words: %s'
                % (name, ", ".join(words)))

    commands = {}  # line number -> command text
    build = doc.part(REQUIRED_PARTS[1][1])
    if build:
        table = doc.table(build[0] + 1, build[1])
        if table is None:
            add("missing-part", build[0], 'no commands table under the "%s" heading' % BUILD_PART)
        else:
            column, rows = table
            for number, cells in rows:
                cell = cells[column] if column is not None and column < len(cells) else \
                    next((c for c in cells if CODE_SPAN.search(c)), "")
                span = CODE_SPAN.search(cell)
                if not span:
                    notes.append("not checked %s:%d: no command in code marks" % (display, number))
                    continue
                command = span.group(1).strip()
                commands[number] = command
                status, detail = check_command(command, ev)
                if status == "missing":
                    add("command-no-evidence", number, "`%s`: %s" % (command, detail))
                elif status == "unchecked":
                    notes.append("not checked %s:%d `%s`: %s" % (display, number, command, detail))

    protected = doc.part(REQUIRED_PARTS[2][1])
    if protected and not any(RULE_FILE in line for line in doc.lines[protected[0] - 1:protected[1]]):
        add("protected-no-rule-file", protected[0], 'the "%s" part does not name %s itself' % (PROTECTED_PART, RULE_FILE))

    paths = 0
    for number, line in enumerate(doc.lines, 1):
        for label, pattern in SECRET_PREFIXES:
            if pattern.search(line):
                add("secret-like", number, "a secret-like string (%s); remove it and replace the secret" % label)
                break
        else:
            for match in SECRET_AFTER_WORD.finditer(line):
                if secret_value(match.group(2)):
                    add("secret-like", number, 'a secret-like value after "%s"; remove it and replace the secret'
                        % match.group(1))
                    break
        for pattern in ABSOLUTE_PATHS:
            match = pattern.search(line)
            if match:
                add("absolute-path", number, 'an absolute path of one machine: "%s"' % match.group(0).rstrip(".,;:"))
                break
        if doc.in_fence[number - 1]:
            continue
        missing = []
        for span in CODE_SPAN.findall(line):
            token = span.strip()
            if commands.get(number) == token or not path_like(token):
                continue
            paths += 1
            if not ev.exists(token) and token not in missing:
                missing.append(token)
        for token in missing:
            add("path-missing", number, 'no file or folder "%s" in the repository' % token)

    pointer = posixpath.join(posixpath.dirname(display), POINTER_FILE)
    pointer_path = os.path.join(os.path.dirname(path), POINTER_FILE)
    if not os.path.isfile(pointer_path):
        notes.append("no %s beside %s: Claude Code reads %s only through a %s holding the line %s"
                     % (POINTER_FILE, display, RULE_FILE, POINTER_FILE, IMPORT_LINE))
    else:
        with open(pointer_path, "rb") as handle:
            pointer_data = handle.read()
        try:
            pointer_lines = pointer_data.decode("utf-8-sig").replace("\r\n", "\n").split("\n")
        except UnicodeDecodeError as error:
            raise UsageError("%s is not UTF-8 (%s)" % (pointer, error))
        if not any(line.strip() == IMPORT_LINE for line in pointer_lines):
            add("claude-md-no-import", 0, "no line %s, so Claude Code does not read %s" % (IMPORT_LINE, RULE_FILE),
                pointer)
        for number, line in enumerate(pointer_lines, 1):
            if line.strip() and line.strip() != IMPORT_LINE and RULE_FILE not in line:
                add("claude-md-own-rules", number, "a line beside the import that does not point to %s; move rules "
                    "into %s" % (RULE_FILE, RULE_FILE), pointer)

    size = len(data)
    if size > SIZE_LIMIT:
        notes.append("%s is %d bytes, above %d (32 KiB); some agents read only the first 32 KiB of a rule file"
                     % (display, size, SIZE_LIMIT))
    if ev.skipped:
        notes.append("the repository has more than %d files; %d were not looked at, so some evidence may be missing"
                     % (MAX_FILES, ev.skipped))
    header = "checked %s: %d of %d required parts, %d commands, %d paths" % (
        display, parts_found, len(REQUIRED_PARTS), len(commands), paths)
    findings.sort()
    return findings, notes, header


def main(argv):
    parser = Parser(prog="check_rule_file.py", description="Check AGENTS.md against the repository.")
    parser.add_argument("--repo", required=True, help="the repository folder")
    parser.add_argument("--file", default=RULE_FILE, help="the rule file, relative to --repo (default AGENTS.md)")
    try:
        args = parser.parse_args(argv)
        if not os.path.isdir(args.repo):
            raise UsageError("no folder at %s" % args.repo)
        findings, notes, header = check(args.repo, args.file)
    except UsageError as error:
        sys.stderr.write("check_rule_file.py: usage error: %s\n" % error)
        return 2
    lines = [header]
    lines += ["%s %s:%d %s" % (kind, where, line, detail) for where, line, kind, detail in findings]
    lines += ["note: " + note for note in notes]
    lines.append("result: %d finding%s" % (len(findings), "" if len(findings) == 1 else "s"))
    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8"))
    sys.stdout.flush()
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
