"""Tests for built-in and external command execution."""

from __future__ import annotations

import io
import os
from pathlib import Path
import sys
import tempfile
import unittest

from minishell.shell import MiniShell


class ShellTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        environment = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.root)}
        self.shell = MiniShell(cwd=self.root, environment=environment)
        self.stdout = io.StringIO()
        self.stderr = io.StringIO()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_command(self, line: str) -> int:
        return self.shell.run_line(line, self.stdout, self.stderr)

    def test_echo_prints_arguments(self) -> None:
        self.assertEqual(self.run_command("echo hello world"), 0)
        self.assertEqual(self.stdout.getvalue(), "hello world\n")

    def test_pwd_reports_shell_directory(self) -> None:
        self.run_command("pwd")
        self.assertEqual(self.stdout.getvalue(), f"{self.root}\n")

    def test_cd_changes_shell_directory(self) -> None:
        child = self.root / "child"
        child.mkdir()
        self.assertEqual(self.run_command("cd child"), 0)
        self.assertEqual(self.shell.cwd, child.resolve())

    def test_cd_reports_missing_directory(self) -> None:
        self.assertEqual(self.run_command("cd missing"), 1)
        self.assertIn("cd:", self.stderr.getvalue())

    def test_ls_lists_entries(self) -> None:
        (self.root / "sample.txt").write_text("text", encoding="utf-8")
        self.assertEqual(self.run_command("ls"), 0)
        self.assertEqual(self.stdout.getvalue(), "sample.txt\n")

    def test_cat_reads_file(self) -> None:
        (self.root / "sample.txt").write_text("contents", encoding="utf-8")
        self.assertEqual(self.run_command("cat sample.txt"), 0)
        self.assertEqual(self.stdout.getvalue(), "contents")

    def test_cat_passes_pipeline_input_through(self) -> None:
        self.assertEqual(self.run_command("echo hello | cat"), 0)
        self.assertEqual(self.stdout.getvalue(), "hello\n")

    def test_set_and_expand_environment_variable(self) -> None:
        self.assertEqual(self.run_command("set GREETING=hello there"), 0)
        self.assertEqual(self.run_command("echo $GREETING"), 0)
        self.assertEqual(self.stdout.getvalue(), "hello there\n")

    def test_env_prints_one_value(self) -> None:
        self.shell.environment["GREETING"] = "hello"
        self.assertEqual(self.run_command("env GREETING"), 0)
        self.assertEqual(self.stdout.getvalue(), "hello\n")

    def test_history_lists_current_session_commands(self) -> None:
        self.run_command("echo one")
        self.run_command("history")
        self.assertIn("echo one", self.stdout.getvalue())
        self.assertIn("history", self.stdout.getvalue())

    def test_help_lists_commands(self) -> None:
        self.assertEqual(self.run_command("help"), 0)
        self.assertIn("Built-in commands:", self.stdout.getvalue())
        self.assertIn("history", self.stdout.getvalue())

    def test_external_program_runs_without_system_shell(self) -> None:
        command = (sys.executable, "-c", "print('child output')")
        self.assertEqual(self.shell.run_line("", self.stdout, self.stderr), 0)
        output, status = self.shell._execute(command, "", self.stderr)
        self.assertEqual(status, 0)
        self.assertEqual(output, "child output\n")

    def test_missing_external_program_returns_127(self) -> None:
        self.assertEqual(self.run_command("definitely-not-a-real-program"), 127)
        self.assertIn("command not found", self.stderr.getvalue())

    def test_input_redirection(self) -> None:
        (self.root / "input.txt").write_text("from file\n", encoding="utf-8")
        self.assertEqual(self.run_command("cat < input.txt"), 0)
        self.assertEqual(self.stdout.getvalue(), "from file\n")

    def test_output_redirection_replaces_file(self) -> None:
        output = self.root / "output.txt"
        output.write_text("old", encoding="utf-8")
        self.assertEqual(self.run_command("echo new > output.txt"), 0)
        self.assertEqual(output.read_text(encoding="utf-8"), "new\n")
        self.assertEqual(self.stdout.getvalue(), "")

    def test_append_redirection_adds_to_file(self) -> None:
        output = self.root / "output.txt"
        output.write_text("first\n", encoding="utf-8")
        self.assertEqual(self.run_command("echo second >> output.txt"), 0)
        self.assertEqual(output.read_text(encoding="utf-8"), "first\nsecond\n")

    def test_pipeline_can_feed_external_program(self) -> None:
        command = f'echo hello | "{sys.executable}" -c "import sys; print(sys.stdin.read().upper(), end=\'\')"'
        self.assertEqual(self.run_command(command), 0)
        self.assertEqual(self.stdout.getvalue(), "HELLO\n")

    def test_parse_error_returns_2(self) -> None:
        self.assertEqual(self.run_command("echo hello |"), 2)
        self.assertIn("parse error:", self.stderr.getvalue())

    def test_exit_accepts_code(self) -> None:
        self.assertEqual(self.run_command("exit 4"), 4)
        self.assertTrue(self.shell.should_exit)
        self.assertEqual(self.shell.exit_code, 4)

    def test_invalid_exit_code_does_not_exit(self) -> None:
        self.assertEqual(self.run_command("exit invalid"), 2)
        self.assertFalse(self.shell.should_exit)


if __name__ == "__main__":
    unittest.main()
