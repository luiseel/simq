---
name: simq
description: Run iOS builds, tests and simulators through simq, a shared queue that limits how many builds and simulators run at the same time on this computer. Use whenever you run xcodebuild, run iOS tests, boot or use an iOS simulator, or install and launch an app on a simulator.
---

# simq

Many agents share this computer. `simq` limits how many builds run at the same time and gives each agent its own simulator. Do not go around it: if you do, the computer becomes slow for all agents.

## Rules

1. Never run `xcodebuild` directly. Always use `simq run -- xcodebuild ...`.
2. Never boot, create or erase simulators yourself. Never use `booted` as a device name. Get a simulator from the pool.
3. Get one simulator at the start of the task. Use only that simulator. Release it at the end.
4. If simq prints `waiting for ...`, that is normal. Do not cancel it. Do not run the command again. Do not try to work around the queue.
5. Builds and waits can take many minutes. If your shell tool has a timeout, set it to the maximum or run the command in the background.

## Workflow

```sh
# 1. Get a simulator (waits if all are in use, then boots it and prints the UDID)
UDID=$(simq sim acquire)

# 2. Build and test through the queue
simq run -- xcodebuild -scheme MyApp -project MyApp.xcodeproj build
simq run -- xcodebuild -scheme MyApp -project MyApp.xcodeproj test

# 3. Use simctl with your UDID only
xcrun simctl install "$UDID" path/to/MyApp.app
xcrun simctl launch "$UDID" com.example.MyApp
xcrun simctl io "$UDID" screenshot shot.png

# 4. Give the simulator back when the task is done
simq sim release
```

Shell variables do not always last between your commands. If `$UDID` is empty, run `simq sim acquire` again. It returns the simulator you already hold.

## What `simq run` does for you

- It waits for a free build slot, then runs the command.
- For `xcodebuild`, it adds `-destination id=<your simulator>` if you did not set `-destination`.
- For `xcodebuild test`, it adds `-parallel-testing-enabled NO`. Parallel testing clones extra simulators and makes the computer slow. Do not turn it on.
- It returns the exit code of your command.

## Other commands

- `simq status`: shows running builds, who holds each simulator, and who waits.
- `simq log`: shows recent builds with time, wait time and exit code.
- `simq --help`: shows all commands.

## Details

- Your agent name is `$SIMQ_AGENT`, or the git root of the current folder. Run all simq commands from your project folder, so the name stays the same.
- If other agents work in the same folder (not in their own git worktree), you share one name and one simulator. Then prefix every simq command with a name of your own, for example `SIMQ_AGENT=agent-2 simq sim acquire`. simq prints a warning when it sees a shared name.
- A simulator lease expires after 30 minutes without a build. Each `simq run` extends it. After it expires, another agent can take the simulator.
- The simulator you get can be already booted and contain apps and data from another agent. Do not expect a clean device: install your app again before you test.
- Exit code `3` means simq timed out while it waited (only with `--timeout`).
- If simq says it is not set up, tell the user. Do not run `simq init` or `simq destroy` yourself.
