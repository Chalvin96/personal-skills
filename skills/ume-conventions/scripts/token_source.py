"""Offset-preserving CSS declarations and JavaScript lexical helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable


K_CSS_STRINGS_AND_COMMENTS = re.compile(
    r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|/\*[\s\S]*?\*/"""
)


@dataclass(frozen=True)
class Declaration:
    property: str
    value: str
    offset: int
    contexts: tuple[str, ...]


def collect_javascript_strings(text: str) -> Iterable[tuple[int, str]]:
    strings, _, _ = _scan_javascript(text, mask_strings=False)
    yield from strings


def collect_javascript_comments(text: str) -> Iterable[tuple[int, str]]:
    _, comments, _ = _scan_javascript(text, mask_strings=False)
    yield from comments


def mask_javascript(text: str, *, mask_strings: bool = False) -> str:
    _, _, masked = _scan_javascript(text, mask_strings=mask_strings)
    return masked


def collect_css_comments(text: str) -> Iterable[tuple[int, str]]:
    for match in K_CSS_STRINGS_AND_COMMENTS.finditer(text):
        fragment = match.group()
        if fragment.startswith("/*"):
            yield match.start(), fragment


def mask_css_comments(text: str) -> str:
    return K_CSS_STRINGS_AND_COMMENTS.sub(
        lambda match: (
            _mask(match.group()) if match.group().startswith("/*") else match.group()
        ),
        text,
    )


def mask_css_value(text: str) -> str:
    result = K_CSS_STRINGS_AND_COMMENTS.sub(lambda match: _mask(match.group()), text)
    return mask_functions(result, {"url"})


def mask_functions(
    text: str, names: set[str], *, with_tokens_only: bool = False
) -> str:
    result = text
    for match in re.finditer(r"\b([a-zA-Z-]+)\(", text):
        if match.group(1).lower() not in names:
            continue
        end = find_closing(text, match.end() - 1, "(", ")")
        fragment = text[match.start() : end]
        if not with_tokens_only or "var(" in fragment:
            result = result[: match.start()] + _mask(fragment) + result[end:]
    return result


def find_closing(text: str, start: int, opening: str, closing: str) -> int:
    depth = 0
    quote: str | None = None
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return index + 1
    return len(text)


def collect_css_declarations(text: str) -> Iterable[Declaration]:
    clean = mask_css_comments(text)
    contexts: list[str] = []
    start = 0
    index = 0
    while index < len(clean):
        char = clean[index]
        if char in "\"'":
            quote = K_CSS_STRINGS_AND_COMMENTS.match(clean, index)
            if quote:
                index = quote.end()
                continue
        if char in "([":
            index = find_closing(clean, index, char, ")" if char == "(" else "]")
            continue
        if char == "{":
            contexts.append(clean[start:index].strip())
            start = index + 1
        elif char in ";}":
            declaration = re.match(
                r"\s*(--[\w-]+|[a-zA-Z][\w-]*)\s*:\s*([\s\S]*?)\s*$", clean[start:index]
            )
            apply = re.match(r"\s*(@apply)\s+([\s\S]*?)\s*$", clean[start:index])
            declaration = declaration or apply
            if declaration and contexts:
                yield Declaration(
                    declaration.group(1),
                    declaration.group(2),
                    start + declaration.start(2),
                    tuple(contexts),
                )
            if char == "}" and contexts:
                contexts.pop()
            start = index + 1
        index += 1


def _mask(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


K_REGEX_PREFIX_KEYWORDS = frozenset(
    {
        "await",
        "case",
        "delete",
        "do",
        "else",
        "in",
        "instanceof",
        "new",
        "of",
        "return",
        "throw",
        "typeof",
        "void",
        "yield",
    }
)
K_REGEX_PREFIX_PUNCT = set("=([{:;,?!&|^~+-*%<>")


def _is_regex_position(out: list[str]) -> bool:
    joined = "".join(out).rstrip()
    if not joined:
        return True
    last = joined[-1]
    if last in K_REGEX_PREFIX_PUNCT or last == "\n":
        return True
    if last == "/" and not joined.endswith("*/"):
        return True
    word = re.search(r"([A-Za-z_$][\w$]*)$", joined)
    if word and word.group(1) in K_REGEX_PREFIX_KEYWORDS:
        return True
    return False


def _read_javascript_regex(
    text: str,
    start: int,
    out: list[str],
    *,
    mask_strings: bool,
) -> int:
    length = len(text)
    index = start + 1
    in_class = False
    while index < length:
        char = text[index]
        if char == "\n":
            out.append(text[start])
            return start + 1
        if char == "\\":
            index += 2
            continue
        if char == "[" and not in_class:
            in_class = True
        elif char == "]" and in_class:
            in_class = False
        elif char == "/" and not in_class:
            end = index + 1
            while end < length and text[end].isalpha():
                end += 1
            fragment = text[start:end]
            if mask_strings:
                out.append("/" + _mask(fragment[1 : index - start]) + fragment[index - start :])
            else:
                out.append(fragment)
            return end
        index += 1
    out.append(text[start])
    return start + 1


K_JS_STRING_PREFIX_KEYWORDS = frozenset(
    {
        "await",
        "case",
        "delete",
        "else",
        "export",
        "from",
        "import",
        "in",
        "new",
        "of",
        "return",
        "throw",
        "typeof",
        "void",
        "yield",
    }
)


def _is_jsx_apostrophe(text: str, index: int) -> bool:
    if text[index] != "'" or index == 0:
        return False
    prev = text[index - 1]
    if not (prev.isalnum() or prev == "_"):
        return False
    start = index - 1
    while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
        start -= 1
    return text[start:index] not in K_JS_STRING_PREFIX_KEYWORDS


def _scan_javascript(
    text: str, *, mask_strings: bool
) -> tuple[list[tuple[int, str]], list[tuple[int, str]], str]:
    strings: list[tuple[int, str]] = []
    comments: list[tuple[int, str]] = []
    out: list[str] = []
    index = 0
    length = len(text)
    while index < length:
        next_index = _read_javascript_comment(text, index, comments, out)
        if next_index != index:
            index = next_index
        elif text[index] == "/" and _is_regex_position(out):
            index = _read_javascript_regex(text, index, out, mask_strings=mask_strings)
        elif text[index] in "\"'`" and not _is_jsx_apostrophe(text, index):
            index = _read_javascript_string(
                text, index, strings, comments, out, mask_strings=mask_strings
            )
        else:
            out.append(text[index])
            index += 1
    return strings, comments, "".join(out)


def _read_javascript_comment(
    text: str,
    index: int,
    comments: list[tuple[int, str]],
    out: list[str],
) -> int:
    if text.startswith("//", index):
        end = text.find("\n", index + 2)
        stop = len(text) if end < 0 else end
        fragment = text[index:stop]
        comments.append((index, fragment))
        out.append(_mask(fragment))
        return stop
    if text.startswith("/*", index):
        end = text.find("*/", index + 2)
        stop = len(text) if end < 0 else end + 2
        fragment = text[index:stop]
        comments.append((index, fragment))
        out.append(_mask(fragment))
        return stop
    return index


def _read_javascript_string(
    text: str,
    start: int,
    strings: list[tuple[int, str]],
    comments: list[tuple[int, str]],
    out: list[str],
    *,
    mask_strings: bool,
) -> int:
    quote = text[start]
    out.append(quote)
    segment = index = start + 1
    length = len(text)
    while index < length:
        if text[index] == "\\":
            chunk = text[index : min(index + 2, length)]
            out.append(_mask(chunk) if mask_strings else chunk)
            index += len(chunk)
        elif text[index] == quote:
            strings.append((segment, text[segment:index]))
            out.append(quote)
            return index + 1
        elif quote == "`" and text.startswith("${", index):
            strings.append((segment, text[segment:index]))
            out.append("${")
            index = _read_javascript_expression(
                text, index + 2, strings, comments, out, mask_strings=mask_strings
            )
            segment = index
        else:
            char = text[index]
            out.append(" " if mask_strings and char != "\n" else char)
            index += 1
    strings.append((segment, text[segment:index]))
    return index


def _read_javascript_expression(
    text: str,
    start: int,
    strings: list[tuple[int, str]],
    comments: list[tuple[int, str]],
    out: list[str],
    *,
    mask_strings: bool,
) -> int:
    index = start
    depth = 1
    length = len(text)
    while index < length:
        next_index = _read_javascript_comment(text, index, comments, out)
        if next_index != index:
            index = next_index
            continue
        char = text[index]
        if char == "/" and _is_regex_position(out):
            index = _read_javascript_regex(text, index, out, mask_strings=mask_strings)
            continue
        if char in "\"'`":
            index = _read_javascript_string(
                text, index, strings, comments, out, mask_strings=mask_strings
            )
            continue
        out.append(char)
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return index
