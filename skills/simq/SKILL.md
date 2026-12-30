---
name: simq
description: Run iOS builds, tests and simulators through simq, a shared queue that limits how many builds and simulators run at the same time on this computer. Use whenever you run xcodebuild, run iOS tests, boot or use an iOS simulator, or install and launch an app on a simulator.
---

# simq

Many agents share this computer. `simq` limits how many builds run at the same time and gives each agent its own simulator. Do not go around it: if you do, the computer becomes slow for all agents.

## Setup (check once per session)

1. Run `command -v simq`. If it prints nothing, simq is not on the `PATH`. The CLI is in this skill's folder: `<this skill's folder>/bin/simq`.
   - Ask the user to link it one time: `mkdir -p ~/.local/bin && ln -sf "<this skill's folder>/bin/simq" ~/.local/bin/simq`. If `~/.local/bin` is not on the `PATH` (`echo $PATH`), use a folder that is, or add `export PATH="$HOME/.local/bin:$PATH"` to the shell profile.
   - Until then, run it by its full path, in place of `simq` in every command below.
   - If it says "permission denied", run `chmod +x "<this skill's folder>/bin/simq"`, or run it as `python3 "<this skill's folder>/bin/simq"`.
2. Run `simq version`. This skill describes simq 0.1.7. If the command fails or the version is lower, an older install is first on the `PATH`. Do not use it. Run the CLI in this skill's folder by its full path, `<this skill's folder>/bin/simq`, in place of `simq` in every command below. Tell the user. From 0.1.6 on, `simq update` updates a git clone install. An older install has no `simq version` and no `simq update`.
3. Run `simq status`. If it says simq is not set up, ask the user if you can run `simq init` (2 build slots and 3 simulators, which are created on this computer). Run it only when the user agrees.

## Your agent name (before the first acquire)

- Your name is `$SIMQ_AGENT`, else the git root, else the current folder. Run all simq commands from your project folder.
- If another agent can work in your folder, choose one unique, stable name at the start. Prefix every simq command with it: `SIMQ_AGENT=<name> simq ...`. Do this in every separate shell call too.
- A folder is shared when agents do not have their own git worktrees, or when you are a subagent in the same checkout.
- Set the name even if you saw no warning. simq warns only when two simq processes with one name run at the same moment.
- With a shared name, one agent can release the simulator that another agent is using.

## Rules

1. Never run `xcodebuild` directly. Always use `simq run -- xcodebuild ...`. This includes `-list` and `-showBuildSettings`.
2. Never boot, create, erase or shut down simulators yourself. Never use `booted` as a device name. Get a simulator from the pool.
3. Get one simulator when the task needs one. Use only that simulator. Release it at the end.
4. If simq prints `waiting for ...`, that is normal. Do not cancel it. Do not run the command again. Do not try to work around the queue.
5. Builds and waits can take many minutes. If your shell tool has a timeout, set it to the maximum or run the command in the background.
6. Run one build or test at a time on your simulator.
7. Do not pass `--timeout` unless you mean to give up.

## Workflow

You need a simulator for build, test, analyze, or direct device use. Commands like `-list` or a device `archive` need no acquire. Run each step as its own block.

```sh
# 1. Get a simulator. It waits if all are in use, boots it and prints the UDID.
UDID=$(simq sim acquire) || exit 1
```

```sh
# 2. Build and test through the queue.
simq run -- xcodebuild -scheme MyApp -project MyApp.xcodeproj build &&
simq run -- xcodebuild -scheme MyApp -project MyApp.xcodeproj test
```

```sh
# 3. Use simctl with your UDID only. Acquire again first: it prints the UDID you hold now.
UDID=$(simq sim acquire) || exit 1
xcrun simctl install "$UDID" path/to/MyApp.app
xcrun simctl launch "$UDID" com.example.MyApp
xcrun simctl io "$UDID" screenshot shot.png
```

```sh
# 4. Last step. Run it even when the build or test failed.
simq sim release
```

If you skip release, the simulator stays leased until the lease expires. Other agents wait for it.

## The lease and your UDID

- Run `UDID=$(simq sim acquire)` again at the start of each shell block that uses `simctl`, and after any pause. It renews the lease and prints the UDID you hold now. That can be a different simulator. Always use the newest value. If the UDID changed, install your app again on the new simulator. The `you already hold` message is expected when you acquired it yourself.
- Keep each `simctl` block short. If the commands in one block can take longer than the lease, acquire again between them.
- `simq sim acquire` and `simq run` extend the lease. `simctl` commands and `simq status` do not.
- The lease length is the `lease` value in `simq status` (default 30 minutes). After it expires, another agent can get that simulator.
- If one device command can run longer than the lease, acquire again in the same block, then run the command as `simq run -- <command>`. `simq run` holds the lease until the command exits, but only if you hold the lease when the command starts. It uses a build slot.
- The simulator can be already booted and contain apps and data from another agent. Install your app again before you test.

## What `simq run` does for you

- It waits for a free build slot, then runs the command. It returns the exit code of your command.
- Do not pass `-parallel-testing-enabled`. For a build or test on a simulator, do not pass `-destination`. simq adds them. This works for `xcodebuild` and `xcrun xcodebuild`.
- It adds `-destination id=<your simulator>` to build, test and analyze actions, only while you hold a simulator. A destination you pass yourself goes around the pool.
- A build or test that needs no simulator (for example macOS) is the exception. Pass `-destination` yourself, for example `-destination 'platform=macOS'`. If you pass none while you hold a simulator, simq adds your simulator.
- It adds `-parallel-testing-enabled NO` to `test` and `test-without-building`. Parallel testing clones extra simulators and makes the computer slow.
- A test with no simulator and no `-destination` stops with an error. If the test needs a simulator, acquire first. If it needs none, pass `-destination` yourself.

## When something fails

- Exit code `3` can be a queue timeout or the exit code of your own command. It is a queue timeout only when simq printed `timed out ... while waiting`.
- If acquire says it cannot boot a simulator, the lease is already released. Run `simq sim acquire` again. If it fails again, tell the user.
- Never run `simq destroy`: it deletes the simulators of all agents. Run `simq init` only when the user agrees.

## Other commands

- `simq status`: shows running builds, who holds each simulator, and who waits.
- `simq log`: shows recent builds with time, wait time and exit code.
- `simq --help`: shows all commands.
