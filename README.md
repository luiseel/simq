# simq

A queue for iOS builds and a pool of simulators, shared by many agents on one Mac.

When many agents build and test at the same time, the computer becomes slow. `simq` sets two limits:

- **Build slots**: how many `xcodebuild` (or other) commands run at the same time.
- **Simulators**: a fixed pool. Each agent leases one simulator and uses only that one.

When no slot or simulator is free, the agent waits in a first-in, first-out queue.

One Python file. No dependencies. No server.

## Install

The CLI is one file inside the skill folder (`skills/simq/bin/simq`), so every way to install the skill also brings the CLI.

**Claude Code plugin.** The skill and the `simq` command for the agent:

```sh
claude plugin marketplace add luiseel/simq
claude plugin install simq@simq
```

**Only the skill**, for any agent that reads skills (Codex and others):

```sh
npx skills add luiseel/simq
```

The skill tells the agent to check for `simq` and, if it is missing, to ask you to link `<skill folder>/bin/simq` into a folder on your `PATH`.

**From a clone**, to also have `simq` in your own terminal:

```sh
git clone https://github.com/luiseel/simq && ./simq/install.sh
```

`install.sh` links the CLI into `~/.local/bin` and the skill into `~/.agents/skills` and `~/.claude/skills`. Do not use it together with the plugin: Claude would then see the skill two times.

If you use zsh (the default on macOS) and `~/.local/bin` isn't on your `PATH`, the installer prompts before adding it to `~/.zshrc` (or `$ZDOTDIR/.zshrc` if set) for future terminals. Pass `--skip-path` to skip the prompt or `--update-path` to add it without prompting. Non-interactive installs leave your shell config alone unless you pass `--update-path`.

For other shells, add `~/.local/bin` to your `PATH` manually. If a requested PATH update fails, the installer leaves the CLI and skill links in place, prints manual instructions, and exits with a nonzero status.

Then create the pool once, in your terminal or by asking the agent. If you just ran `install.sh` and `simq` isn't on your current terminal's `PATH`, run `"$HOME/.local/bin/simq" init` instead:

```sh
simq init         # 2 build slots, 3 simulators (newest iPhone, newest iOS)
```

Change the limits at any time:

```sh
simq init --builds 1 --sims 2 --lease 45
simq init --idle-shutdown 10      # keep a released simulator booted 10 minutes for the next agent (default)
simq init --idle-shutdown never   # keep released simulators booted (uses RAM, saves boots)
simq init --idle-shutdown 0       # shut down at once on release
simq init --device "iPhone 17" --runtime 26.5   # used for new simulators only
```

To change the device of existing simulators, run `simq destroy`, then `simq init`.

## Use

```sh
UDID=$(simq sim acquire)                       # wait, boot, print UDID
simq run -- xcodebuild -scheme App test        # wait for a slot, run, log
simq sim release                               # return to pool (stays booted 10 min)
simq status                                    # who holds what, who waits
simq log                                       # build history
```

## How it works

- State is in `~/.simq/state.json`, protected by a file lock. History is in `~/.simq/history.jsonl`.
- `simq run` holds a build slot while the command runs. If the process stops, the slot becomes free. Agents cannot forget to unlock.
- A simulator lease expires after 30 minutes without a build. Then another agent can take the simulator.
- A boot is expensive. A released simulator stays booted for 10 minutes (change it with `--idle-shutdown`), and the next agent gets it at once. A booted simulator uses RAM (often 1 to 2 GB) and keeps the apps and data of the last agent. simq starts a small timer on release, so the simulator shuts down on time even when no simq command runs.
- For `xcodebuild`, `simq run` adds `-destination id=<leased UDID>` and, for tests, `-parallel-testing-enabled NO`, when you did not set them.
- Agent name: `$SIMQ_AGENT`, else the git root of the current folder.

## Agents

The skill is in `skills/simq/SKILL.md` (Agent Skills format: Claude Code, Codex and others).
For an agent without skill support, add this to its `AGENTS.md`:

```md
## iOS builds and simulators
Use `simq` for all iOS builds and simulators. Read `simq --help` before you start.
Never run `xcodebuild` directly: use `simq run -- xcodebuild ...`.
Get a simulator with `simq sim acquire` and release it with `simq sim release`.
If simq says "waiting", wait. Do not cancel or retry.
```
