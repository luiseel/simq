---
name: verify
description: How to verify simq end to end with a real xcodebuild test on a pool simulator.
---

# Verify simq

Always isolate state: `export SIMQ_HOME=<scratch>/simq-verify`. Never touch `~/.simq`.
The tool is `skills/simq/bin/simq` (`bin/simq` is a wrapper for the plugin). To check the plugin, run `claude -p "<prompt>" --plugin-dir <repo> --allowedTools Bash` (the prompt must come before `--allowedTools`) and ask it to run `which -a simq`. The list must contain `<repo>/bin/simq`. Do not use `command -v simq`: an installed simq (`~/.local/bin` or the installed plugin) comes first on the `PATH` and hides the repo.

1. Make a tiny Swift package in scratch (`platforms: [.iOS(.v17)]`, one target, one XCTest), then `git init` it so the agent name is its root.
   Do not name the function `add`: XCTestCase has an `add` method, so the test does not compile.
   With no `products:` in `Package.swift`, Xcode names the scheme `Demo-Package`. With a library product the scheme is `Demo`. Check with `xcodebuild -list`.
2. `simq init --builds 1 --sims 2` (no `--idle-shutdown`), then `simq status` → expect `shut down 10m after release` (the default). Save the pool UDIDs for step 6. Then `UDID=$(simq sim acquire)`.
3. `simq run -- xcodebuild -scheme Demo-Package -derivedDataPath <scratch>/dd test` → expect `added: -parallel-testing-enabled NO -destination id=<UDID>` and `** TEST SUCCEEDED **`.
4. While it runs, start `SIMQ_AGENT=other simq run -- echo hi` → it must wait, then run.
   Then `simq sim release` and `simq status` → expect `free (booted, shuts down in 9m59s)`, and a new acquire says `It is still booted.`
5. Probes worth repeating: 3 agents racing `sim acquire --timeout 4` for 1 free sim (one gets a UDID, two print `timed out after 4s while waiting for a simulator` and exit 3); lease expiry (set `expires` to 1 in state.json, then `simq status` prints `lease of simq-N by <agent> expired` and the simulator is free); `kill -TERM` on `simq run` (exit 143, child gone, slot free); `kill -TERM` on a waiter (exit 143; the next `simq status` shows no `waiting:` section).
   `--idle-shutdown`: with `1`, release keeps the simulator booted (`free (booted, shuts down in 59s)`) and a new acquire says `It is still booted.`; after a release, run NO simq command for about 75 s, then `xcrun simctl list devices` must show `Shutdown` (the detached timer did it). Also: `never` keeps it booted; changing to `0` shuts it down in that same `init` command (check with `xcrun simctl list devices`); an old timer must not shut down a simulator another agent took. The shell tool blocks a long foreground `sleep`: run the wait as a background command.
   Background jobs in a script ignore SIGINT, so use SIGTERM to probe signals.
6. Clean up: release all leases (or use `simq destroy --force`), then run `simq destroy`. Check that `xcrun simctl list devices` shows none of the UDIDs from step 2. Do not grep for `simq`: the simulators of `~/.simq` have the same names and must stay.
   An idle timer can stay alive after `destroy` (for example a `sleep 601` from step 4). It is harmless: it finds no pool and stops. Do not kill timers by name, because the timers of `~/.simq` look the same.
