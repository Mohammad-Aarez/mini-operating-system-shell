"""Tokenization and parsing for mini-shell command lines."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import os
import re
import shlex


class ParseError(ValueError):
    """Raised when a command line contains unsupported or invalid syntax."""


@dataclass(frozen=True)
class Command:
    """One command and its optional input and output redirections."""

    args: tuple[str, ...]
    input_path: str | None = None
    output_path: str | None = None
    append: bool = False


def _environment_value(name: str, environment: Mapping[str, str]) -> str:
    """Look up a variable with Windows-style case-insensitive matching."""

    if name in environment:
        return environment[name]
    folded_name = name.casefold()
    return next(
        (value for key, value in environment.items() if key.casefold() == folded_name),
        "",
    )


def _expand_word(word: str, environment: Mapping[str, str]) -> str:
    """Expand $NAME, ${NAME}, %NAME%, and a leading home-directory marker."""

    word = re.sub(
        r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)",
        lambda match: _environment_value(match.group(1) or match.group(2), environment),
        word,
    )
    word = re.sub(
        r"%([^%]+)%",
        lambda match: _environment_value(match.group(1), environment),
        word,
    )
    if word == "~" or word.startswith(("~/", "~\\")):
        word = os.path.expanduser(word)
    return word


def parse_line(line: str, environment: Mapping[str, str]) -> list[Command]:
    """Parse one line into commands connected by pipes.

    Supported operators are ``|``, ``<``, ``>``, and ``>>``. Parsing never
    delegates to the platform shell, so metacharacters cannot start a second
    command behind the user's back.
    """

    lexer = shlex.shlex(line, posix=True, punctuation_chars="|<>;&")
    lexer.whitespace_split = True
    lexer.commenters = ""
    if os.name == "nt":
        # Keep backslashes in Windows paths instead of treating them as escapes.
        lexer.escape = ""

    try:
        tokens = list(lexer)
    except ValueError as exc:
        raise ParseError(str(exc)) from exc

    if not tokens:
        return []

    commands: list[Command] = []
    args: list[str] = []
    input_path: str | None = None
    output_path: str | None = None
    append = False
    index = 0

    def finish_command() -> None:
        nonlocal args, input_path, output_path, append
        if not args:
            raise ParseError("A pipe needs a command on both sides.")
        commands.append(Command(tuple(args), input_path, output_path, append))
        args = []
        input_path = None
        output_path = None
        append = False

    while index < len(tokens):
        token = tokens[index]
        if token in {"|", "<", ">", ">>"}:
            if token == "|":
                finish_command()
                index += 1
                continue

            if index + 1 >= len(tokens) or tokens[index + 1] in {"|", "<", ">", ">>"}:
                raise ParseError(f"Expected a file path after {token}.")

            path = _expand_word(tokens[index + 1], environment)
            if token == "<":
                if input_path is not None:
                    raise ParseError("A command can have only one input file.")
                input_path = path
            else:
                if output_path is not None:
                    raise ParseError("A command can have only one output file.")
                output_path = path
                append = token == ">>"
            index += 2
            continue

        if all(character in "|<>;&" for character in token):
            raise ParseError(f"Unsupported operator: {token}")

        args.append(_expand_word(token, environment))
        index += 1

    finish_command()
    return commands
