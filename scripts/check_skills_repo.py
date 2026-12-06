#!/usr/bin/env python3
"""Mechanical hygiene checks for the personal-skills repository."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import yaml


K_ROOT = Path(__file__).resolve().parents[1]
K_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
K_HEADING = re.compile(r"^#{1,6}\s+(.+)$")
K_README_ROW = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|")
K_RULE_ID = re.compile(r"\bUME-[A-Z]+\d{3}\b")
K_DISALLOWED_SKILL_SUBDIRS = {"test", "tests", "__pycache__"}
K_MAX_SKILL_BYTES = 8500
K_MAX_REF_BYTES = 8500


def main() -> int:
    errors = check_repo(K_ROOT)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print("Skills repository hygiene OK.")
    return 0


def check_repo(root: Path) -> list[str]:
    errors: list[str] = []
    skill_dirs = sorted(p for p in (root / "skills").iterdir() if p.is_dir())
    readme_modes = _parse_readme_skills(root / "README.md")

    skill_names: set[str] = set()
    for skill_dir in skill_dirs:
        name = skill_dir.name
        skill_names.add(name)
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"missing SKILL.md in {skill_dir.relative_to(root)}")
            continue
        meta = _parse_frontmatter(skill_md, errors)
        if meta is not None:
            if meta.get("name") != name:
                errors.append(f"{skill_md.relative_to(root)}: frontmatter name {meta.get('name')!r} != {name!r}")
            if not isinstance(meta.get("description"), str) or not meta["description"].strip():
                errors.append(f"{skill_md.relative_to(root)}: missing non-empty description")
            dmi = bool(meta.get("disable-model-invocation", False))
            _check_openai_yaml(root, skill_dir, dmi, errors)
            if name not in readme_modes:
                errors.append(f"README.md Skills table is missing `{name}`")
            else:
                expected_mode = "Explicit command" if dmi else "Automatic"
                if readme_modes[name] != expected_mode:
                    errors.append(
                        f"README.md invocation mismatch for `{name}`: README has {readme_modes[name]!r}, frontmatter expects {expected_mode!r}"
                    )

    for extra in sorted(set(readme_modes) - skill_names):
        errors.append(f"README.md Skills table lists non-existent skill `{extra}`")

    _check_tracked_skill_artifacts(root, errors)
    _check_markdown_links(root, errors)
    _check_prose_budgets(root, errors)
    _check_mechanical_rule_parity(root, errors)
    _check_self_mechanical(root, errors)
    return errors


def _parse_frontmatter(path: Path, errors: list[str]) -> dict | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        errors.append(f"{path}: missing YAML frontmatter")
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        errors.append(f"{path}: unterminated YAML frontmatter")
        return None
    try:
        data = yaml.safe_load(parts[1])
    except yaml.YAMLError as exc:
        errors.append(f"{path}: invalid YAML frontmatter: {exc}")
        return None
    if not isinstance(data, dict):
        errors.append(f"{path}: frontmatter must be a mapping")
        return None
    return data


def _check_openai_yaml(root: Path, skill_dir: Path, dmi: bool, errors: list[str]) -> None:
    oy = skill_dir / "agents" / "openai.yaml"
    rel = oy.relative_to(root)
    if not oy.is_file():
        errors.append(f"missing {rel}")
        return
    try:
        data = yaml.safe_load(oy.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        errors.append(f"{rel}: invalid YAML: {exc}")
        return
    if not isinstance(data, dict) or not isinstance(data.get("interface"), dict):
        errors.append(f"{rel}: missing interface mapping")
        return
    policy = data.get("policy") or {}
    allow_implicit = policy.get("allow_implicit_invocation", True)
    if dmi and allow_implicit is not False:
        errors.append(f"{rel}: disable-model-invocation is true, so policy.allow_implicit_invocation must be false")
    if not dmi and allow_implicit is False:
        errors.append(f"{rel}: policy.allow_implicit_invocation is false, so SKILL.md must set disable-model-invocation: true")


def _parse_readme_skills(readme_path: Path) -> dict[str, str]:
    modes: dict[str, str] = {}
    in_table = False
    for line in readme_path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "## Skills":
            in_table = True
            continue
        if in_table and line.startswith("## "):
            break
        if in_table:
            match = K_README_ROW.match(line)
            if match:
                modes[match.group(1)] = match.group(2).strip()
    return modes


def _tracked_files(root: Path) -> list[str]:
    output = subprocess.check_output(["git", "ls-files"], cwd=root, text=True)
    return [line for line in output.splitlines() if line]


def _check_tracked_skill_artifacts(root: Path, errors: list[str]) -> None:
    for rel in _tracked_files(root):
        parts = Path(rel).parts
        if len(parts) >= 3 and parts[0] == "skills":
            if parts[2] in K_DISALLOWED_SKILL_SUBDIRS:
                errors.append(f"maintainer artifact inside installable skill: {rel}")
            if "node_modules" in parts:
                errors.append(f"node_modules tracked inside skill: {rel}")


def _slugify(heading: str) -> str:
    slug = heading.strip().lower()
    slug = re.sub(r"[`*_~]", "", slug)
    slug = re.sub(r"[^\w\s-]", "", slug)
    return re.sub(r"\s+", "-", slug)


def _check_markdown_links(root: Path, errors: list[str]) -> None:
    md_files = [rel for rel in _tracked_files(root) if rel.endswith(".md")]
    headings_map: dict[str, set[str]] = {}
    for rel in md_files:
        path = root / rel
        if not path.is_file():
            continue
        slugs: set[str] = set()
        counts: dict[str, int] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            match = K_HEADING.match(line)
            if not match:
                continue
            slug = _slugify(match.group(1))
            if slug in counts:
                counts[slug] += 1
                slugs.add(f"{slug}-{counts[slug]}")
            else:
                counts[slug] = 0
                slugs.add(slug)
        headings_map[os.path.normpath(rel)] = slugs

    for rel in md_files:
        path = root / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for match in K_LINK.finditer(text):
            target = match.group(2).strip()
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path_part, _, anchor = target.partition("#")
            if not path_part:
                resolved = os.path.normpath(rel)
            else:
                resolved = os.path.normpath(os.path.join(os.path.dirname(rel), path_part))
            if not (root / resolved).exists():
                errors.append(f"broken link in {rel}: ({target}) -> {resolved}")
                continue
            if anchor and resolved in headings_map and anchor not in headings_map[resolved]:
                errors.append(f"broken anchor in {rel}: ({target})")


def _check_prose_budgets(root: Path, errors: list[str]) -> None:
    for rel in _tracked_files(root):
        if not rel.startswith("skills/") or not rel.endswith(".md"):
            continue
        path = root / rel
        if not path.is_file():
            continue
        size = path.stat().st_size
        limit = K_MAX_SKILL_BYTES if path.name == "SKILL.md" else K_MAX_REF_BYTES
        if size > limit:
            errors.append(f"{rel} exceeds prose budget ({size}B > {limit}B)")


def _check_self_mechanical(root: Path, errors: list[str]) -> None:
    checker = root / "skills" / "ume-conventions" / "scripts" / "mechanical_check.py"
    result = subprocess.run(
        [sys.executable, str(checker), "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        details = "\n".join(part for part in (result.stdout.strip(), result.stderr.strip()) if part)
        errors.append(f"mechanical_check.py --root . failed:\n{details}")


def _check_mechanical_rule_parity(root: Path, errors: list[str]) -> None:
    scripts_dir = root / "skills" / "ume-conventions" / "scripts"
    emitted: set[str] = set()
    checker_text = (scripts_dir / "mechanical_check.py").read_text(encoding="utf-8")
    tokens_text = (scripts_dir / "design_tokens.py").read_text(encoding="utf-8")
    catalog_match = re.search(r"K_RULE_CATALOG[^=]*=\s*\{(.*?)\n\}", checker_text, re.S)
    catalog_block = catalog_match.group(1) if catalog_match else ""
    catalog_ids = set(K_RULE_ID.findall(catalog_block))
    non_catalog = checker_text.replace(catalog_block, "")
    emitted.update(K_RULE_ID.findall(non_catalog))
    emitted.update(K_RULE_ID.findall(tokens_text))

    for missing_cat in sorted(emitted - catalog_ids):
        errors.append(f"mechanical rule {missing_cat} is emitted in scripts but missing from K_RULE_CATALOG")
    for extra_cat in sorted(catalog_ids - emitted):
        errors.append(f"mechanical rule {extra_cat} is in K_RULE_CATALOG but never emitted in scripts")

    test_text = ""
    for test_path in (
        root / "scripts" / "test_mechanical_check.py",
        root / "tests" / "test_design_tokens.py",
    ):
        if test_path.is_file():
            test_text += "\n" + test_path.read_text(encoding="utf-8")
    tested = set(K_RULE_ID.findall(test_text))
    for untested in sorted(emitted - tested):
        errors.append(f"mechanical rule {untested} has no test in scripts/test_mechanical_check.py or tests/test_design_tokens.py")


if __name__ == "__main__":
    raise SystemExit(main())
