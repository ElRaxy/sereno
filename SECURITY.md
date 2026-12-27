# Security

## Reporting a vulnerability

Open a [private security advisory](https://github.com/ElRaxy/sereno/security/advisories/new).
Please don't file a public issue for anything exploitable.

One person maintains this in the evenings, so expect a first reply within a week.

## What sereno does on your machine

Most of it is reading, but not all of it, so here is the whole list. It describes `main`; the
README says what the published version does not have yet.

**Reads**

- `~/.claude/projects/**/*.jsonl` and the equivalent directories for Codex, Gemini and
  Antigravity. It parses transcripts; it never writes to one.
- `~/.claude/sessions/*.json`, where Claude Code notes which of its processes are alive.
- `~/.claude/settings.json`, for the context window your model is configured with.
- `~/.local/share/kilo/kilo.db`, the Kilo Code database, read-only.
- `~/.claude/restore/`, the snapshots `--restore` works from. Another tool writes them.
- `~/.sereno/cuota.json`, the percentages `sereno-cuota` leaves there, if you use it.

**Writes**

- `~/.claude/warp-sessions/` (override with `SERENO_REGISTRY`). Its own registry of live
  sessions, the archive it moves closed entries into, `closed-recientes.txt` with the ids of what
  you just closed, `sereno-crash.log` if the interface fails, and a `preferencias.json` holding
  your sort order, the launcher you last chose and where you last handed over.
- `~/.warp/launch_configurations/*.yaml`, a launch file for Warp when reopening tabs. It stays
  there. After a handover (`c`) it holds the briefing: by default the last prompt, the last reply
  and the path of the transcript. It is `0600`, and `SERENO_RELEVO=seco` leaves
  those three and the title out, not the tool calls.
- `~/.claude/restore/avisado-*`, an empty file so that `--restore --notify` warns once per boot.
- `~/.sereno/lanzar/lanza-*.sh`, a throwaway script per tab when the tabs go to tmux or
  Terminal.app, which take the command as one string. Outside `/tmp` on purpose: a handover
  briefing carries conversation text, and `/tmp` is readable by every user on the machine.

**Runs**

- `ps` and `tmux` to see what is alive, `open` to hand a launch file to Warp, `defaults` to
  read your macOS locale, `osascript` (macOS) or `notify-send` (Linux) for `--watch` alerts.
- With `--restore`, `sysctl` for the boot time and, if it is installed, `cmux` to rebuild its
  workspaces.
- `/bin/sh -c <the session's own command>` when you press ENTER outside Warp. It replaces
  itself with that shell so the session inherits your terminal.
- Nothing else. But note what it does **not** run: the command that reopens a session is
  executed by Warp, tmux or Terminal.app, in an *interactive* shell where your aliases apply.
  That is why the CLI is written into the command as its absolute path (`shutil.which`) and
  never as a bare name — otherwise an alias called `claude` can add flags to a session you
  reopened. On the author's machine it added `--allow-dangerously-skip-permissions`: the launch
  file read `claude --resume <id>` and `ps` read otherwise. `tests/test_binario_no_alias.py`
  fakes the `PATH` and fails if any of the three places that compose a command drops back to
  the bare name.
- A handover (`c`) starts a new agent that does not ask before acting: Codex with
  `--dangerously-bypass-approvals-and-sandbox`, Claude with
  `--permission-mode bypassPermissions`. The box you confirm says so. Gemini gets no such flag.
  What it is given can reach that agent's provider; `SERENO_RELEVO=seco` gives it less.
  It goes as an argument of that program, so other users of the machine may see it in `ps` while
  the new session is open.
- It closes the sessions you mark with SPACE when you press `x`, and the ones you name with
  `--stop`, `--stop-all`, `--close-sel` or `--stop-sel`. No others.

`tests/test_sin_red.py` walks the source and fails the build if a binary outside that list
shows up, or if anything opens a socket. `sereno` has no telemetry, no update check and no
network code of any kind, and it reads no credentials. There is no config file to edit
either — everything you can set is an environment variable; the `preferencias.json` above is
written by the program, not by you, and deleting it only forgets those choices.

Estimated costs use static rates in the code, with a date and source: what the CLI charges
(`cost-state`), checked against ccusage 20.0.40 and models.dev on 2026-10-22. Reading those
rates requires no network connection, and there is no online refresh.

## `sereno-cuota` is a separate program, and it does use the network

Homebrew and `install.sh` install it next to `sereno`. Nothing runs it unless you do. It reads the
token Claude Code keeps in the macOS keychain (`Claude Code-credentials`), sends it to
`api.anthropic.com` to ask how much of your plan you have used, and writes the percentages to
`~/.sereno/cuota.json`. It never prints, refreshes or rewrites that token. `SERENO_CUOTA_URL`
changes the address it is sent to and exists for the tests: don't set it. If you don't want the
program, delete the file: `sereno` works without it.

## Your session text is on screen

The panel shows the last prompt and the last reply of each session, so a screenshot of
sereno is a screenshot of your work. Before recording or sharing anything, run it with
`SERENO_DEMO=1`, which replaces every session with invented ones.

`--watch` sends a notification through your desktop's notification centre, which on macOS
keeps a history. It sends the session's title and project folder. A title Claude generated for
itself describes what you were working on, and a session without one takes your first message.

## Supply chain

- Two scripts, Python standard library only. No dependencies to compromise.
- CI actions are pinned by commit SHA, not by tag, and the workflow token is read-only.
- Releases are built from a tagged commit on `main`. If a download's contents differ from
  the file in the repository at that tag, don't run it and tell me.
- Commits from 2026-08-26 onwards are signed with an SSH key registered to my GitHub account,
  so GitHub marks them Verified. An unsigned or unverified commit on `main` is not mine.
- Releases are immutable: once published, neither the tag nor the assets can be changed.
- `main` takes no direct pushes, mine included. Everything lands through a pull request with
  the six test jobs green, and force-pushes and branch deletion are refused outright.
