#!/usr/bin/env python3
"""Print the evidence a rule file for coding agents is written from, as one JSON document.

Usage: python scan_repo.py --repo PATH

It reads files only, writes nothing and makes no network call. The output is the same on every
system: keys sorted, lists sorted, paths relative to the repository with forward slashes, LF line
ends. Exit 0 on success, 2 on a usage error (the cause on standard error).

This file runs alone: it needs no other file of the skill.
"""

import argparse
import json
import os
import re
import sys

sys.dont_write_bytecode = True

# Folders that are never entered: version control, installed dependencies and build output.
SKIP_DIRS = (".git", "node_modules", ".venv", "venv", "dist", "build", "target")
# At most this many files are looked at; the rest are only counted, so a huge repository cannot hang the scan.
MAX_FILES = 20000
# A file larger than this (in bytes) is not read and is listed under "unreadable".
MAX_READ = 1000000

MANIFESTS = ("package.json", "pyproject.toml", "setup.py", "requirements.txt", "Makefile", "makefile",
             "GNUmakefile", "go.mod", "Cargo.toml", "pom.xml", "build.gradle", "build.gradle.kts")
MAKEFILES = ("Makefile", "makefile", "GNUmakefile")
LOCKFILES = ("package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb",
             "poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock", "Cargo.lock", "go.sum", "Gemfile.lock",
             "composer.lock", "gradle.lockfile", "packages.lock.json")
LINT_FORMAT = (".editorconfig", ".eslintrc", ".eslintrc.cjs", ".eslintrc.js", ".eslintrc.json", ".eslintrc.yaml",
               ".eslintrc.yml", "eslint.config.cjs", "eslint.config.js", "eslint.config.mjs", "eslint.config.ts",
               ".prettierrc", ".prettierrc.json", ".prettierrc.yaml", ".prettierrc.yml", ".prettierrc.js",
               "prettier.config.js", "biome.json", "ruff.toml", ".ruff.toml", ".flake8", ".pylintrc", "pylintrc",
               "mypy.ini", ".mypy.ini", ".golangci.yml", ".golangci.yaml", "rustfmt.toml", ".rustfmt.toml",
               "clippy.toml", ".stylelintrc", ".stylelintrc.json", ".pre-commit-config.yaml", "checkstyle.xml")
CI_FILES = (".gitlab-ci.yml", "azure-pipelines.yml", "bitbucket-pipelines.yml", "Jenkinsfile", ".circleci/config.yml")
WORKFLOW = re.compile(r"(^|/)\.github/workflows/[^/]+\.ya?ml$")
CODEOWNERS = ("CODEOWNERS", ".github/CODEOWNERS", "docs/CODEOWNERS")
RULE_FILE_NAMES = ("AGENTS.md", "CLAUDE.md", ".cursorrules")
TEST_DIRS = ("test", "tests", "__tests__", "spec", "specs")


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


RUN_LINE = re.compile(r"^(\s*)(-\s+)?run:\s*(.*)$")


def run_lines(text):
    """(line number, command) for each run step of a GitHub Actions workflow; a block gives one per line."""
    found = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        match = RUN_LINE.match(lines[i])
        i += 1
        if not match:
            continue
        indent = len(match.group(1))
        value = match.group(3).strip()
        if value[:1] in ("|", ">"):
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent):
                if lines[i].strip():
                    found.append((i + 1, lines[i].strip()))
                i += 1
        elif value:
            if len(value) > 1 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            found.append((i, value))
    return found


def is_rule_file(rel):
    name = rel.rsplit("/", 1)[-1]
    padded = "/" + rel
    return (name in RULE_FILE_NAMES or "/.claude/" in padded or "/.cursor/rules/" in padded
            or rel == ".github/copilot-instructions.md")


def sort_key(item):
    """Paths sort as text; run lines by file and line number."""
    if isinstance(item, dict):
        return (item.get("path", item.get("file", "")), item.get("line", 0))
    return item


def scan(repo, max_files=MAX_FILES):
    """The evidence of one repository as a dict."""
    entries, seen, skipped = walk(repo, max_files)
    out = {"ci_files": [], "ci_run_lines": [], "codeowners": [], "files_seen": seen, "files_skipped": skipped,
           "lint_format_config": [], "lockfiles": [], "manifests": [], "max_files": max_files, "rule_files": [],
           "test_folders": [], "unreadable": []}
    for rel, is_folder in entries:
        name = rel.rsplit("/", 1)[-1]
        if is_folder:
            if name in TEST_DIRS:
                out["test_folders"].append(rel)
            continue
        path = os.path.join(repo, *rel.split("/"))
        if name in MANIFESTS:
            entry = {"kind": name, "path": rel}
            if name == "package.json":
                text = read_text(path)
                scripts = None if text is None else package_scripts(text)
                if scripts is None:
                    out["unreadable"].append(rel)
                entry["scripts"] = scripts or {}
            elif name in MAKEFILES:
                text = read_text(path)
                if text is None:
                    out["unreadable"].append(rel)
                entry["targets"] = makefile_targets(text or "")
            out["manifests"].append(entry)
        if name in LOCKFILES:
            out["lockfiles"].append(rel)
        if name in LINT_FORMAT:
            out["lint_format_config"].append(rel)
        if rel in CODEOWNERS:
            out["codeowners"].append(rel)
        if is_rule_file(rel):
            out["rule_files"].append({"path": rel, "size": os.path.getsize(path)})
        workflow = WORKFLOW.search(rel)
        if workflow or rel in CI_FILES:
            out["ci_files"].append(rel)
        if workflow:
            text = read_text(path)
            if text is None:
                out["unreadable"].append(rel)
            for number, command in run_lines(text or ""):
                out["ci_run_lines"].append({"file": rel, "line": number, "run": command})
    for value in out.values():
        if isinstance(value, list):
            value.sort(key=sort_key)
    return out


def main(argv):
    parser = Parser(prog="scan_repo.py", description="Print the evidence for a rule file as one JSON document.")
    parser.add_argument("--repo", required=True, help="the repository folder to scan")
    try:
        args = parser.parse_args(argv)
        if not os.path.isdir(args.repo):
            raise UsageError("no folder at %s" % args.repo)
    except UsageError as error:
        sys.stderr.write("scan_repo.py: usage error: %s\n" % error)
        return 2
    text = json.dumps(scan(args.repo), indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
