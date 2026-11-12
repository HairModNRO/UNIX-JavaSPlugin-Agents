---
name: javasplugin-setup
description: Installs the UNIX-JavaSPlugin agent kit into this machine's user-level Claude Code config - karpathy-guidelines + session handoff hooks + statusline, superpowers, codegraph, java-support, Java/Maven/SQL/MySQL plugins and MCP servers. Run only when the user types /javasplugin-setup.
disable-model-invocation: true
---

# /javasplugin-setup

Install everything in this repo into `~/.claude` (user scope, every project) by driving `install.py`.
Speak the user's language (Vietnamese by default). Keep progress updates to one line.

- **Repo root** = the folder that holds `install.py`, three levels above this skill's base directory
  (`<base>/../../..`). Run every command from there.
- **Python**: Windows `python`, Linux/macOS `python3` (call it `<py>`). If neither runs Python 3.8+,
  install it first: Windows `winget install Python.Python.3.12`, macOS `brew install python`,
  Debian/Ubuntu `sudo apt install python3`.

## 1. Check

Run `<py> install.py --check`. It prints `[OK]` / `[THIEU]` per tool, with an install hint for this OS.
Required: git, claude, node, npm. Optional, with what each unlocks: uv (karellen-jdb-mcp + `jdtls`
command), jdb (Java debugger MCP), docker (Maven MCP), mvn (Maven builds), java (JDK for projects).

## 2. Install missing tools - ask once

If anything is missing, show one table (tool, what it unlocks, command) and ask ONE AskUserQuestion
(multiSelect) for which to install. Then run the chosen commands:

- Windows: winget with `--accept-source-agreements --accept-package-agreements`. Maven has no winget
  package: use scoop/choco if present, else download the binary zip from maven.apache.org, extract to
  `%LOCALAPPDATA%\Programs`, add its `bin` to the user PATH.
- macOS: brew. Linux: apt/dnf with sudo; if sudo needs a password you cannot type, ask the user to run
  the command themselves as `! sudo ...`.
- `jdb` missing while a JDK exists (Oracle's `javapath` only exposes java/javac): find the JDK `bin`
  (`C:\Program Files\Java\jdk-*\bin`, `C:\Program Files\Eclipse Adoptium\jdk-*\bin`, `/usr/lib/jvm/*/bin`,
  `/Library/Java/JavaVirtualMachines/*/Contents/Home/bin`) and, with the user's OK, add it to the user PATH.
- New PATH entries only reach new processes. On Windows, prepend the refreshed value for later commands
  (`[Environment]::GetEnvironmentVariable('Path','User')`); otherwise ask the user to reopen the terminal.

Re-run `--check` until the required tools are OK.

## 3. MySQL MCP - ask

AskUserQuestion: configure the MySQL MCP (DBHub) now, or later?

- Now: ask in chat for host, port (default 3306), user, database, password. Say plainly that Claude Code
  stores MCP env values in plaintext in `~/.claude.json` and that the password stays in this transcript.
- Pass the password only through the env var `MYSQL_PWD`, never as a flag:
  - Bash: `MYSQL_PWD='<pwd>' <py> install.py --mysql-host H --mysql-port P --mysql-user U --mysql-db D`
  - PowerShell: `$env:MYSQL_PWD='<pwd>'; <py> install.py --mysql-host H --mysql-port P --mysql-user U --mysql-db D; Remove-Item Env:MYSQL_PWD`
- Later: run plain `<py> install.py`; it reports `MCP mysql` as SKIP and the user can add it any time.

## 4. Install

Run `<py> install.py [mysql flags]` with a 10-minute timeout (first run downloads ~100 MB: JRE 25 and
Eclipse JDT.LS). It backs up first, then prints `[OK]/[DONE]/[SKIP]/[FAIL]` per item and a summary;
exit code 0 means no FAIL. For each FAIL, read the child-process output just above it, fix the cause,
and re-run (safe, idempotent):

- `Filename too long` while adding a marketplace (Windows): ask, then `git config --global core.longpaths true`.
- Network or timeout errors: re-run.
- `codegraph` not on PATH after the npm install: refresh PATH (npm global bin) and re-run.

## 5. Verify - show the evidence

- `claude plugin list`: these 9 at user scope - superpowers, jvm-languages, backend-development,
  database-design, database-migrations, database-cloud-optimization, developer-essentials, jdtls-lsp,
  karellen-jdb-mcp.
- `claude mcp list`: codegraph connected; mysql connected only if the DB is reachable; maven-tools only
  with Docker. The karellen-jdb-mcp server comes from its plugin and appears after a restart.
- Hook: make a temp dir holding a small `SESSION_HANDOFF.md`, pipe `{"cwd": "<that dir>", "source": "startup"}`
  into `<py> -I ~/.claude/hooks/session_handoff.py session-start` with CLAUDE_PROJECT_DIR unset: it must
  print the file.
- Statusline: pipe `{}` into `<py> -I ~/.claude/statusline.py`: it must print one status line.
- `jdtls` and `karellen-jdb-mcp` resolve on PATH (`where` on Windows, `command -v` elsewhere).

## 6. Report

A short table: installed / skipped (why, and how to add it later) / failed. Then tell the user to restart
Claude Code (`/exit`, then `claude`) so the new plugins, hooks and MCP servers load. Also mention:

- jdtls-lsp on Windows: Claude Code's LSP launcher has open Windows issues. The `jdtls` command is a real
  `.exe` that answers LSP; if the LSP tool still says no server is available for `.java`, it is upstream.
- Re-run `/javasplugin-setup` (or `<py> install.py`) any time to update or to add MySQL/Maven later.
  Backups live in `~/.claude/backups/javasplugin-*`.
