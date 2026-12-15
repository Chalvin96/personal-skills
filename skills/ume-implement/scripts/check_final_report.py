#!/usr/bin/env python3
"""Check an ume-implement final report, or an ume-pr body, against the proof gate.

Reads the text from FILE or stdin. Prints one line per problem as
``line N: message`` and exits 0 when the text passes, 1 when it does not, and
2 when ``--repo`` cannot be read with git. ``--pr-body`` checks the ume-pr
four-section body instead of the final report. ``--repo`` ties the named
revisions to the repository's HEAD.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

K_PR_SECTIONS = ("Problem", "Solution", "Behaviour Changes", "Proof")
K_PROOF_LABELS = ("Proven", "Failed", "Pending", "Skipped")
K_GAP_LABELS = ("Pending", "Failed", "Skipped")
K_SHA = re.compile(r"\b[0-9a-f]{7,40}\b")
K_HEADING = re.compile(r"^##\s+(?P<title>.+?)\s*$")
K_BULLET = re.compile(r"^[-*]\s+")
K_LABELLED_CLAIM = re.compile(
    r"^(?:[-*]\s+)?(?:\*\*)?(?P<label>Proven|Failed|Pending|Skipped)(?:\*\*)?\b[\s:,—–-]*(?P<rest>.*)$"
)
K_PR_TRAILERS = (re.compile(r"^Closes #\d+\s*$"), re.compile(r"^🤖 Generated with "))
K_VISUAL_PROOF = re.compile(r"visual proof\s*:\s*(?P<value>.*)$", re.IGNORECASE)
K_REASONED_VALUE = re.compile(
    r"^(?:not applicable|pending|failed|skipped)\s*[—–-]+\s*(?P<reason>\S.*)$", re.IGNORECASE
)
K_UNREASONED_VALUE = re.compile(r"^(?:not applicable|pending|failed|skipped)\b", re.IGNORECASE)
K_MECHANICAL_CHECKER = re.compile(r"mechanical[_ ]check", re.IGNORECASE)
K_BASE_LINE = re.compile(r"\bbase\b", re.IGNORECASE)
K_HEAD_LINE = re.compile(r"\bhead\b", re.IGNORECASE)
K_MIN_REASON_WORDS = 3
K_GIT_VERIFY_MISSING = 1


class GitUnavailable(Exception):
    pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", nargs="?", help="report or PR body; stdin when omitted")
    parser.add_argument("--pr-body", action="store_true", help="check an ume-pr body")
    parser.add_argument("--repo", type=Path, help="worktree whose HEAD is the final head")
    args = parser.parse_args(argv)
    text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    try:
        repo = RepoRevisions(args.repo) if args.repo else None
        problems = check_pr_body(text, repo) if args.pr_body else check_report(text, repo)
    except GitUnavailable as error:
        print(f"could not read git revisions: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem)
    return 1 if problems else 0


class RepoRevisions:
    def __init__(self, repo: Path) -> None:
        self.repo = repo
        self.head = self._git("rev-parse", "HEAD")

    def is_head(self, sha: str) -> bool:
        return self.head.startswith(sha)

    def is_commit(self, sha: str) -> bool:
        completed = self._run("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")
        if completed.returncode == K_GIT_VERIFY_MISSING and not completed.stderr.strip():
            return False
        self._require_success(completed)
        return True

    def _git(self, *args: str) -> str:
        completed = self._run(*args)
        self._require_success(completed)
        return completed.stdout.strip()

    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(self.repo), *args], capture_output=True, text=True, check=False
        )

    @staticmethod
    def _require_success(completed: subprocess.CompletedProcess[str]) -> None:
        if completed.returncode != 0:
            raise GitUnavailable(completed.stderr.strip() or f"{' '.join(completed.args)} failed")


def check_report(text: str, repo: RepoRevisions | None) -> list[str]:
    lines = text.splitlines()
    problems: list[str] = []
    _check_revisions(lines, repo, problems)
    _check_visual_proof(lines, problems)
    if not K_MECHANICAL_CHECKER.search(text):
        problems.append("line 1: report names no run of the Ume mechanical checker (mechanical_check.py)")
    _check_labelled_claims(enumerate(lines, 1), repo, problems)
    return problems


def check_pr_body(text: str, repo: RepoRevisions | None) -> list[str]:
    lines = text.splitlines()
    problems: list[str] = []
    sections = _sections(lines)
    titles = [title for title, _, _ in sections]
    if titles != list(K_PR_SECTIONS):
        problems.append(f"line 1: sections are {titles}; the body needs exactly {list(K_PR_SECTIONS)} in order")
    for title, number, body in sections:
        if not any(text.strip() for _, text in body):
            problems.append(f"line {number}: section '{title}' is empty")
    proof = next((body for title, _, body in sections if title == "Proof"), [])
    _check_proof_lines(proof, problems)
    _check_labelled_claims(proof, repo, problems)
    if proof and not any("visual proof" in text.lower() for _, text in proof):
        problems.append(f"line {proof[0][0]}: Proof has no visual proof line or its gap label")
    return problems


def _sections(lines: list[str]) -> list[tuple[str, int, list[tuple[int, str]]]]:
    sections: list[tuple[str, int, list[tuple[int, str]]]] = []
    for number, line in enumerate(lines, 1):
        heading = K_HEADING.match(line)
        if heading:
            sections.append((heading["title"], number, []))
        elif sections:
            sections[-1][2].append((number, line))
    return sections


def _check_proof_lines(proof: list[tuple[int, str]], problems: list[str]) -> None:
    for number, line in proof:
        if not line.strip() or line[:1].isspace() or any(trailer.match(line) for trailer in K_PR_TRAILERS):
            continue
        if not K_LABELLED_CLAIM.match(line):
            problems.append(f"line {number}: Proof claim must start with one of {', '.join(K_PROOF_LABELS)}")


def _check_labelled_claims(numbered_lines, repo: RepoRevisions | None, problems: list[str]) -> None:
    for number, line in numbered_lines:
        claim = K_LABELLED_CLAIM.match(line)
        if claim is None:
            continue
        if claim["label"] == "Proven":
            _check_proven(number, claim["rest"], repo, problems)
        elif len(claim["rest"].split()) < K_MIN_REASON_WORDS:
            problems.append(f"line {number}: {claim['label']} claim must say what was observed or what runs next")


def _check_proven(number: int, rest: str, repo: RepoRevisions | None, problems: list[str]) -> None:
    shas = K_SHA.findall(rest)
    if not shas:
        problems.append(f"line {number}: Proven claim names no revision")
    elif repo is not None and not any(repo.is_head(sha) for sha in shas):
        problems.append(f"line {number}: Proven claim names {', '.join(shas)}, not the final head {repo.head[:7]}")


def _check_revisions(lines: list[str], repo: RepoRevisions | None, problems: list[str]) -> None:
    base = _named_sha(lines, K_BASE_LINE)
    head = _named_sha(lines, K_HEAD_LINE, exclude=base)
    if base is None:
        problems.append("line 1: report names no base revision SHA")
    if head is None:
        problems.append("line 1: report names no final head revision SHA")
    if repo is None:
        return
    if base is not None and not repo.is_commit(base[1]):
        problems.append(f"line {base[0]}: base {base[1]} is not a commit in the repository")
    if head is not None and not repo.is_head(head[1]):
        problems.append(f"line {head[0]}: final head {head[1]} is not the repository HEAD {repo.head[:7]}")


def _named_sha(lines: list[str], label: re.Pattern[str], exclude: tuple[int, str] | None = None):
    for number, line in enumerate(lines, 1):
        match = label.search(line)
        if match is None:
            continue
        shas = [sha for sha in K_SHA.findall(line[match.end() :]) if exclude is None or sha != exclude[1]]
        if shas:
            return number, shas[0]
    return None


def _check_visual_proof(lines: list[str], problems: list[str]) -> None:
    for number, line in enumerate(lines, 1):
        match = K_VISUAL_PROOF.search(line)
        if match is None:
            continue
        value = " ".join([match["value"], *_continuation(lines, number)]).strip()
        _check_visual_value(number, value, problems)
        return
    problems.append("line 1: report has no 'visual proof:' line")


def _continuation(lines: list[str], number: int) -> list[str]:
    following: list[str] = []
    for line in lines[number:]:
        if not line.strip() or (K_BULLET.match(line) and not line[:1].isspace()):
            break
        following.append(line.strip())
    return following


def _check_visual_value(number: int, value: str, problems: list[str]) -> None:
    reasoned = K_REASONED_VALUE.match(value)
    if reasoned:
        if len(reasoned["reason"].split()) < K_MIN_REASON_WORDS:
            problems.append(f"line {number}: visual proof gap needs a reason after the dash")
        return
    if K_UNREASONED_VALUE.match(value):
        problems.append(f"line {number}: write 'visual proof: <label> — <reason>'")
        return
    lowered = value.lower()
    if "before" not in lowered or "after" not in lowered:
        problems.append(f"line {number}: visual proof must show before and after captures, or name its gap")


if __name__ == "__main__":
    sys.exit(main())
