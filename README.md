# simq

A build queue and simulator pool for parallel iOS builds and tests on one Mac.

`simq` caps two things with FIFO queues:

- **Build slots:** how many `xcodebuild` (or other) commands run at once.
- **Simulator pool:** a fixed set of `simctl` devices, leased one per session.

Single Python 3 script. Standard library only. No daemon.

## Install

**From a clone** (CLI + agent skills):

```sh
git clone https://github.com/luiseel/simq && ./simq/install.sh
```

Links `~/.local/bin/simq`, `~/.agents/skills/simq`, and `~/.claude/skills/simq`. On zsh, prompts to add `~/.local/bin` to `PATH` (`--update-path` / `--skip-path` to control non-interactively). Don't combine with the Claude Code plugin or the skill loads twice.

**Claude Code plugin** (skill + `simq` CLI):

```sh
claude plugin marketplace add luiseel/simq
claude plugin install simq@simq
```

**Skill only** (Codex and other Agent Skills clients):

```sh
npx skills add luiseel/simq
```

## Update

For an installation from a Git clone, run:

```sh
simq update
```

This runs `git pull --no-rebase --ff-only` in the installed clone, even from another directory.
It refuses local changes and requires an upstream tracking branch. No reinstall is needed;
start a new agent session to load changed skill instructions. Plugin and skill-only
installations should be updated through their respective installer.

## Setup

```sh
simq init                                       # 2 build slots, 3 simulators (newest iPhone & iOS), 30m lease, 10m idle shutdown
```

Re-run `simq init` anytime to change limits:

```sh
simq init --builds 1 --sims 2 --lease 45
simq init --idle-shutdown 10                    # keep released sims booted 10m (default), 0 = shut down now, never = keep booted
simq init --device "iPhone 17" --runtime 26.5   # new simulators only
```

Shrinking `--sims` only deletes free simulators. To change existing devices/runtimes, run `simq destroy && simq init`.

## Usage

```sh
simq version                                   # installed version (also: simq --version)
UDID=$(simq sim acquire)                        # acquire (or reuse) a simulator, boot it, print UDID
simq run -- xcodebuild -scheme App test         # queue and run a command, log to history
simq sim release [udid|name]                    # return to pool (--force to release another holder's lease)
simq status                                     # active builds, leases, and queue (--json)
simq log                                        # build history (-n 20, --json)
simq destroy                                    # delete pool simulators and state (--force; keeps history)
```

Pass `--timeout <sec>` to `simq sim acquire` or `simq run` to exit with code `3` instead of waiting indefinitely.

## How it works

- **State & locking:** `~/.simq/state.json` (override with `$SIMQ_HOME`) protected by `fcntl.flock`, plus append-only `history.jsonl`. Waiters poll every second in FIFO order.
- **Signals & crash safety:** `simq run` runs commands in their own process group, forwards `SIGINT`/`SIGTERM`/`SIGHUP`, and returns the child's exit code. Dead PIDs are pruned automatically so crashes never leak slots.
- **`xcodebuild` injection:** For `xcodebuild` (including via `xcrun`), `simq run` adds `-destination id=<leased UDID>` (on `build`, `build-for-testing`, `test`, `test-without-building`, `analyze`, or implicit `build`) only while the agent holds a simulator, and `-parallel-testing-enabled NO` (on `test` and `test-without-building`), unless already set. A `test` or `test-without-building` with no lease and no `-destination` exits `2` before taking a slot; `build`, `build-for-testing` and `analyze` without a lease warn and run. Warns (but keeps the command) on `-parallel-testing-enabled YES` and on a `-destination` that names a simulator platform without the UDID of the agent's simulator, or that has the UDID of another pool simulator (it cannot check an `id=` from outside the pool).
- **Leases & warm reuse:** `simq sim acquire` is idempotent and prefers already-booted simulators. Leases renew on `acquire` and while queued or building (not on `simctl` use), and expire after `--lease` minutes idle. If a simulator fails to boot, its lease is released and it is tried last next time. `acquire` renews the lease after boot and fails if the lease ended during boot. Released simulators stay booted for `--idle-shutdown` minutes and are shut down by a detached timer; warm devices retain apps and data from previous runs.
- **Identity:** Resolved from `$SIMQ_AGENT` → git repo root → current directory. Warns on `stderr` if concurrent sessions share an identity, and hints at it when `acquire` returns an already-held simulator (set `SIMQ_AGENT` when running multiple sessions in the same checkout).

## Agents

The skill lives in [`skills/simq/SKILL.md`](skills/simq/SKILL.md). For agents without skill support, add to `AGENTS.md`:

```md
## iOS builds and simulators
Use `simq` for all iOS builds and simulators. Read `simq --help` before you start.
Never run `xcodebuild` directly: use `simq run -- xcodebuild ...`.
Get a simulator with `simq sim acquire` and release it with `simq sim release`.
If simq says "waiting", wait. Do not cancel or retry.
```
