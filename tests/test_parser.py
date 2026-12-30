"""Tests for command-line tokenization and parsing."""

import unittest

from minishell.parser import Command, ParseError, parse_line


class ParserTests(unittest.TestCase):
    def test_empty_input_has_no_commands(self) -> None:
        self.assertEqual(parse_line("  \t", {}), [])

    def test_simple_command(self) -> None:
        self.assertEqual(parse_line("echo hello world", {}), [Command(("echo", "hello", "world"))])

    def test_quoted_argument_keeps_spaces(self) -> None:
        self.assertEqual(parse_line('echo "hello world"', {}), [Command(("echo", "hello world"))])

    def test_windows_path_keeps_backslashes(self) -> None:
        parsed = parse_line('cd "C:\\Users\\Alice Smith"', {})
        self.assertEqual(parsed[0].args, ("cd", "C:\\Users\\Alice Smith"))

    def test_environment_expansions(self) -> None:
        environment = {"NAME": "Aarez", "COUNT": "7"}
        parsed = parse_line("echo $NAME ${COUNT} %name%", environment)
        self.assertEqual(parsed[0].args, ("echo", "Aarez", "7", "Aarez"))

    def test_pipe_creates_two_stages(self) -> None:
        parsed = parse_line("echo hello | cat", {})
        self.assertEqual(parsed, [Command(("echo", "hello")), Command(("cat",))])

    def test_input_and_output_redirections(self) -> None:
        parsed = parse_line("cat < input.txt | cat >> output.txt", {})
        self.assertEqual(parsed, [
            Command(("cat",), input_path="input.txt"),
            Command(("cat",), output_path="output.txt", append=True),
        ])

    def test_replace_redirection_does_not_append(self) -> None:
        parsed = parse_line("echo value > output.txt", {})
        self.assertEqual(parsed[0], Command(("echo", "value"), output_path="output.txt"))

    def test_missing_redirection_path_is_an_error(self) -> None:
        for line in ("echo >", "cat < | echo"):
            with self.subTest(line=line), self.assertRaises(ParseError):
                parse_line(line, {})

    def test_pipe_requires_commands_on_both_sides(self) -> None:
        for line in ("| echo", "echo |", "echo || cat"):
            with self.subTest(line=line), self.assertRaises(ParseError):
                parse_line(line, {})

    def test_duplicate_redirection_is_an_error(self) -> None:
        with self.assertRaises(ParseError):
            parse_line("echo a > one.txt > two.txt", {})

    def test_command_separator_is_not_executed(self) -> None:
        with self.assertRaises(ParseError):
            parse_line("echo safe; echo unsafe", {})


if __name__ == "__main__":
    unittest.main()
