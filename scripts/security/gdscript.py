"""Check a few direct Godot object decoders without loading game code."""

import hashlib
import re
from collections.abc import Iterator

_DECODERS = {"bytes_to_var_with_objects", "get_var", "base64_to_variant"}
# A quoted literal is one token, even when it contains comments or parentheses.
_TOKEN = re.compile(
    r"(?P<skip>\s+|\\\r?\n|#[^\n]*)"
    r"|r?(?P<quote>'''|\"\"\"|'|\")(?P<value>(?:\\.|(?!(?P=quote))[^\\])*+)(?P=quote)"
    r"|\w+|.",
    re.DOTALL,
)


def _tokens(text: str) -> tuple[list[str], list[int], dict[int, int]]:
    words, lines, opens, pairs = [], [], [], {}
    line = 1
    for match in _TOKEN.finditer(text):
        word = match[0]
        if not match["skip"]:
            if match["quote"]:
                word = '"' + match["value"] + '"'
            elif word == "(":
                opens.append(len(words))
            elif word == ")" and opens:
                if words[-1] == ",":
                    words.pop()
                    lines.pop()
                start = opens.pop()
                pairs[start] = len(words)
                pairs[len(words)] = start
            words.append(word)
            lines.append(line)
        line += match[0].count("\n")
    return words, lines, pairs


def _receiver(words: list[str], pairs: dict[int, int], last: int) -> tuple[int, bool]:
    """Return the start of the receiver and whether it directly reads user data."""
    if words[last] != ")" or last not in pairs:
        return last, False
    opening = pairs[last]
    start = opening - 3
    if start < 0 or words[start:opening] != ["FileAccess", ".", "open"]:
        return max(0, opening - 1), False
    if start and words[start - 1] == ".":
        return start, False
    match words[opening + 1 : last]:
        case [path, ",", "FileAccess", ".", "READ" | "READ_WRITE"]:
            return start, path.startswith('"user://')
    return start, False


def findings(text: str) -> Iterator[tuple[str, int, bool, str]]:
    if not any(name in text for name in _DECODERS):
        return
    words, lines, pairs = _tokens(text)
    for i, name in enumerate(words):
        if name not in _DECODERS:
            continue
        end = pairs.get(i + 1)
        if end is None or end <= i + 1:
            continue
        start = i
        block = False
        if name == "bytes_to_var_with_objects":
            if i and words[i - 1] in {".", "func"}:
                continue
            match words[i + 2 : end]:
                case ["FileAccess", ".", "get_file_as_bytes", "(", path, ")"]:
                    block = path.startswith('"user://')
        elif name == "get_var":
            if i < 2 or words[i - 1] != "." or words[i + 2 : end] != ["true"]:
                continue
            start, block = _receiver(words, pairs, i - 2)
        else:
            if i < 2 or words[i - 2 : i] != ["Marshalls", "."]:
                continue
            if words[end - 2 : end] != [",", "true"]:
                continue
            start = i - 2

        # Only the call identity is needed for comparisons across revisions.
        key = hashlib.sha256(repr(words[start : end + 1]).encode()).hexdigest()
        yield "gd-object-deserialization", lines[i], block, key
