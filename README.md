# Mini Operating System Shell

A small interactive shell written in Python. It demonstrates how a command interpreter can keep state, parse operators, run programs, and pass text between commands.

## Features

- Built-in `cd`, `pwd`, `ls`, `cat`, `echo`, `history`, `env`, `set`, `help`, and `exit` commands.
- Runs other programs directly as child processes, without passing command text through PowerShell, Command Prompt, or another system shell.
- Connects commands with `|` and supports `<`, `>`, and `>>` file redirection.
- Expands `$NAME`, `${NAME}`, and `%NAME%` from the shell's environment.
- Reports parse, file, and command errors with useful status codes.
- Uses only the Python standard library at runtime.

## Requirements

- Python 3.11 or newer
- Windows, macOS, or Linux

## Set up on Windows

Open PowerShell in this project folder and enter these commands one at a time:

```powershell
python --version
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m minishell
```

If PowerShell blocks the activation script, the execution-policy command above applies only to the current PowerShell window. You can also skip activation and run `.\.venv\Scripts\python.exe -m pip install -e .` followed by `.\.venv\Scripts\python.exe -m minishell`.

## Set up on macOS or Linux

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m minishell
```

The installed console command is `mini-shell`.

## Try these commands

```text
help
pwd
ls
cd ..
set GREETING=hello
 echo $GREETING
 echo first | cat
 echo saved text > notes.txt
 echo another line >> notes.txt
 cat notes.txt
 history
exit
```

Commands can be quoted when an argument contains spaces:

```text
cd "C:\Users\Your Name\Documents"
echo "hello from the mini shell" > "a file.txt"
```

For redirection and pipelines, the shell passes text between commands. For example, `echo hello | cat` sends the output from `echo` to `cat`. External programs inherit the shell's current directory and environment variables.

## Run the automated checks

After activating the virtual environment, run:

```powershell
python -m unittest discover -s tests -v
```

The suite covers parsing, Windows-style paths, built-ins, environment expansion, child processes, pipelines, and file redirection.
## Built-in command reference

| Command | What it does |
| --- | --- |
| `help` | Prints the built-in commands and supported operators. |
| `pwd` | Prints the shell's current directory. |
| `cd [directory]` | Changes the shell's current directory. With no argument, returns to the home directory. |
| `ls [directory]` | Lists entries in a directory. |
| `cat [file ...]` | Prints one or more UTF-8 text files. With no file, passes piped or redirected input through. |
| `echo [text...]` | Prints its arguments separated by spaces. |
| `history` | Lists commands entered since this shell started. History is not saved after exit. |
| `env [NAME]` | Lists the shell environment or prints one variable. |
| `set NAME=value` | Sets or updates a variable in this shell and in child programs. |
| `exit [code]` | Closes the shell with a status from 0 to 255. |

## Design and scope

The parser turns a line into command arguments and redirection settings. The executor runs built-ins inside the shell so commands such as `cd` can change its state. Other commands run as child processes. A pipeline passes captured text from each stage to the next stage.

This project is an educational shell, not a replacement for PowerShell, Command Prompt, Bash, or a security boundary. It does not implement job control, background processes, wildcard expansion, command substitution, shell scripts, or advanced quoting. Pipeline output is buffered in memory between stages, so it is intended for small text commands rather than large data streams.

## Project layout

```text
src/minishell/
  __init__.py    Package version
  __main__.py    python -m entry point
  parser.py      Tokenization, variable expansion, and syntax checks
  shell.py       Built-ins, process execution, and interactive prompt
README.md        Setup and command reference
pyproject.toml   Package metadata and console entry point
```

## Troubleshooting

- **`python` is not recognized:** Install Python 3.11+ and enable the installer option to add Python to PATH, then open a new terminal.
- **`No module named minishell`:** Activate the project's `.venv`, or run `python -m pip install -e .` from the project root.
- **A system command is not found:** This shell starts a program by its executable name using PATH. Commands that exist only as PowerShell or Command Prompt built-ins are not available unless implemented as mini-shell built-ins.
- **A path contains spaces:** Put the path in quotes.
