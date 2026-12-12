# simq

A build queue and simulator pool for coordinating multiple AI agents building and testing iOS apps on one Mac.

Parallel `xcodebuild` runs and booted simulators quickly saturate CPU and RAM. `simq` enforces two limits with FIFO queues:

- **Build slots** — caps how many `xcodebuild` (or other) commands run at once.
- **Simulator pool** — a fixed set of `simctl` devices, leased one per agent.

Single Python 3 script. Standard library only. No daemon.

## Install

The CLI lives inside the skill directory (`skills/simq/bin/simq`), so installing the skill includes it.

**Claude Code plugin** (installs the skill and exposes `simq` via `bin/simq`):

```sh
claude plugin marketplace add luiseel/simq
claude plugin install simq@simq
```

**Agent skill only** (Codex and other Agent Skills clients):

```sh
npx skills add luiseel/simq
```

The skill instructs the agent to check `command -v simq` and, if missing, run it from the skill directory or ask you to symlink it onto your `PATH`.

**From a clone** (adds `simq` to your own terminal too):

```sh
git clone https://github.com/luiseel/simq && ./simq/install.sh
```

`install.sh` symlinks `~/.local/bin/simq`, `~/.agents/skills/simq`, and `~/.claude/skills/simq` (don't combine it with the Claude Code plugin, or the skill will load twice). On zsh, it prompts to add `~/.local/bin` to `~/.zshrc` (or `$ZDOTDIR/.zshrc`) when missing; pass `--update-path` or `--skip-path` to control this non-interactively.

## Setup

Create the pool once (use `"$HOME/.local/bin/simq" init` if `~/.local/bin` isn't on your current shell's `PATH` yet):

```sh
simq init   # 2 build slots, 3 simulators (newest iPhone, newest available iOS), 30m lease, 10m idle shutdown
```

Re-run `simq init` anytime to adjust limits without recreating existing simulators:

```sh
simq init --builds 1 --sims 2 --lease 45
simq init --idle-shutdown 10      # keep released simulators booted for 10m (default)
simq init --idle-shutdown never   # keep released simulators booted indefinitely
simq init --idle-shutdown 0       # shut down immediately on release (and shut down idle ones now)
simq init --device "iPhone 17" --runtime 26.5   # applies only to newly created simulators
```

Shrinking `--sims` deletes free simulators only (in-use ones are kept). To change the device or runtime of existing simulators, run `simq destroy && simq init`.

## Usage

```sh
UDID=$(simq sim acquire)                       # wait for a free simulator, boot it, print UDID
simq run -- xcodebuild -scheme App test        # wait for a build slot, run, log to history
simq sim release                               # return your simulator to the pool
simq status                                    # active builds, pool leases, and wait queue (--json)
simq log                                       # recent build history (-n 20, --json)
simq destroy                                   # shut down and delete pool simulators (--force)
```

Useful options:

- `simq sim acquire --timeout <sec>` / `simq run --timeout <sec>` — stop waiting after `<sec>` seconds and exit with code `3`.
- `simq sim release [udid|name] [--force]` — release a specific simulator by UDID or pool name (`simq-1`, ...); `--force` releases another agent's lease.
- `simq destroy --force` — delete the pool even if builds or leases are active (preserves `history.jsonl`).

## How it works

- **File-locked state, no server.** Pool state lives in `~/.simq/state.json` (override with `$SIMQ_HOME`), synchronized with `fcntl.flock` on `~/.simq/lock` and updated atomically. Build runs are appended to `~/.simq/history.jsonl`. Waiters poll every second in FIFO order.
- **Safe build slots & signal forwarding.** `simq run -- <cmd>` runs the command in its own process group, forwards `SIGINT`, `SIGTERM`, and `SIGHUP` to that group, and exits with the child's status. Slots are released on exit, and dead wrapper/child PIDs are pruned automatically so crashes cannot leak slots.
- **Automatic `xcodebuild` flags.** When running `xcodebuild` (directly or via `xcrun xcodebuild`), `simq run` injects:
  - `-destination id=<leased UDID>` for `build`, `build-for-testing`, `test`, `test-without-building`, and `analyze` (or implicit default `build`), unless `-destination` is already set.
  - `-parallel-testing-enabled NO` for `test` and `test-without-building`, unless already set.
  Non-`xcodebuild` commands run unmodified through the same build queue.
- **Simulator leases & warm reuse.** `simq sim acquire` is idempotent (re-acquiring returns your current simulator) and prefers already-booted free simulators. Leases renew while the agent is queued or building and expire after `--lease` minutes (default `30`) of inactivity. Released simulators stay booted for `--idle-shutdown` minutes (default `10`) and are shut down by a detached background timer even if no further `simq` commands run. Warm simulators retain apps and data from previous runs.
- **Agent identity.** Resolved from `$SIMQ_AGENT`, then the current `git` repository root, then the working directory. If concurrent `simq` processes share an agent name (e.g. multiple agents in the same checkout), `simq` warns on `stderr` so you can set distinct `SIMQ_AGENT` values.

## Agents

The agent skill is in [`skills/simq/SKILL.md`](skills/simq/SKILL.md). For agents without skill support, add this to `AGENTS.md`:

```md
## iOS builds and simulators
Use `simq` for all iOS builds and simulators. Read `simq --help` before you start.
Never run `xcodebuild` directly: use `simq run -- xcodebuild ...`.
Get a simulator with `simq sim acquire` and release it with `simq sim release`.
If simq says "waiting", wait. Do not cancel or retry.
```
