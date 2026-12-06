#!/usr/bin/env python3
"""Enforce Ume mechanical checks from git hooks or agent harness hooks."""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path


K_CHECKER = Path(__file__).resolve().with_name("mechanical_check.py")
K_GIT_OPTIONS_WITH_VALUE = frozenset(
    {
        "-C",
        "-c",
        "--config-env",
        "--exec-path",
        "--git-dir",
        "--namespace",
        "--super-prefix",
        "--work-tree",
    }
)
K_SHELL_SEPARATORS = re.compile(r"\s*(?:&&|\|\||;|\||\n)\s*")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=("git-pre-commit", "claude-post-edit", "claude-pre-commit"),
        default="git-pre-commit",
    )
    args = parser.parse_args()
    if args.mode == "git-pre-commit":
        return _run_git_pre_commit()
    if args.mode == "claude-post-edit":
        return _run_claude_post_edit()
    return _run_claude_pre_commit()


def find_git_commit_or_push_targets(command: str, default_cwd: Path) -> list[Path]:
    targets: list[Path] = []
    for segment in K_SHELL_SEPARATORS.split(command):
        segment = segment.strip()
        if not segment:
            continue
        try:
            tokens = shlex.split(segment)
        except ValueError:
            tokens = segment.split()
        index = 0
        while index < len(tokens) and (
            "=" in tokens[index] and not tokens[index].startswith("-")
        ):
            index += 1
        if index >= len(tokens):
            continue
        binary = Path(tokens[index]).name
        if binary != "git":
            continue
        index += 1
        repo_dir = default_cwd
        while index < len(tokens):
            token = tokens[index]
            if token == "--":
                index += 1
                break
            if token in K_GIT_OPTIONS_WITH_VALUE:
                if token == "-C" and index + 1 < len(tokens):
                    candidate = Path(tokens[index + 1])
                    repo_dir = (
                        candidate if candidate.is_absolute() else (repo_dir / candidate)
                    )
                index += 2
                continue
            if token.startswith("-C") and len(token) > 2:
                candidate = Path(token[2:])
                repo_dir = candidate if candidate.is_absolute() else (repo_dir / candidate)
                index += 1
                continue
            if token.startswith("-"):
                index += 1
                continue
            if token in {"commit", "push"}:
                targets.append(repo_dir)
            break
    return targets


def _git_root(cwd: Path) -> Path | None:
    if not cwd.exists():
        return None
    completed = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return None
    return Path(completed.stdout.strip())


def _run_checker_on_diff(root: Path, diff: str, *, block_exit: int) -> int:
    if not diff.strip():
        return 0
    completed = subprocess.run(
        [sys.executable, str(K_CHECKER), "--root", str(root), "--diff-stdin"],
        input=diff,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if completed.returncode == 0:
        return 0
    output = (completed.stdout + completed.stderr).strip()
    if output:
        print(output, file=sys.stderr)
    return block_exit


def _run_git_pre_commit() -> int:
    root = _git_root(Path.cwd())
    if root is None:
        return 0
    diff = subprocess.run(
        ["git", "diff", "--cached", "--no-color", "-U0"],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if diff.returncode != 0:
        return 0
    return _run_checker_on_diff(root, diff.stdout, block_exit=1)


def _read_hook_payload() -> dict:
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def _run_claude_post_edit() -> int:
    payload = _read_hook_payload()
    tool_input = payload.get("tool_input") or {}
    raw_path = tool_input.get("file_path") or tool_input.get("path")
    if not isinstance(raw_path, str) or not raw_path:
        return 0
    target = Path(raw_path).resolve()
    if not target.is_file():
        return 0
    root = _git_root(target.parent) or target.parent
    diff = subprocess.run(
        ["git", "diff", "HEAD", "--no-color", "-U0", "--", str(target)],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if diff.returncode == 0 and diff.stdout.strip():
        return _run_checker_on_diff(root, diff.stdout, block_exit=2)
    completed = subprocess.run(
        [sys.executable, str(K_CHECKER), "--root", str(root), str(target)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if completed.returncode == 0:
        return 0
    output = (completed.stdout + completed.stderr).strip()
    if output:
        print(output, file=sys.stderr)
    return 2


def _run_claude_pre_commit() -> int:
    payload = _read_hook_payload()
    tool_input = payload.get("tool_input") or {}
    command = tool_input.get("command")
    if not isinstance(command, str) or not command.strip():
        return 0
    cwd_raw = payload.get("cwd")
    cwd = Path(cwd_raw) if isinstance(cwd_raw, str) and cwd_raw else Path.cwd()
    targets = find_git_commit_or_push_targets(command, cwd)
    if not targets:
        return 0
    seen_roots: set[Path] = set()
    for target in targets:
        root = _git_root(target)
        if root is None or root in seen_roots:
            continue
        seen_roots.add(root)
        diff = subprocess.run(
            ["git", "diff", "--cached", "--no-color", "-U0"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if diff.returncode != 0 or not diff.stdout.strip():
            diff = subprocess.run(
                ["git", "diff", "HEAD", "--no-color", "-U0"],
                cwd=root,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
        if diff.returncode != 0:
            continue
        code = _run_checker_on_diff(root, diff.stdout, block_exit=2)
        if code != 0:
            return code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
