#!/usr/bin/env python3
"""Check a ume-review output against the finding format in comment-format.md.

Reads the review from FILE or stdin. Prints one line per problem as
``line N: message`` and exits 0 when the review follows the format, 1 when it
does not. With ``--inline`` the input is one inline PR comment body, so the
header must omit the location and no verdict is expected.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

K_SEVERITIES = ("critical", "warning", "suggestion")
K_FORCING_SEVERITIES = ("critical", "warning")
K_VERDICTS = ("Approve", "Request changes", "Comment")
K_FIXED_ORIGINS = ("state trace", "tooling")
K_UI_REVIEW_ORIGIN = re.compile(r"^ui-review / \S.*$")
K_CONVENTIONS_DIR = Path(__file__).resolve().parents[2] / "ume-conventions" / "references"
K_NO_FINDINGS = "No findings."
K_SEPARATOR = "---"
K_HEADER_START = re.compile(r"^\*\*(?P<severity>[A-Za-z-]+)\*\*\s*(?P<rest>.*)$")
K_LOCATION = re.compile(r"^(?:`?[^\s`\[\]]+:\d+(?:-\d+)?`?|\[`?[^\s`\[\]]+:\d+(?:-\d+)?`?\]\([^)\s]+\))$")
K_RULE_ID = re.compile(r"\bUME-[A-Z]+\d+\b")
K_MIN_SUMMARY_WORDS = 3
K_FENCE = re.compile(r"^(```|~~~)")
K_VERDICT_PREFIX = re.compile(r"^(?:verdict\s*:\s*)", re.IGNORECASE)


@dataclass
class Finding:
    line: int
    severity: str
    body: list[tuple[int, str]] = field(default_factory=list)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", nargs="?", help="review text; stdin when omitted")
    parser.add_argument("--inline", action="store_true", help="input is one inline PR comment body")
    args = parser.parse_args(argv)
    text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    problems = check_review(text, inline=args.inline)
    for problem in problems:
        print(problem)
    return 1 if problems else 0


def check_review(text: str, *, inline: bool = False) -> list[str]:
    lines = text.splitlines()
    problems: list[str] = []
    findings = _collect_findings(lines, inline, problems)
    _check_opening(lines, findings, problems)
    for finding in findings:
        _check_blocks(finding, problems)
    if lines and not inline:
        _check_verdict(lines, findings, problems)
    return problems


def known_origins() -> set[str]:
    return {path.name for path in K_CONVENTIONS_DIR.glob("*.md")} | set(K_FIXED_ORIGINS)


def _collect_findings(lines: list[str], inline: bool, problems: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    current: Finding | None = None
    for number, line in enumerate(lines, start=1):
        if _is_section_end(line):
            current = None
            continue
        severity = _header_severity(line)
        if severity is None:
            if current is not None:
                current.body.append((number, line))
            continue
        _check_header(number, line, severity, inline, problems)
        current = Finding(number, severity)
        findings.append(current)
    return findings


def _is_section_end(line: str) -> bool:
    return line.startswith("#") or _verdict_of(line) is not None


def _header_severity(line: str) -> str | None:
    match = K_HEADER_START.match(line)
    if match is None or _verdict_of(line) is not None:
        return None
    severity = match["severity"]
    if severity in K_SEVERITIES or match["rest"].startswith("·"):
        return severity
    return None


def _check_header(number: int, line: str, severity: str, inline: bool, problems: list[str]) -> None:
    if severity not in K_SEVERITIES:
        problems.append(f"line {number}: severity '{severity}' is not one of {', '.join(K_SEVERITIES)}")
        return
    head, arrow, summary = line.partition(" → ")
    if not arrow:
        problems.append(f"line {number}: header needs ' → ' followed by a plain-language summary")
        return
    parts = [part.strip() for part in head.split(" · ")]
    _check_header_parts(number, parts, inline, problems)
    _check_summary(number, summary.strip(), problems)


def _check_header_parts(number: int, parts: list[str], inline: bool, problems: list[str]) -> None:
    if len(parts) not in (2, 3):
        problems.append(f"line {number}: header must read '**severity** · origin · file:line → summary'")
        return
    _check_origin(number, parts[1], problems)
    if len(parts) == 3:
        _check_location(number, parts[2], inline, problems)


def _check_origin(number: int, origin: str, problems: list[str]) -> None:
    if origin in known_origins() or K_UI_REVIEW_ORIGIN.match(origin):
        return
    problems.append(
        f"line {number}: origin '{origin}' is not a ume-conventions reference, "
        "'ui-review / <rule>', 'state trace', or 'tooling'"
    )


def _check_location(number: int, location: str, inline: bool, problems: list[str]) -> None:
    if inline:
        problems.append(f"line {number}: an inline PR comment omits the location; GitHub shows it")
    elif not K_LOCATION.match(location):
        problems.append(f"line {number}: location '{location}' is not 'path:line'")


def _check_summary(number: int, summary: str, problems: list[str]) -> None:
    rule_id = K_RULE_ID.search(summary)
    if rule_id:
        problems.append(
            f"line {number}: summary carries rule ID {rule_id.group()}; "
            "state the problem in plain language and keep the ID in the checks section"
        )
    elif len(summary.split()) < K_MIN_SUMMARY_WORDS:
        problems.append(f"line {number}: summary '{summary}' is too short to state the concrete problem")


def _check_blocks(finding: Finding, problems: list[str]) -> None:
    lines = _unfenced(finding.body)
    separators = [index for index, (_, text) in enumerate(lines) if text.strip() == K_SEPARATOR]
    if len(separators) != 1:
        problems.append(
            f"line {finding.line}: finding needs exactly one '---' between assessment and fix, "
            f"found {len(separators)}"
        )
        return
    split = separators[0]
    before, after = lines[:split], lines[split + 1 :]
    if not any(text.strip() for _, text in before):
        problems.append(f"line {finding.line}: finding has no assessment before '---'")
    if not any(text.strip() for _, text in after):
        problems.append(f"line {finding.line}: finding has no fix after '---'")
    if not _blank_around(lines, split):
        problems.append(f"line {lines[split][0]}: '---' needs a blank line on both sides")


def _unfenced(body: list[tuple[int, str]]) -> list[tuple[int, str]]:
    kept: list[tuple[int, str]] = []
    in_fence = False
    for number, text in body:
        if K_FENCE.match(text.strip()):
            in_fence = not in_fence
            kept.append((number, "fenced"))
            continue
        kept.append((number, "fenced" if in_fence else text))
    return kept


def _blank_around(lines: list[tuple[int, str]], index: int) -> bool:
    has_blank_before = index > 0 and not lines[index - 1][1].strip()
    has_blank_after = index + 1 < len(lines) and not lines[index + 1][1].strip()
    return has_blank_before and has_blank_after


def _check_opening(lines: list[str], findings: list[Finding], problems: list[str]) -> None:
    first = next(((number, line.strip()) for number, line in enumerate(lines, 1) if line.strip()), None)
    if first is None:
        problems.append("line 1: review is empty")
        return
    number, text = first
    opens_with_finding = bool(findings) and findings[0].line == number
    if not opens_with_finding and text != K_NO_FINDINGS:
        problems.append(f"line {number}: review must open with a finding or '{K_NO_FINDINGS}'")
    if findings and any(line.strip() == K_NO_FINDINGS for line in lines):
        problems.append(f"line {number}: review has findings and also says '{K_NO_FINDINGS}'")


def _check_verdict(lines: list[str], findings: list[Finding], problems: list[str]) -> None:
    verdicts = [(number, verdict) for number, line in enumerate(lines, 1) if (verdict := _verdict_of(line))]
    if len(verdicts) != 1:
        problems.append(f"line {len(lines)}: review needs exactly one verdict line, found {len(verdicts)}")
        return
    number, verdict = verdicts[0]
    forcing = [finding for finding in findings if finding.severity in K_FORCING_SEVERITIES]
    if forcing and verdict != "Request changes":
        problems.append(
            f"line {number}: verdict '{verdict}' with a {forcing[0].severity} finding "
            f"at line {forcing[0].line}; confirmed critical and warning findings need 'Request changes'"
        )


def _verdict_of(line: str) -> str | None:
    text = K_VERDICT_PREFIX.sub("", line.strip().replace("**", "").strip()).rstrip(".").strip()
    return text if text in K_VERDICTS else None


if __name__ == "__main__":
    sys.exit(main())
