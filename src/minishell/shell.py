"""Interactive shell, built-in commands, and child-process execution."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TextIO
import io
import os
from pathlib import Path
import subprocess
import sys

from .parser import ParseError, parse_line


HELP = """Mini Operating System Shell

Built-in commands:
  help             Show this help
  pwd              Print the current directory
  cd [directory]   Change directory; no argument returns home
  ls [directory]   List a directory
  cat [file ...]   Print files, or pass input through when no file is given
  echo [text...]   Print text
  history          Show commands entered in this session
  env [NAME]       List environment variables or print one value
  set NAME=value   Set a variable for this shell and child processes
  exit [code]      Close the shell with an optional status from 0 to 255

Pipes and redirection:
  command | command   Pass output to the next command
  command < file      Read command input from a file
  command > file      Replace a file with command output
  command >> file     Append command output to a file

Variable expansion: $NAME, ${NAME}, and %NAME%
"""


class MiniShell:
    """A small shell with internal commands and direct child-process execution."""

    def __init__(
        self,
        cwd: Path | None = None,
        environment: Mapping[str, str] | None = None,
    ) -> None:
        self.cwd = (cwd or Path.cwd()).resolve()
        self.environment = dict(os.environ if environment is None else environment)
        self.history: list[str] = []
        self.should_exit = False
        self.last_status = 0
        self.exit_code = 0

    def _env_value(self, name: str) -> str | None:
        if name in self.environment:
            return self.environment[name]
        folded_name = name.casefold()
        return next(
            (value for key, value in self.environment.items() if key.casefold() == folded_name),
            None,
        )

    def _builtin(
        self,
        args: tuple[str, ...],
        stdin_text: str,
        stderr: TextIO,
    ) -> tuple[str, int, bool]:
        name = args[0].casefold()
        rest = args[1:]
        output = io.StringIO()

        if name == "echo":
            print(" ".join(rest), file=output)
        elif name == "pwd":
            print(self.cwd, file=output)
        elif name == "cd":
            if len(rest) > 1:
                print("Usage: cd [directory]", file=stderr)
                return "", 2, True
            destination = rest[0] if rest else (
                self._env_value("HOME")
                or self._env_value("USERPROFILE")
                or str(Path.home())
            )
            target = self._resolve_path(destination)
            try:
                resolved = target.resolve(strict=True)
            except OSError as exc:
                print(f"cd: {exc}", file=stderr)
                return "", 1, True
            if not resolved.is_dir():
                print(f"cd: not a directory: {destination}", file=stderr)
                return "", 1, True
            self.cwd = resolved
        elif name in {"ls", "dir"}:
            destination = rest[0] if rest else "."
            target = self._resolve_path(destination)
            try:
                if target.is_dir():
                    names = sorted(target.iterdir(), key=lambda path: path.name.casefold())
                    for entry in names:
                        suffix = os.sep if entry.is_dir() else ""
                        print(f"{entry.name}{suffix}", file=output)
                elif target.exists():
                    print(target.name, file=output)
                else:
                    print(f"ls: no such file or directory: {destination}", file=stderr)
                    return "", 1, True
            except OSError as exc:
                print(f"ls: {exc}", file=stderr)
                return "", 1, True
        elif name in {"cat", "type"}:
            if not rest:
                output.write(stdin_text)
            else:
                status = 0
                for filename in rest:
                    try:
                        output.write(self._resolve_path(filename).read_text(encoding="utf-8"))
                    except (OSError, UnicodeError) as exc:
                        print(f"cat: {filename}: {exc}", file=stderr)
                        status = 1
                return output.getvalue(), status, True
        elif name == "history":
            for number, entry in enumerate(self.history, start=1):
                print(f"{number:>4}  {entry}", file=output)
        elif name == "help":
            print(HELP, end="", file=output)
        elif name in {"env", "printenv"}:
            if rest:
                value = self._env_value(rest[0])
                if value is None:
                    print(f"env: variable not found: {rest[0]}", file=stderr)
                    return "", 1, True
                print(value, file=output)
            else:
                for key, value in sorted(
                    self.environment.items(), key=lambda item: item[0].casefold()
                ):
                    print(f"{key}={value}", file=output)
        elif name == "set":
            assignment = " ".join(rest)
            if "=" not in assignment:
                print("Usage: set NAME=value", file=stderr)
                return "", 2, True
            key, value = assignment.split("=", 1)
            valid_name = bool(key) and (key[0].isalpha() or key[0] == "_")
            valid_name = valid_name and all(char.isalnum() or char == "_" for char in key)
            if not valid_name:
                print(
                    "set: variable names must start with a letter or underscore "
                    "and contain only letters, digits, or underscores",
                    file=stderr,
                )
                return "", 2, True
            self.environment[key] = value
        elif name == "exit":
            if len(rest) > 1:
                print("Usage: exit [code]", file=stderr)
                return "", 2, True
            if rest:
                try:
                    code = int(rest[0])
                except ValueError:
                    print("exit: code must be an integer from 0 to 255", file=stderr)
                    return "", 2, True
                if not 0 <= code <= 255:
                    print("exit: code must be an integer from 0 to 255", file=stderr)
                    return "", 2, True
                self.exit_code = code
            else:
                self.exit_code = self.last_status
            self.should_exit = True
            return "", self.exit_code, True
        else:
            return "", 0, False

        return output.getvalue(), 0, True

    def _execute(
        self,
        args: tuple[str, ...],
        stdin_text: str,
        stderr: TextIO,
    ) -> tuple[str, int]:
        if not args:
            return "", 0

        builtin_output, builtin_status, is_builtin = self._builtin(args, stdin_text, stderr)
        if is_builtin:
            return builtin_output, builtin_status

        try:
            completed = subprocess.run(
                list(args),
                input=stdin_text,
                text=True,
                capture_output=True,
                cwd=str(self.cwd),
                env=self.environment,
                check=False,
            )
        except FileNotFoundError:
            print(f"{args[0]}: command not found", file=stderr)
            return "", 127
        except OSError as exc:
            print(f"{args[0]}: {exc}", file=stderr)
            return "", 126

        if completed.stderr:
            stderr.write(completed.stderr)
            stderr.flush()
        return completed.stdout, completed.returncode

    def run_line(
        self,
        line: str,
        stdout: TextIO | None = None,
        stderr: TextIO | None = None,
    ) -> int:
        """Run one command line and return its status code."""

        stdout = sys.stdout if stdout is None else stdout
        stderr = sys.stderr if stderr is None else stderr
        if not line.strip():
            return 0

        self.history.append(line.rstrip())
        try:
            commands = parse_line(line, self.environment)
        except ParseError as exc:
            print(f"parse error: {exc}", file=stderr)
            self.last_status = 2
            return self.last_status

        incoming = ""
        status = 0
        for command in commands:
            stage_input = incoming
            if command.input_path is not None:
                try:
                    stage_input = self._resolve_path(command.input_path).read_text(
                        encoding="utf-8"
                    )
                except (OSError, UnicodeError) as exc:
                    print(f"input redirection: {exc}", file=stderr)
                    self.last_status = 1
                    return self.last_status

            stage_output, status = self._execute(command.args, stage_input, stderr)
            if command.output_path is not None:
                try:
                    mode = "a" if command.append else "w"
                    with self._resolve_path(command.output_path).open(
                        mode, encoding="utf-8"
                    ) as stream:
                        stream.write(stage_output)
                except OSError as exc:
                    print(f"output redirection: {exc}", file=stderr)
                    self.last_status = 1
                    return self.last_status
                incoming = ""
            else:
                incoming = stage_output

        if commands and commands[-1].output_path is None:
            stdout.write(incoming)
            stdout.flush()
        self.last_status = status
        return status

    def _resolve_path(self, path: str) -> Path:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.cwd / candidate
        return candidate

    def run(self) -> int:
        """Start the interactive prompt until exit or end-of-input."""

        while not self.should_exit:
            try:
                line = input(f"{self.cwd}> ")
            except EOFError:
                print()
                break
            except KeyboardInterrupt:
                print()
                continue
            self.run_line(line)
        return self.exit_code if self.should_exit else self.last_status


def main() -> None:
    """Console entry point."""

    raise SystemExit(MiniShell().run())


if __name__ == "__main__":
    main()
