# simq

A queue for iOS builds and a pool of simulators, shared by many agents on one Mac.

When many agents build and test at the same time, the computer becomes slow. `simq` sets two limits:

- **Build slots**: how many `xcodebuild` (or other) commands run at the same time.
- **Simulators**: a fixed pool. Each agent leases one simulator and uses only that one.

When no slot or simulator is free, the agent waits in a first-in, first-out queue.

One Python file. No dependencies. No server.

## Install

Claude Code (plugin: the skill and the `simq` command):

```sh
claude plugin marketplace add <github-user>/simq
claude plugin install simq@simq
```

Other agents (Codex and others), or to use `simq` in your own terminal:

```sh
git clone https://github.com/<github-user>/simq && ./simq/install.sh
```

`install.sh` links `bin/simq` into `~/.local/bin` and the skill into `~/.agents/skills` and `~/.claude/skills`.

Then create the pool one time:

```sh
simq init         # 2 build slots, 3 simulators (newest iPhone, newest iOS)
```

Change the limits at any time:

```sh
simq init --builds 1 --sims 2 --lease 45
simq init --idle-shutdown 10      # keep a released simulator booted 10 minutes for the next agent
simq init --idle-shutdown never   # keep released simulators booted (uses RAM, saves boots)
simq init --idle-shutdown 0       # shut down at once on release (default)
simq init --device "iPhone 17" --runtime 26.5   # used for new simulators only
```

To change the device of existing simulators, run `simq destroy`, then `simq init`.

## Use

```sh
UDID=$(simq sim acquire)                       # wait, boot, print UDID
simq run -- xcodebuild -scheme App test        # wait for a slot, run, log
simq sim release                               # shut down, return to pool
simq status                                    # who holds what, who waits
simq log                                       # build history
```

## How it works

- State is in `~/.simq/state.json`, protected by a file lock. History is in `~/.simq/history.jsonl`.
- `simq run` holds a build slot while the command runs. If the process stops, the slot becomes free. Agents cannot forget to unlock.
- A simulator lease expires after 30 minutes without a build. Then another agent can take the simulator.
- A boot is expensive. With `--idle-shutdown`, a released simulator stays booted, and the next agent gets it at once. A booted simulator uses RAM (often 1 to 2 GB) and keeps the apps and data of the last agent. simq starts a small timer on release, so the simulator shuts down on time even when no simq command runs.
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
