# Architecture notes

## Command flow

1. `parse_line` tokenizes one input line and recognizes pipes and file redirection.
2. Environment references are expanded in each parsed word.
3. `MiniShell.run_line` reads redirected input, executes each stage, and forwards text to the next stage.
4. Built-ins execute in the current Python process. Other commands use `subprocess.run` with a list of arguments, an explicit current directory, and a copied environment.
5. The final command output is written to the terminal or redirected to a file.

## Why `cd` is a built-in

A child process cannot change the parent's working directory. `cd` therefore updates `MiniShell.cwd`, and later child processes are started from that path.

## State

- `cwd` holds the shell's current directory.
- `environment` starts as a copy of the process environment and can be modified with `set`.
- `history` stores raw non-empty command lines for the current session.
- `last_status` and `exit_code` record command and shell status values.

## Status codes

- `0`: success
- `1`: file, directory, or missing-variable error
- `2`: invalid syntax or built-in usage
- `126`: a program exists but could not be started
- `127`: program not found
- Other values: the status returned by a child program

## Current limits

Pipelines buffer text in memory and run one stage at a time. This keeps the implementation small and makes built-ins usable in a pipeline, but it is not suitable for large or interactive streams. Standard error stays attached to the terminal; only standard input and standard output are redirected. History is not persisted between sessions.
